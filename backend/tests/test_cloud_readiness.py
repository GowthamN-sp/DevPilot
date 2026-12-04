import asyncio
import socket
from types import SimpleNamespace
import httpx
import pytest
from sqlalchemy import select, func
from app.core.config import settings, Settings
from app.database import get_db
from app.main import app
from app.models import User, Project, Service, HealthResult, Incident, Deployment
from app.seed_demo import seed_demo
from app import monitor, url_safety
from conftest import auth


@pytest.mark.parametrize("path", ["/api/projects", "/api/dashboard", "/api/incidents", "/api/audit", "/api/integrations", "/api/deployments"])
def test_auth_required(client, path):
    assert client.get(path).status_code in {401, 403}


def test_ownership_isolation(client, owned):
    owner, other, project, service, deployment = owned
    headers = auth(other)
    for path in [f"/api/projects/{project.id}/services", f"/api/services/{service.id}/history",
                 f"/api/services/{service.id}/summary", f"/api/projects/{project.id}/map",
                 f"/api/deployments/{deployment.id}"]:
        assert client.get(path, headers=headers).status_code == 404
    assert client.delete(f"/api/projects/{project.id}", headers=headers).status_code == 404
    assert client.post(f"/api/services/{service.id}/check", headers=headers).status_code == 404
    assert client.get("/api/deployments", headers=headers).json() == []
    assert client.get(f"/api/projects/{project.id}/services", headers=auth(owner)).status_code == 200


def test_demo_seed_and_backend_restrictions(client, isolated_db, monkeypatch):
    monkeypatch.setattr(settings, "public_demo", True)
    with isolated_db() as db:
        user = seed_demo(db)
        counts = [db.scalar(select(func.count()).select_from(model)) for model in (User, Project, Service, HealthResult, Incident, Deployment)]
        seed_demo(db)
        assert counts == [db.scalar(select(func.count()).select_from(model)) for model in (User, Project, Service, HealthResult, Incident, Deployment)]
        project = db.scalar(select(Project)); service = db.scalar(select(Service)); incident = db.scalar(select(Incident))
    session = client.post("/api/auth/demo")
    assert session.status_code == 200
    headers = {"Authorization": f"Bearer {session.json()['access_token']}"}
    for method, path, payload in [
        ("post", "/api/projects", {"name": "Intruder"}),
        ("delete", f"/api/projects/{project.id}", None),
        ("post", f"/api/projects/{project.id}/services", {"name":"Bad", "url":"https://example.com"}),
        ("post", f"/api/services/{service.id}/check", None),
        ("patch", f"/api/services/{service.id}/enabled?enabled=true", None),
        ("delete", f"/api/services/{service.id}", None),
        ("post", f"/api/incidents/{incident.id}/resolve", None),
        ("post", "/api/integrations/github", {"token":"test-credential"}),
        ("delete", "/api/integrations/github", None),
        ("post", "/api/integrations/vercel/import", {"project_id":project.id,"name":"Bad","url":"https://example.com"}),
        ("post", "/api/deployments/sync", None),
        ("post", "/api/recovery/demo/restart", None),
    ]:
        assert client.request(method, path, json=payload, headers=headers).status_code == 403, path
    assert client.get("/api/projects", headers=headers).status_code == 200
    assert client.post("/api/auth/register", json={"email":"test@example.com", "full_name":"Test", "password":"valid-password"}).status_code == 403


def records(address):
    return [(socket.AF_INET6 if ":" in address else socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))]


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.1", "169.254.169.254", "0.0.0.0", "192.168.1.1", "100.100.100.200", "::1", "fc00::1", "fe80::1", "::ffff:127.0.0.1", "224.0.0.1", "2002:7f00:1::", "64:ff9b::a9fe:a9fe"])
def test_ssrf_blocked_addresses(monkeypatch, address):
    monkeypatch.setattr(settings, "monitor_allowed_hosts", "approved.example")
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **kw: records(address))
    with pytest.raises(ValueError):
        url_safety.resolve_target("https://approved.example/health")


def test_ssrf_policy_and_local_opt_in(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **kw: records("127.0.0.1"))
    for url in ["file:///etc/passwd", "http://localhost:8001/health", "https://user:pass@example.com", "https://example.com:8080", "https://unapproved.example"]:
        with pytest.raises(ValueError): url_safety.resolve_target(url)
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "allow_local_monitoring", True)
    assert "127.0.0.1:8001" in url_safety.resolve_target("http://localhost:8001/health")[0]
    monkeypatch.setattr(settings, "public_demo", True)
    with pytest.raises(ValueError): url_safety.resolve_target("http://localhost:8001/health")


def test_pinned_dns_redirect_and_size_limits(monkeypatch):
    monkeypatch.setattr(settings, "monitor_allowed_hosts", "approved.example")
    resolutions, requests = [], []
    def resolve(*a, **kw):
        resolutions.append(1)
        return records("93.184.216.34" if len(resolutions) == 1 else "127.0.0.1")
    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    def handler(request):
        requests.append(request)
        return httpx.Response(302, headers={"Location":"http://169.254.169.254/"}, stream=Body(b"redirect"))
    real_client = httpx.AsyncClient
    monkeypatch.setattr(url_safety.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    assert asyncio.run(url_safety.fetch_status("https://approved.example/health")) == 302
    assert len(resolutions) == len(requests) == 1
    assert requests[0].url.host == "93.184.216.34"
    assert requests[0].headers["Host"] == "approved.example"
    assert requests[0].extensions["sni_hostname"] == "approved.example"
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **kw: records("93.184.216.34"))
    monkeypatch.setattr(settings, "monitor_max_response_bytes", 1024)
    monkeypatch.setattr(url_safety.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=Body(b"x"*2048))), **kw))
    with pytest.raises(ValueError): asyncio.run(url_safety.fetch_status("https://approved.example"))


class Body(httpx.AsyncByteStream):
    def __init__(self, content): self.content = content
    async def __aiter__(self): yield self.content


def test_monitor_concurrency_and_overlap(monkeypatch):
    active, peak, calls = 0, 0, []
    async def fake(sid):
        nonlocal active, peak
        active += 1; peak = max(peak, active); calls.append(sid)
        await asyncio.sleep(0.01)
        active -= 1
    async def run():
        monkeypatch.setattr(monitor, "_semaphore", asyncio.Semaphore(2))
        monkeypatch.setattr(monitor, "_check_service", fake)
        await asyncio.gather(*(monitor.check_service(sid) for sid in [1, 1, 2, 3, 4]))
    asyncio.run(run())
    assert peak == 2 and calls.count(1) == 1 and not monitor._inflight


def test_incident_dedup_timeout_and_credential_redaction(owned, isolated_db, monkeypatch):
    service = owned[3]
    async def fail(url): raise RuntimeError("password=TOP-SECRET https://credential@example.com")
    monkeypatch.setattr(monitor, "fetch_status", fail)
    asyncio.run(monitor.check_service(service.id)); asyncio.run(monitor.check_service(service.id))
    with isolated_db() as db:
        assert db.scalar(select(func.count(Incident.id))) == 1
        assert all("TOP-SECRET" not in h.error for h in db.scalars(select(HealthResult)))
    async def timeout(url): raise TimeoutError()
    monkeypatch.setattr(monitor, "fetch_status", timeout)
    asyncio.run(monitor.check_service(service.id))
    with isolated_db() as db:
        assert db.scalars(select(HealthResult).order_by(HealthResult.id.desc())).first().error == "Health check timed out"
    async def healthy(url): return 200
    monkeypatch.setattr(monitor, "fetch_status", healthy)
    asyncio.run(monitor.check_service(service.id))
    with isolated_db() as db:
        assert db.scalar(select(Incident)).status == "resolved"


def test_total_timeout(monkeypatch):
    monkeypatch.setattr(settings, "monitor_timeout_seconds", 0.01)
    async def slow_resolve(*a, **kw): await asyncio.sleep(1)
    monkeypatch.setattr(url_safety.asyncio, "to_thread", slow_resolve)
    with pytest.raises(TimeoutError): asyncio.run(url_safety.fetch_status("https://approved.example"))


def test_health_database_failure(client):
    def broken():
        yield SimpleNamespace(execute=lambda *a: (_ for _ in ()).throw(RuntimeError("DATABASE_PASSWORD")))
    app.dependency_overrides[get_db] = broken
    response = client.get("/health")
    assert response.status_code == 503 and "DATABASE_PASSWORD" not in response.text


def test_production_recovery_denied(client, owned, monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr("subprocess.run", lambda *a, **kw: pytest.fail("Docker must not execute"))
    assert client.post("/api/recovery/demo/restart", headers=auth(owned[0])).status_code == 403
    assert client.get(f"/api/services/{owned[3].id}/logs", headers=auth(owned[0])).status_code == 403


def test_validation_and_rate_limit(client):
    response = client.post("/api/auth/register", json={"email":"bad", "password":"SECRET"})
    assert response.status_code == 422 and "SECRET" not in response.text
    for _ in range(20): client.get("/api/auth/me")
    assert client.get("/api/auth/me").status_code == 429


def test_production_settings_and_encryption(monkeypatch):
    with pytest.raises(ValueError): Settings(_env_file=None, environment="production")
    cfg = Settings(_env_file=None, environment="production", secret_key="a"*40,
                   database_url="postgres://test:test@db.example/test?sslmode=require",
                   frontend_origin="https://devpilot.example")
    assert cfg.database_url.startswith("postgresql+psycopg://")
    from cryptography.fernet import Fernet
    from app.integrations.crypto import encrypt_secret, decrypt_secret
    monkeypatch.setattr(settings, "integration_encryption_key", Fernet.generate_key().decode())
    encrypted = encrypt_secret("provider-secret")
    assert "provider-secret" not in encrypted and decrypt_secret(encrypted) == "provider-secret"


def test_password_login_and_token_expiry(client):
    import jwt
    from datetime import datetime, timedelta, timezone
    payload = {"email":"tester@example.com", "full_name":"Tester", "password":"correct-password"}
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 200 and "password" not in response.text
    assert client.post("/api/auth/login", json={"email":payload["email"],"password":payload["password"]}).status_code == 200
    assert client.post("/api/auth/login", json={"email":payload["email"],"password":"wrong-password"}).status_code == 401
    user_id = response.json()["user"]["id"]
    for claims in [{"sub": str(user_id)}, {"sub":str(user_id), "exp":datetime.now(timezone.utc)-timedelta(minutes=1)}]:
        token = jwt.encode(claims, settings.secret_key, algorithm="HS256")
        assert client.get("/api/auth/me", headers={"Authorization":f"Bearer {token}"}).status_code == 401


def test_redact_local_logs():
    from app.redaction import redact_text
    raw = "password=secret-value token=token-value Authorization: Bearer bearer-value https://user:basic-value@example.com postgresql://user:db-value@example.com/db ghp_githubvalue"
    safe = redact_text(raw)
    for secret in ("secret-value", "token-value", "bearer-value", "basic-value", "db-value", "ghp_githubvalue"):
        assert secret not in safe


def test_public_demo_worker_preserves_other_data(owned, isolated_db, monkeypatch):
    monkeypatch.setattr(settings, "public_demo", True)
    async def forbidden(url): pytest.fail("Demo must not check ordinary service records")
    monkeypatch.setattr(monitor, "fetch_status", forbidden)
    asyncio.run(monitor.check_service(owned[3].id))
    with isolated_db() as db:
        assert db.scalar(select(func.count(HealthResult.id))) == 0
        assert db.get(Service, owned[3].id).status == "unknown"


def test_worker_retries_database_failure(monkeypatch, caplog):
    attempts = []
    stop = asyncio.Event()
    def broken_session():
        attempts.append(1)
        raise RuntimeError("private database details")
    async def next_cycle(awaitable, **kwargs):
        awaitable.close()
        if len(attempts) >= 2:
            stop.set()
            return True
        raise asyncio.TimeoutError()
    monkeypatch.setattr(monitor, "SessionLocal", broken_session)
    monkeypatch.setattr(monitor.asyncio, "wait_for", next_cycle)
    asyncio.run(monitor.monitor_loop(stop, 10))
    assert len(attempts) == 2
    assert "private database details" not in caplog.text


def test_worker_graceful_shutdown(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main
    completed = []
    async def worker(stop, interval):
        await stop.wait()
        completed.append(True)
    monkeypatch.setattr(settings, "monitor_enabled", True)
    monkeypatch.setattr(main, "monitor_loop", worker)
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
    assert completed == [True]
