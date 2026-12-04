import asyncio
import logging
import time
from datetime import datetime, timezone
from sqlalchemy import select, text
from app.core.config import settings
from app.database import SessionLocal
from app.models import Service, HealthResult, Incident, Project, User
from app.url_safety import fetch_status
from app.notifications.service import service_event, preferences

logger = logging.getLogger(__name__)
_inflight = set()
_semaphore = asyncio.Semaphore(settings.monitor_concurrency)


async def check_service(service_id: int):
    if service_id in _inflight:
        return
    _inflight.add(service_id)
    try:
        async with _semaphore:
            await _check_service(service_id)
    finally:
        _inflight.discard(service_id)


async def _check_service(service_id: int):
    with SessionLocal() as db:
        # Transaction-scoped locks are released on crash, shutdown and commit.
        if db.bind.dialect.name == "postgresql":
            if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": service_id}):
                return
        service = db.get(Service, service_id)
        if not service or not service.enabled:
            return
        if settings.public_demo:
            if not settings.demo_live_url or service.url != settings.demo_live_url:
                return
            owner = db.scalar(select(User.email).join(Project, Project.owner_id == User.id)
                              .where(Project.id == service.project_id))
            if owner != settings.demo_email:
                return
        started = time.perf_counter()
        previous_status, previous_latency = service.status, service.response_ms
        status, code, error = "down", None, ""
        try:
            # One attempt per interval; the next cycle is the controlled retry.
            code = await fetch_status(service.url)
            status = "up" if 200 <= code < 300 else "degraded" if code < 500 else "down"
            if 300 <= code < 400:
                error = "Redirect blocked; use the final health-check URL"
            elif code >= 400:
                error = f"HTTP {code}"
        except (TimeoutError, asyncio.TimeoutError):
            error = "Health check timed out"
        except Exception:
            error = "Health check failed or destination blocked"
        service.status = status
        service.response_ms = round((time.perf_counter() - started) * 1000, 2)
        service.last_checked_at = datetime.now(timezone.utc)
        result = HealthResult(service_id=service_id, status=status, response_ms=service.response_ms,
                              http_status=code, error=error)
        db.add(result)
        title = f"{service.name} is unreachable"
        incidents = db.scalars(select(Incident).where(Incident.service_id == service.id,
                                Incident.title == title, Incident.status == "open")).all()
        if status == "down" and not incidents:
            incident = Incident(project_id=service.project_id, service_id=service.id,
                                title=title, severity="critical", details=error or "Health check failed")
            db.add(incident)
            db.flush()
            service_event(db, service, ("service_down", "incident_created") if previous_status != "down" else "incident_created",
                          f"incident:{incident.id}:opened", incident.id)
        elif status == "up":
            for incident in incidents:
                incident.status = "resolved"
                incident.resolved_at = datetime.now(timezone.utc)
                service_event(db, service, ("service_recovered", "incident_resolved"),
                              f"incident:{incident.id}:resolved", incident.id)
        if not settings.email_configuration_error:
            owner_id = db.scalar(select(Project.owner_id).where(Project.id == service.project_id))
            pref = preferences(db, owner_id)
            if pref and status == "up" and service.response_ms > pref.response_time_threshold_ms and (
                    previous_status != "up" or previous_latency is None or previous_latency <= pref.response_time_threshold_ms):
                db.flush()
                service_event(db, service, "high_latency", f"check:{result.id}:latency")
            if status == "up" and previous_status == "down" and not incidents:
                db.flush()
                service_event(db, service, "service_recovered", f"check:{result.id}:recovered")
        db.commit()


async def monitor_loop(stop_event: asyncio.Event, interval: int):
    while not stop_event.is_set():
        try:
            last_id = 0
            while not stop_event.is_set():
                with SessionLocal() as db:
                    ids = list(db.scalars(select(Service.id).where(Service.enabled.is_(True),
                                           Service.id > last_id).order_by(Service.id)
                                           .limit(settings.monitor_concurrency)).all())
                if not ids:
                    break
                await asyncio.gather(*(check_service(sid) for sid in ids))
                last_id = ids[-1]
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning("Monitoring cycle failed; retrying next interval")
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=max(10, interval))
        except asyncio.TimeoutError:
            pass
