"""All tests use an isolated in-memory database, never backend/.env data."""
import os
os.environ.update(DATABASE_URL="sqlite://", ENVIRONMENT="test", PUBLIC_DEMO="false",
                  MONITOR_ENABLED="false", ALLOW_LOCAL_MONITORING="false",
                  SECRET_KEY="test-secret-for-isolated-tests-only", INTEGRATION_ENCRYPTION_KEY="",
                  EMAIL_NOTIFICATIONS_ENABLED="false", RESEND_API_KEY="", EMAIL_FROM_ADDRESS="")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app, _rate_windows, _global_window
from app.models import User, Project, Service, Deployment
from app.security import create_token


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    def dependency():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = dependency
    monkeypatch.setattr("app.monitor.SessionLocal", factory)
    monkeypatch.setattr("app.notifications.worker.SessionLocal", factory)
    async def idle_notifications(stop_event):
        await stop_event.wait()
    monkeypatch.setattr("app.main.notification_loop", idle_notifications)
    def prohibit_provider():
        pytest.fail("Real email provider calls are forbidden in tests")
    monkeypatch.setattr("app.notifications.worker.get_provider", prohibit_provider)
    _rate_windows.clear()
    _global_window[:] = [0, 0]
    yield factory
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


@pytest.fixture
def owned(isolated_db):
    with isolated_db() as db:
        a = User(email="owner@example.com", full_name="Owner", password_hash="unused")
        b = User(email="other@example.com", full_name="Other", password_hash="unused")
        db.add_all([a, b]); db.flush()
        project = Project(owner_id=a.id, name="Owned")
        db.add(project); db.flush()
        service = Service(project_id=project.id, name="API", url="https://approved.example/health")
        db.add(service); db.flush()
        deployment = Deployment(owner_id=a.id, project_id=project.id, service_id=service.id,
                                provider_deployment_id="test", state="ready")
        db.add(deployment); db.commit()
        return a, b, project, service, deployment


def auth(user):
    return {"Authorization": f"Bearer {create_token(user.id)}"}
