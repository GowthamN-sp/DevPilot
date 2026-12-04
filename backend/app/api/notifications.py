"""Owner-scoped notification configuration. All delivery is queued."""
import hmac
import json
import secrets
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field, field_validator, ConfigDict
from sqlalchemy import select, func, update
from sqlalchemy.orm import Session
from app.core.config import settings
from app.database import get_db
from app.models import (User, NotificationPreference as Preference, NotificationRecipient as Recipient,
                        NotificationEvent as Event, NotificationDelivery as Delivery, NotificationAttempt as Attempt)
from app.security import current_user
from app.notifications.service import (EVENT_TYPES, now_utc, aware, token_for, hash_token,
    reserve_counter, create_event, issue_verification, is_demo_owner)

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


class NotificationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PreferenceIn(NotificationInput):
    enabled: bool = False
    event_types: list[str] = Field(default_factory=lambda: sorted(EVENT_TYPES), max_length=7)
    response_time_threshold_ms: int = Field(default=1000, ge=100, le=120000)
    cooldown_minutes: int = Field(default=30, ge=0, le=1440)

    @field_validator("event_types")
    @classmethod
    def known_events(cls, values):
        if not set(values) <= EVENT_TYPES or len(values) != len(set(values)):
            raise ValueError("Unsupported notification event")
        return values


class RecipientIn(NotificationInput):
    email: EmailStr = Field(max_length=255)


class TokenIn(NotificationInput):
    recipient_id: int = Field(gt=0)
    token: str = Field(min_length=64, max_length=64, pattern="^[a-f0-9]+$")


def defaults():
    return {"enabled": False, "event_types": sorted(EVENT_TYPES), "response_time_threshold_ms":1000,
            "cooldown_minutes":settings.notification_default_cooldown_minutes}


def owned_recipient(db, owner_id, recipient_id):
    row = db.scalar(select(Recipient).where(Recipient.id == recipient_id,
                    Recipient.owner_id == owner_id, Recipient.active.is_(True)).with_for_update())
    if not row:
        raise HTTPException(404, "Recipient not found")
    return row


def lock_owner(db, user_id):
    # Serialize recipient cap/preference mutations across PostgreSQL and SQLite.
    db.execute(update(User).where(User.id == user_id).values(full_name=User.full_name))


def require_delivery():
    if settings.email_configuration_error:
        raise HTTPException(503, settings.email_configuration_error)


def action_quota(db, user_id, action):
    scope = f"request:{action}:{user_id}:{now_utc().strftime('%Y-%m-%d-%H')}"
    if not reserve_counter(db, scope, 3):
        raise HTTPException(429, "Notification request limit reached; try again next hour")


@router.get("/preferences")
def get_preferences(db: Session = Depends(get_db), user: User = Depends(current_user)):
    row = db.get(Preference, user.id)
    values = defaults() if not row else {"enabled":row.enabled, "event_types":json.loads(row.event_types),
        "response_time_threshold_ms":row.response_time_threshold_ms, "cooldown_minutes":row.cooldown_minutes}
    return {**values, "public_demo":settings.public_demo, "available":not bool(settings.email_configuration_error),
            "availability_message":settings.email_configuration_error, "event_options":sorted(EVENT_TYPES)}


@router.put("/preferences")
def update_preferences(payload: PreferenceIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    lock_owner(db, user.id)
    row = db.get(Preference, user.id)
    if not row:
        row = Preference(owner_id=user.id)
        db.add(row)
    row.enabled, row.event_types = payload.enabled, json.dumps(payload.event_types)
    row.response_time_threshold_ms, row.cooldown_minutes = payload.response_time_threshold_ms, payload.cooldown_minutes
    db.commit()
    return {"ok":True}


@router.post("/disable")
def disable_notifications(db: Session = Depends(get_db), user: User = Depends(current_user)):
    lock_owner(db, user.id)
    row = db.get(Preference, user.id)
    if row:
        row.enabled = False
    db.execute(update(Recipient).where(Recipient.owner_id == user.id).values(
        verification_hash="", verification_expires_at=None))
    db.commit()
    return {"ok":True}


@router.get("/recipients")
def list_recipients(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = db.scalars(select(Recipient).where(Recipient.owner_id == user.id, Recipient.active.is_(True)).order_by(Recipient.id)).all()
    return [{"id":r.id, "email":r.email, "verified":bool(r.verified_at),
             "verification_expires_at":aware(r.verification_expires_at).isoformat() if r.verification_expires_at else None} for r in rows]


@router.post("/recipients", status_code=201)
def add_recipient(payload: RecipientIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    lock_owner(db, user.id)
    if db.scalar(select(func.count(Recipient.id)).where(Recipient.owner_id == user.id, Recipient.active.is_(True))) >= 5:
        raise HTTPException(400, "Maximum of five recipients per account")
    address = str(payload.email).lower()
    row = db.scalar(select(Recipient).where(Recipient.owner_id == user.id, Recipient.email == address))
    if row and row.active:
        raise HTTPException(409, "Recipient already exists")
    if not row:
        row = Recipient(owner_id=user.id, email=address)
        db.add(row)
    row.active, row.verified_at = True, None
    row.verification_hash, row.verification_generation = "", ""
    row.unsubscribe_generation = secrets.token_hex(16)
    db.commit()
    return {"id":row.id, "email":row.email, "verified":False}


@router.delete("/recipients/{recipient_id}")
def remove_recipient(recipient_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    lock_owner(db, user.id)
    row = owned_recipient(db, user.id, recipient_id)
    row.active, row.verification_hash = False, ""
    row.unsubscribe_generation = secrets.token_hex(16)
    db.commit()
    return {"ok":True}


@router.post("/recipients/{recipient_id}/verify")
def request_verification(recipient_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    require_delivery()
    lock_owner(db, user.id)
    row = owned_recipient(db, user.id, recipient_id)
    if row.verified_at:
        raise HTTPException(409, "Recipient already verified")
    if row.last_verification_at and aware(row.last_verification_at) + timedelta(minutes=1) > now_utc():
        raise HTTPException(429, "Wait before requesting another verification")
    action_quota(db, user.id, "verify")
    if not issue_verification(db, row):
        raise HTTPException(503, "Could not queue verification")
    db.commit()
    return {"ok":True, "message":"Verification queued; the link expires in 30 minutes"}


@router.post("/verify")
def complete_verification(payload: TokenIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    lock_owner(db, user.id)
    row = owned_recipient(db, user.id, payload.recipient_id)
    if (not row.verification_hash or not row.verification_expires_at or aware(row.verification_expires_at) <= now_utc()
            or not hmac.compare_digest(hash_token(payload.token), row.verification_hash)):
        raise HTTPException(400, "Verification link is invalid, expired or already used")
    row.verified_at, row.verification_hash, row.verification_expires_at = now_utc(), "", None
    db.commit()
    return {"ok":True}


@router.post("/test")
def test_notification(db: Session = Depends(get_db), user: User = Depends(current_user)):
    require_delivery()
    lock_owner(db, user.id)
    pref = db.get(Preference, user.id)
    if not pref or not pref.enabled:
        raise HTTPException(400, "Enable notifications before testing")
    if not db.scalar(select(Recipient.id).where(Recipient.owner_id == user.id, Recipient.active.is_(True), Recipient.verified_at.is_not(None))):
        raise HTTPException(400, "Add and verify a recipient before testing")
    action_quota(db, user.id, "test")
    if not create_event(db, user.id, "test", f"test:{secrets.token_hex(16)}", "test", status="test notification"):
        raise HTTPException(503, "Could not queue test notification")
    db.commit()
    return {"ok":True, "message":"Test notification queued"}


@router.post("/unsubscribe")
def unsubscribe(payload: TokenIn, db: Session = Depends(get_db)):
    # Explicit user action, not a GET: link scanners cannot disable subscriptions.
    if settings.public_demo:
        raise HTTPException(403, "Public demo is read-only")
    row = db.scalar(select(Recipient).where(Recipient.id == payload.recipient_id).with_for_update())
    if not row or not row.active or is_demo_owner(db, row.owner_id) or not hmac.compare_digest(token_for(row, "unsubscribe"), payload.token):
        raise HTTPException(400, "Unsubscribe link is invalid or already used")
    row.active, row.verification_hash = False, ""
    row.unsubscribe_generation = secrets.token_hex(16)
    db.commit()
    return {"ok":True}


@router.get("/history")
def history(page: int = Query(1, ge=1, le=10000), page_size: int = Query(20, ge=1, le=50),
            db: Session = Depends(get_db), user: User = Depends(current_user)):
    total = db.scalar(select(func.count(Delivery.id)).where(Delivery.owner_id == user.id))
    rows = db.execute(select(Delivery, Event.event_type, Recipient.email).join(Event, Event.id == Delivery.event_id)
        .join(Recipient, Recipient.id == Delivery.recipient_id).where(Delivery.owner_id == user.id,
        Event.owner_id == user.id, Recipient.owner_id == user.id).order_by(Delivery.id.desc()).offset((page-1)*page_size).limit(page_size)).all()
    ids = [r[0].id for r in rows]
    attempts = db.scalars(select(Attempt).where(Attempt.owner_id == user.id, Attempt.delivery_id.in_(ids)).order_by(Attempt.id)).all() if ids else []
    return {"page":page, "page_size":page_size, "total":total, "items":[{
        "id":d.id, "event_type":kind, "recipient":email, "state":d.state, "attempts":d.attempts,
        "created_at":aware(d.created_at).isoformat(), "sent_at":aware(d.sent_at).isoformat() if d.sent_at else None,
        "next_retry_at":aware(d.next_retry_at).isoformat() if d.state == "pending" else None,
        "failure_reason":d.failure_reason, "history":[{"state":a.state, "reason":a.reason,
        "attempt":a.attempt_number, "at":aware(a.created_at).isoformat()} for a in attempts if a.delivery_id == d.id]
        } for d,kind,email in rows]}
