"""Transactional event creation. No provider calls occur here."""
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from app.core.config import settings
from app.models import (User, Project, NotificationPreference as Preference,
                        NotificationRecipient as Recipient, NotificationEvent as Event,
                        NotificationDelivery as Delivery, NotificationCounter as Counter)
from app.redaction import redact_text

EVENT_TYPES = {"service_down", "service_recovered", "high_latency", "incident_created",
               "incident_resolved", "deployment_failed", "performance_regression"}


def now_utc():
    return datetime.now(timezone.utc)


def aware(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


def token_for(recipient, purpose):
    # Generation identifiers are not bearer tokens. Only their keyed digest is.
    generation = recipient.verification_generation if purpose == "verify" else recipient.unsubscribe_generation
    message = f"{purpose}:{recipient.id}:{generation}"
    return hmac.new(settings.secret_key.encode(), message.encode(), hashlib.sha256).hexdigest()


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def is_demo_owner(db, owner_id):
    user = db.get(User, owner_id)
    return not user or user.email == settings.demo_email or user.full_name == "DevPilot Fictional Demo"


def counter_row(db, scope):
    # Insert first obtains the SQLite write lock; FOR UPDATE serializes PostgreSQL.
    if db.bind.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    db.execute(insert(Counter).values(scope=scope, count=0, updated_at=now_utc()).on_conflict_do_nothing(index_elements=["scope"]))
    row = db.scalar(select(Counter).where(Counter.scope == scope).with_for_update())
    return row


def reserve_counter(db, scope, limit):
    row = counter_row(db, scope)
    if row.count >= limit:
        return False
    row.count += 1
    row.updated_at = now_utc()
    db.flush()
    return True


def preferences(db, owner_id):
    return db.get(Preference, owner_id)


def create_event(db, owner_id, event_type, dedup_key, scope, *, service_name="Application",
                 incident_ref="", status="", recipient=None, verification_generation=""):
    """Caller owns the transaction. A savepoint isolates optional outbox failures."""
    if settings.email_configuration_error:
        return None
    try:
        # sqlite3's legacy mode does not BEGIN for SELECT or SAVEPOINT. Ensure
        # releasing our savepoint cannot commit before the caller's transaction.
        connection = db.connection()
        if connection.dialect.name == "sqlite" and not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN")
        with db.begin_nested():
            if is_demo_owner(db, owner_id):
                return None
            pref = preferences(db, owner_id)
            special = event_type in {"verification", "test"}
            if not special and (not pref or not pref.enabled):
                return None
            # A tuple expresses alternative descriptions of one transition.
            candidates = event_type if isinstance(event_type, tuple) else (event_type,)
            if not special:
                enabled = set(json.loads(pref.event_types))
                event_type = next((kind for kind in candidates if kind in enabled), None)
                if not event_type:
                    return None
            key = hashlib.sha256(f"{owner_id}:{dedup_key}".encode()).hexdigest()
            if db.scalar(select(Event.id).where(Event.dedup_key == key)):
                return None
            timestamp = now_utc()
            if not special:
                # Serialize cooldown decisions across PostgreSQL emitters. A write
                # also serializes SQLite before the subsequent cooldown lookup.
                db.query(Preference).filter(Preference.owner_id == owner_id).update({Preference.updated_at: timestamp})
                db.flush()
                latest = db.scalar(select(Event).where(Event.owner_id == owner_id,
                                   Event.event_type == event_type, Event.scope == scope)
                                   .order_by(Event.created_at.desc()).limit(1))
                if latest and aware(latest.created_at) + timedelta(minutes=pref.cooldown_minutes) > timestamp:
                    return None
            context = {"service_name": redact_text(str(service_name))[:120],
                       "incident_ref": str(incident_ref)[:40], "status": str(status)[:40],
                       "dashboard_url": settings.email_dashboard_url,
                       "verification_generation": verification_generation}
            event = Event(owner_id=owner_id, event_type=event_type, dedup_key=key, scope=scope,
                          context_json=json.dumps(context), created_at=timestamp)
            db.add(event)
            db.flush()
            recipients = [recipient] if recipient else db.scalars(select(Recipient).where(
                Recipient.owner_id == owner_id, Recipient.active.is_(True), Recipient.verified_at.is_not(None))).all()
            for target in recipients:
                if target.owner_id != owner_id or not target.active:
                    continue
                db.add(Delivery(owner_id=owner_id, event_id=event.id, recipient_id=target.id,
                                recipient_fingerprint=hash_token(token_for(target, "unsubscribe")),
                                sender=settings.email_from_address, reply_to=settings.email_reply_to,
                                created_at=timestamp, next_retry_at=timestamp))
            db.flush()
            return event
    except (SQLAlchemyError, ValueError, TypeError):
        # No raw exceptions: they can contain SQL parameters or credentials.
        import logging
        logging.getLogger(__name__).warning("Optional notification outbox write failed")
        return None


def service_event(db, service, kind, key, incident_ref=""):
    if settings.email_configuration_error:
        return None
    owner_id = db.scalar(select(Project.owner_id).where(Project.id == service.project_id))
    return create_event(db, owner_id, kind, key, f"service:{service.id}",
                        service_name=service.name, incident_ref=incident_ref, status=service.status)


def release_event(db, deployment, kind):
    if settings.email_configuration_error:
        return None
    return create_event(db, deployment.owner_id, (kind, "incident_created"),
                        f"deployment:{deployment.id}:{kind}", f"deployment:{deployment.id}",
                        service_name=deployment.provider_project_name, status=kind)


def issue_verification(db, recipient):
    recipient.verification_generation = secrets.token_hex(16)
    recipient.verification_expires_at = now_utc() + timedelta(minutes=30)
    recipient.last_verification_at = now_utc()
    recipient.verification_hash = hash_token(token_for(recipient, "verify"))
    db.flush()
    return create_event(db, recipient.owner_id, "verification",
                        f"verify:{recipient.id}:{recipient.verification_generation}", f"recipient:{recipient.id}",
                        recipient=recipient, verification_generation=recipient.verification_generation,
                        status="verification required")
