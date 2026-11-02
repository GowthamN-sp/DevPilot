from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from app.monitoring.release_correlator import assess_release

class FakeQuery:
    def __init__(self, rows): self.rows = rows
    def where(self, *args): return self
    def order_by(self, *args): return self
    def all(self): return self.rows

class FakeScalarResult:
    def __init__(self, rows): self.rows = rows
    def all(self): return self.rows
    def __iter__(self): return iter(self.rows)

class FakeDB:
    def __init__(self, health): self.health = health; self.added = []
    def scalars(self, query): return FakeScalarResult(self.health)
    def scalar(self, query): return None
    def add(self, row): self.added.append(row)

def health(status, ms, at):
    return SimpleNamespace(status=status, response_ms=ms, checked_at=at)

def test_release_assessment_requires_enough_samples():
    now = datetime.now(timezone.utc)
    deployment = SimpleNamespace(service_id=5, created_at=now, release_assessment="", release_summary="",
                                 provider_project_name="demo", project_id=2, state="ready")
    db = FakeDB([health("up", 100, now - timedelta(minutes=5))])
    assess_release(db, deployment)
    assert deployment.release_assessment == "insufficient_data"

def test_release_assessment_flags_health_regression_and_explains_correlation():
    now = datetime.now(timezone.utc)
    deployment = SimpleNamespace(service_id=5, created_at=now, release_assessment="", release_summary="",
                                 provider_project_name="demo", project_id=2, state="ready")
    rows = [
        health("up", 100, now - timedelta(minutes=20)),
        health("up", 110, now - timedelta(minutes=10)),
        health("down", 500, now + timedelta(minutes=2)),
        health("down", 520, now + timedelta(minutes=4)),
    ]
    db = FakeDB(rows)
    assess_release(db, deployment)
    assert deployment.release_assessment == "possible_regression"
    assert "does not prove" in deployment.release_summary
    assert len(db.added) == 1


def test_provider_failed_deployment_is_flagged_without_health_samples():
    now = datetime.now(timezone.utc)
    deployment = SimpleNamespace(
        service_id=5, created_at=now, release_assessment="", release_summary="",
        provider_project_name="demo", project_id=2, state="error"
    )
    db = FakeDB([])
    assess_release(db, deployment)
    assert deployment.release_assessment == "deployment_failed"
    assert "provider marked this deployment as failed" in deployment.release_summary
    assert len(db.added) == 1
