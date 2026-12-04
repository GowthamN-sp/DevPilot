"""Leased, bounded outbox delivery. Database transactions never span HTTP calls."""
import asyncio
import json
import logging
import secrets
import hmac
from datetime import timedelta
from sqlalchemy import select, or_, and_
from app.core.config import settings
from app.database import SessionLocal
from app.models import (NotificationDelivery as Delivery, NotificationEvent as Event,
                        NotificationRecipient as Recipient, NotificationAttempt as Attempt)
from app.notifications.service import (now_utc, aware, counter_row, reserve_counter,
                                       preferences, is_demo_owner, token_for, hash_token)
from app.notifications.templates import render_email
from app.notifications.providers import get_provider, DeliveryError

logger = logging.getLogger(__name__)


class QuotaReached(Exception):
    pass


def ineligible(db, delivery, event, recipient):
    if settings.email_configuration_error or is_demo_owner(db, delivery.owner_id):
        return "Email delivery disabled for this account"
    if not recipient or not recipient.active or recipient.owner_id != delivery.owner_id or event.owner_id != delivery.owner_id:
        return "Recipient unavailable"
    if not hmac.compare_digest(delivery.recipient_fingerprint, hash_token(token_for(recipient, "unsubscribe"))):
        return "Recipient subscription or security key changed"
    if event.event_type == "verification":
        context = json.loads(event.context_json)
        if (recipient.verified_at or not recipient.verification_hash or not recipient.verification_expires_at
                or aware(recipient.verification_expires_at) <= now_utc()
                or context["verification_generation"] != recipient.verification_generation):
            return "Verification request expired or superseded"
    else:
        pref = preferences(db, delivery.owner_id)
        if not recipient.verified_at or not pref or not pref.enabled:
            return "Notifications disabled or recipient unverified"
        if event.event_type != "test" and event.event_type not in json.loads(pref.event_types):
            return "Event type disabled"
    return ""


def claim_one():
    if settings.email_configuration_error:
        return None
    with SessionLocal() as db:
        # Shared short transaction lock also gives SQLite safe multi-process claims.
        counter_row(db, "delivery-claim-lock")
        now = now_utc()
        row = db.scalar(select(Delivery).where(or_(
            and_(Delivery.state == "pending", Delivery.next_retry_at <= now),
            and_(Delivery.state == "claimed", Delivery.claimed_until <= now)
        )).order_by(Delivery.next_retry_at, Delivery.id).with_for_update(skip_locked=True).limit(1))
        if not row:
            db.commit()
            return None
        event, recipient = db.get(Event, row.event_id), db.get(Recipient, row.recipient_id)
        if row.state == "claimed":
            old = db.scalar(select(Attempt).where(Attempt.delivery_id == row.id,
                            Attempt.attempt_number == row.attempts, Attempt.state == "claimed"))
            if old:
                old.state, old.reason = "abandoned", "Expired worker claim recovered"
        reason = ineligible(db, row, event, recipient)
        if aware(row.created_at) + timedelta(hours=settings.notification_max_age_hours) <= now:
            reason = "Maximum notification age exceeded"
        if reason or row.attempts >= settings.notification_max_retries + 1:
            row.state = "skipped" if reason else "failed"
            row.failure_reason = reason or "Maximum delivery attempts exceeded"
            row.claim_token = ""
            row.claimed_until = None
            db.commit()
            return "processed"
        day = now.date().isoformat()
        try:
            with db.begin_nested():
                if (not reserve_counter(db, f"send:global:{day}", settings.notification_daily_global_limit)
                    or not reserve_counter(db, f"send:user:{row.owner_id}:{day}", settings.notification_daily_user_limit)):
                    raise QuotaReached()
        except QuotaReached:
            row.state = "pending"
            row.claimed_until = None
            row.claim_token = ""
            row.failure_reason = "Daily email quota reached; deferred"
            row.next_retry_at = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            db.commit()
            return "processed"
        row.state = "claimed"
        row.attempts += 1
        row.claim_token = secrets.token_hex(16)
        row.claimed_until = now + timedelta(seconds=settings.notification_provider_timeout_seconds + 45)
        db.add(Attempt(owner_id=row.owner_id, delivery_id=row.id, attempt_number=row.attempts, state="claimed"))
        # Templates are deterministic for retries; only backend-generated links.
        packet = {"id": row.id, "claim": row.claim_token, "attempt": row.attempts,
                  "sender": row.sender, "reply_to": row.reply_to, "recipient": recipient.email,
                  "content": render_email(event, recipient),
                  "idempotency_key": f"devpilot-delivery-{event.dedup_key}-{row.recipient_id}"}
        db.commit()
        return packet


def finish(packet, *, provider_id="", failure=None):
    with SessionLocal() as db:
        counter_row(db, "delivery-claim-lock")
        row = db.scalar(select(Delivery).where(Delivery.id == packet["id"], Delivery.state == "claimed",
                        Delivery.claim_token == packet["claim"]).with_for_update())
        if not row:
            return
        attempt = db.scalar(select(Attempt).where(Attempt.delivery_id == row.id, Attempt.attempt_number == packet["attempt"]))
        row.claimed_until, row.claim_token = None, ""
        if failure is None:
            row.state, row.provider_id, row.sent_at = "sent", provider_id, now_utc()
            row.failure_reason = ""
            attempt.state = "sent"
        else:
            terminal = failure.permanent or row.attempts >= settings.notification_max_retries + 1
            row.state = "failed" if terminal else "pending"
            row.failure_reason = "Email provider rejected delivery" if terminal else "Email provider unavailable; retry scheduled"
            row.next_retry_at = now_utc() + timedelta(seconds=max(failure.retry_after, min(21600, 60 * 2 ** (row.attempts - 1))))
            attempt.state, attempt.reason = row.state, row.failure_reason
        db.commit()


async def deliver_batch(stop_event=None):
    for _ in range(settings.notification_batch_size):
        if (stop_event and stop_event.is_set()) or settings.email_configuration_error:
            break
        packet = claim_one()
        if packet is None:
            break
        if packet == "processed":
            continue
        try:
            # Recheck removal/preferences/demo immediately before network use.
            with SessionLocal() as db:
                counter_row(db, "delivery-claim-lock")
                row = db.get(Delivery, packet["id"])
                if (not row or row.state != "claimed" or row.claim_token != packet["claim"]
                        or not row.claimed_until or aware(row.claimed_until) <= now_utc()):
                    continue
                reason = ineligible(db, row, db.get(Event, row.event_id), db.get(Recipient, row.recipient_id))
                if reason:
                    row.state, row.failure_reason = "skipped", reason
                    row.claimed_until, row.claim_token = None, ""
                    attempt = db.scalar(select(Attempt).where(Attempt.delivery_id == row.id, Attempt.attempt_number == row.attempts))
                    attempt.state, attempt.reason = "skipped", reason
                    db.commit()
                    continue
            async with asyncio.timeout(settings.notification_provider_timeout_seconds):
                provider_id = await get_provider().send(**{key:packet[key] for key in
                    ("sender", "reply_to", "recipient", "content", "idempotency_key")})
            finish(packet, provider_id=provider_id)
        except asyncio.CancelledError:
            # Leave the durable lease to expire; retry uses the same idempotency key.
            raise
        except DeliveryError as exc:
            finish(packet, failure=exc)
        except Exception:
            finish(packet, failure=DeliveryError("Email provider failure"))
        # Respect small provider request-rate quotas; sleep is interruptible.
        if stop_event:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=0.6)
            except asyncio.TimeoutError:
                pass


async def notification_loop(stop_event):
    while not stop_event.is_set():
        try:
            await deliver_batch(stop_event)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning("Notification delivery cycle failed; pending outbox retained")
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=settings.notification_worker_interval_seconds)
        except asyncio.TimeoutError:
            pass
