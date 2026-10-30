import asyncio
import time
import httpx
from datetime import datetime, timezone
from sqlalchemy import select
from app.database import SessionLocal
from app.models import Service, HealthResult, Incident
from app.url_safety import validate_monitor_url

async def check_service(service_id: int):
    with SessionLocal() as db:
        service = db.get(Service, service_id)
        if not service or not service.enabled:
            return
        url = service.url
    started = time.perf_counter()
    status, code, error, latency = "down", None, "", None
    try:
        validate_monitor_url(url)
        async with httpx.AsyncClient(timeout=6, follow_redirects=False, trust_env=False) as client:
            response = await client.get(url)
            code = response.status_code
            latency = (time.perf_counter() - started) * 1000
            status = "up" if 200 <= response.status_code < 400 else (
                "degraded" if response.status_code < 500 else "down"
            )
            if response.status_code >= 400:
                error = f"HTTP {response.status_code}"
            if response.is_redirect:
                error = "Redirect not followed; register the final health-check URL"
                status = "degraded"
    except Exception as exc:
        error = str(exc)[:480]
        latency = (time.perf_counter() - started) * 1000
    with SessionLocal() as db:
        service = db.get(Service, service_id)
        if not service:
            return
        previous = service.status
        service.status = status
        service.response_ms = round(latency, 2) if latency is not None else None
        service.last_checked_at = datetime.now(timezone.utc)
        db.add(HealthResult(service_id=service_id, status=status, response_ms=service.response_ms,
                            http_status=code, error=error))
        if status == "down" and previous != "down":
            db.add(Incident(project_id=service.project_id, service_id=service.id,
                            title=f"{service.name} is unreachable", severity="critical",
                            details=error or "Health check failed"))
        elif status == "up" and previous == "down":
            incident = db.scalar(select(Incident).where(
                Incident.service_id == service.id, Incident.status == "open"
            ).order_by(Incident.created_at.desc()))
            if incident:
                incident.status = "resolved"
                incident.resolved_at = datetime.now(timezone.utc)
        db.commit()

async def monitor_loop(stop_event: asyncio.Event, interval: int):
    while not stop_event.is_set():
        with SessionLocal() as db:
            ids = list(db.scalars(select(Service.id).where(Service.enabled.is_(True))).all())
        # Keep this lightweight on 8 GB machines; checks are sequential by design.
        for service_id in ids:
            await check_service(service_id)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=max(10, interval))
        except asyncio.TimeoutError:
            pass
