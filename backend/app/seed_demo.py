"""Idempotent fictional dataset. Run after migrations: python -m app.seed_demo."""
import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, text
from app.core.config import settings
from app.database import SessionLocal
from app.models import User, Project, Service, HealthResult, Incident, Deployment
from app.security import hash_password


def seed_demo(db):
    if not settings.public_demo:
        raise RuntimeError("Set PUBLIC_DEMO=true before seeding")
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(7349192)"))
    user = db.scalar(select(User).where(User.email == settings.demo_email))
    if user:
        # Never appropriate an existing real account or reset its password/data.
        if user.full_name != "DevPilot Fictional Demo":
            raise RuntimeError("Demo email is already in use by another account")
        return user
    user = User(email=settings.demo_email, full_name="DevPilot Fictional Demo",
                password_hash=hash_password(secrets.token_urlsafe(32)))
    db.add(user)
    db.flush()
    now = datetime.now(timezone.utc)
    for index, name in enumerate(("Orbit Commerce", "Atlas Studio")):
        project = Project(owner_id=user.id, name=name, description="Simulated portfolio dataset; no real customer traffic")
        db.add(project)
        db.flush()
        for offset, service_name in enumerate(("Storefront", "Orders API")):
            service = Service(project_id=project.id, name=service_name,
                              service_type="frontend" if offset == 0 else "api",
                              url=f"https://sample-{index}-{offset}.example/health", enabled=False,
                              status="degraded" if offset else "up", response_ms=260 if offset else 92,
                              last_checked_at=now)
            db.add(service)
            db.flush()
            for sample in range(24):
                db.add(HealthResult(service_id=service.id, status="degraded" if offset and sample > 19 else "up",
                                    response_ms=90 + sample * (7 if offset else 1), http_status=200,
                                    checked_at=now - timedelta(minutes=(23 - sample) * 5)))
            if offset:
                db.add(Incident(project_id=project.id, service_id=service.id,
                                title="Simulated elevated API latency", severity="warning",
                                details="Fictional incident for exploring the dashboard"))
                db.add(Incident(project_id=project.id, service_id=service.id,
                                title="Simulated previous outage", status="resolved", severity="critical",
                                created_at=now-timedelta(days=1), resolved_at=now-timedelta(hours=23),
                                details="Fictional resolved incident"))
            db.add(Deployment(owner_id=user.id, project_id=project.id, service_id=service.id,
                              provider="vercel", provider_deployment_id=f"sample-{index}-{offset}",
                              provider_project_name=name, deployment_url=service.url, state="ready",
                              target="production", repository="fictional/demo", branch="main",
                              commit_sha="a" * 40, commit_message="Simulated release", commit_author="Demo Team",
                              created_at=now-timedelta(minutes=45), ready_at=now-timedelta(minutes=44)))
    if settings.demo_live_url:
        from app.url_safety import validate_monitor_url
        validate_monitor_url(settings.demo_live_url)
        db.add(Service(project_id=project.id, name="Optional live check (operator approved)",
                       service_type="external", url=settings.demo_live_url, enabled=True))
    db.commit()
    return user


if __name__ == "__main__":
    with SessionLocal() as session:
        seed_demo(session)
    print("Demo dataset is ready (existing data preserved).")
