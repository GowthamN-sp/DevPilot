"""Evidence-based temporal correlation between a deployment and service health."""
from datetime import timedelta, timezone
from statistics import median
from sqlalchemy import select
from app.models import Deployment, HealthResult, Incident
from app.notifications.service import release_event

def _aware(value):
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value

def assess_release(db, deployment: Deployment):
    previous_assessment = deployment.release_assessment
    if deployment.state in ("error", "failed") and previous_assessment != "deployment_failed":
        release_event(db, deployment, "deployment_failed")
    if not deployment.service_id or not deployment.created_at:
        deployment.release_assessment = "not_assessed"
        deployment.release_summary = "No monitored service could be matched to this deployment."
        return
    created = _aware(deployment.created_at)
    if deployment.state in ("error", "failed"):
        deployment.release_assessment = "deployment_failed"
        deployment.release_summary = (
            "The hosting provider marked this deployment as failed. "
            "This is a deployment failure signal, not proof of a service outage."
        )
        title = f"Deployment failed: {deployment.provider_project_name}"
        existing = db.scalar(select(Incident).where(
            Incident.service_id == deployment.service_id,
            Incident.title == title,
            Incident.status == "open",
        ))
        if not existing:
            db.add(Incident(
                project_id=deployment.project_id,
                service_id=deployment.service_id,
                title=title,
                severity="critical",
                status="open",
                details=deployment.release_summary,
            ))
        return
    rows = db.scalars(select(HealthResult).where(
        HealthResult.service_id == deployment.service_id
    ).order_by(HealthResult.checked_at.asc())).all()
    before = [r for r in rows if created - timedelta(minutes=30) <= _aware(r.checked_at) < created]
    after = [r for r in rows if created <= _aware(r.checked_at) <= created + timedelta(minutes=30)]
    if len(before) < 2 or len(after) < 2:
        deployment.release_assessment = "insufficient_data"
        deployment.release_summary = (
            f"Need at least 2 health checks before and 2 after deployment; "
            f"found {len(before)} before and {len(after)} after."
        )
        return
    baseline = [r.response_ms for r in before if r.response_ms is not None]
    recent = [r.response_ms for r in after if r.response_ms is not None]
    unhealthy = [r for r in after if r.status in ("down", "degraded")]
    latency_regression = bool(baseline and recent and median(recent) >= max(median(baseline) * 2, median(baseline) + 100))
    if unhealthy or latency_regression:
        deployment.release_assessment = "possible_regression"
        if previous_assessment != "possible_regression":
            release_event(db, deployment, "performance_regression")
        reasons = []
        if unhealthy:
            reasons.append(f"{len(unhealthy)} unhealthy checks followed the release")
        if latency_regression:
            reasons.append(f"median response time rose from {median(baseline):.0f} ms to {median(recent):.0f} ms")
        deployment.release_summary = "; ".join(reasons) + ". Temporal correlation only; this does not prove the deployment caused the issue."
        title = f"Possible release-related issue: {deployment.provider_project_name}"
        existing = db.scalar(select(Incident).where(
            Incident.service_id == deployment.service_id,
            Incident.title == title,
            Incident.status == "open",
        ))
        if not existing:
            db.add(Incident(
                project_id=deployment.project_id,
                service_id=deployment.service_id,
                title=title,
                severity="critical" if any(r.status == "down" for r in unhealthy) else "warning",
                status="open",
                details=deployment.release_summary,
            ))
    else:
        deployment.release_assessment = "no_regression_detected"
        deployment.release_summary = "No significant health regression detected in the available 30-minute post-release window."
