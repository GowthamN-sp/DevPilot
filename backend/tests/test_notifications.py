import asyncio
import json
import secrets
from datetime import timedelta
from types import SimpleNamespace
import httpx
import pytest
from sqlalchemy import select, func
from app.core.config import settings, Settings
from app.models import (NotificationPreference as Preference, NotificationRecipient as Recipient,
    NotificationEvent as Event, NotificationDelivery as Delivery, NotificationAttempt as Attempt,
    NotificationCounter as Counter, Incident, Service, Deployment)
from app.notifications import service, worker
from app.notifications.providers import DeliveryError, ResendProvider
from app.notifications.templates import render_email
from app import monitor
from conftest import auth


@pytest.fixture
def notify(owned, isolated_db, monkeypatch):
    for key, value in {"email_notifications_enabled":True, "resend_api_key":"test-provider-key",
        "email_from_address":"notifications@example.com", "notification_dashboard_url":"https://dashboard.devpilot.test",
        "notification_daily_global_limit":90, "notification_daily_user_limit":20}.items():
        monkeypatch.setattr(settings, key, value)
    assert not settings.email_configuration_error, settings.email_configuration_error
    with isolated_db() as db:
        db.add(Preference(owner_id=owned[0].id, enabled=True, event_types=json.dumps(sorted(service.EVENT_TYPES)),
                          response_time_threshold_ms=300, cooldown_minutes=0))
        recipient = Recipient(owner_id=owned[0].id, email="alerts@example.com", verified_at=service.now_utc(),
                              unsubscribe_generation=secrets.token_hex(16))
        db.add(recipient);db.commit()
        return SimpleNamespace(owner=owned[0], other=owned[1], project=owned[2], service=owned[3],
                               deployment=owned[4], recipient=recipient)


def emit(factory, owner_id, kind="service_down", key="transition-1", scope="service:1"):
    with factory() as db:
        row=service.create_event(db,owner_id,kind,key,scope,service_name="Orders API",status="down")
        db.commit()
        return row


class FakeProvider:
    def __init__(self, error=None): self.calls=[];self.error=error
    async def send(self, **packet):
        self.calls.append(packet)
        if self.error: raise self.error
        return "mock-provider-id"


def rows(factory, model):
    with factory() as db: return list(db.scalars(select(model).order_by(model.id)))


def test_outbox_rollback_and_dedup(notify,isolated_db):
    with isolated_db() as db:
        service.create_event(db,notify.owner.id,"service_down","rollback","service:1")
        db.rollback()
    assert rows(isolated_db,Event)==[]
    emit(isolated_db,notify.owner.id)
    emit(isolated_db,notify.owner.id)
    assert len(rows(isolated_db,Event))==len(rows(isolated_db,Delivery))==1
    assert rows(isolated_db,Delivery)[0].state=="pending"


def test_incident_and_outbox_commit_together(notify,isolated_db):
    with isolated_db() as db:
        incident=Incident(project_id=notify.project.id,service_id=notify.service.id,title="Transition")
        db.add(incident);db.flush()
        service.service_event(db,db.get(Service,notify.service.id),("service_down","incident_created"),f"incident:{incident.id}:opened",incident.id)
        db.rollback()
    assert rows(isolated_db,Event)==[] and rows(isolated_db,Incident)==[]


def test_preferences_cooldown_and_overlap(notify,isolated_db):
    with isolated_db() as db:
        pref=db.get(Preference,notify.owner.id);pref.cooldown_minutes=30;db.commit()
    emit(isolated_db,notify.owner.id,key="one")
    emit(isolated_db,notify.owner.id,key="two")
    emit(isolated_db,notify.owner.id,kind=("service_down","incident_created"),key="one")
    assert len(rows(isolated_db,Event))==1
    with isolated_db() as db:
        pref=db.get(Preference,notify.owner.id);pref.enabled=False;db.commit()
    assert emit(isolated_db,notify.owner.id,key="three") is None


def test_monitor_downtime_and_recovery(notify,isolated_db,monkeypatch):
    async def down(url): return 503
    monkeypatch.setattr(monitor,"fetch_status",down)
    asyncio.run(monitor.check_service(notify.service.id));asyncio.run(monitor.check_service(notify.service.id))
    assert [e.event_type for e in rows(isolated_db,Event)]==["service_down"]
    async def up(url): return 200
    monkeypatch.setattr(monitor,"fetch_status",up)
    asyncio.run(monitor.check_service(notify.service.id));asyncio.run(monitor.check_service(notify.service.id))
    assert [e.event_type for e in rows(isolated_db,Event)]==["service_down","service_recovered"]
    assert rows(isolated_db,Incident)[0].status=="resolved"


def test_high_latency_transitions(notify,isolated_db,monkeypatch):
    ticks=iter([0,0.5,1,1.5,2,2.1,3,3.6])
    monkeypatch.setattr(monitor.time,"perf_counter",lambda:next(ticks))
    async def up(url): return 200
    monkeypatch.setattr(monitor,"fetch_status",up)
    for _ in range(4): asyncio.run(monitor.check_service(notify.service.id))
    assert [e.event_type for e in rows(isolated_db,Event)]==["high_latency","high_latency"]


def test_incident_preference_fallback_and_manual_resolution(client,notify,isolated_db,monkeypatch):
    with isolated_db() as db:
        pref=db.get(Preference,notify.owner.id);pref.event_types=json.dumps(["incident_created","incident_resolved"]);db.commit()
    async def down(url): return 503
    monkeypatch.setattr(monitor,"fetch_status",down)
    asyncio.run(monitor.check_service(notify.service.id))
    incident=rows(isolated_db,Incident)[0]
    for _ in range(2):
        assert client.post(f"/api/incidents/{incident.id}/resolve",headers=auth(notify.owner)).status_code==200
    assert [e.event_type for e in rows(isolated_db,Event)]==["incident_created","incident_resolved"]


def test_deployment_failure_and_regression(notify,isolated_db):
    from app.monitoring.release_correlator import assess_release
    from app.models import HealthResult
    with isolated_db() as db:
        deployment=db.get(Deployment,notify.deployment.id)
        deployment.created_at=service.now_utc();deployment.state="error"
        assess_release(db,deployment);assess_release(db,deployment);db.commit()
    assert [e.event_type for e in rows(isolated_db,Event)]==["deployment_failed"]
    with isolated_db() as db:
        deployment=db.get(Deployment,notify.deployment.id);deployment.state="ready"
        for minutes,status,latency in [(-10,"up",100),(-5,"up",110),(2,"down",600),(4,"down",620)]:
            db.add(HealthResult(service_id=deployment.service_id,status=status,response_ms=latency,
                               checked_at=service.aware(deployment.created_at)+timedelta(minutes=minutes)))
        db.flush();assess_release(db,deployment);assess_release(db,deployment);db.commit()
    assert [e.event_type for e in rows(isolated_db,Event)]==["deployment_failed","performance_regression"]


def test_verification_single_use_expiry_and_ownership(client,notify,isolated_db):
    with isolated_db() as db:
        recipient=db.get(Recipient,notify.recipient.id);recipient.verified_at=None;db.commit()
    path=f"/api/notifications/recipients/{notify.recipient.id}/verify"
    assert client.post(path,headers=auth(notify.other)).status_code==404
    assert client.post(path,headers=auth(notify.owner)).status_code==200
    with isolated_db() as db:
        recipient=db.get(Recipient,notify.recipient.id);token=service.token_for(recipient,"verify")
        assert recipient.verification_hash != token and token not in rows(isolated_db,Event)[0].context_json
    payload={"recipient_id":notify.recipient.id,"token":token}
    assert client.post("/api/notifications/verify",json=payload,headers=auth(notify.other)).status_code==404
    with isolated_db() as db:
        recipient=db.get(Recipient,notify.recipient.id);recipient.verification_expires_at=service.now_utc()-timedelta(seconds=1);db.commit()
    assert client.post("/api/notifications/verify",json=payload,headers=auth(notify.owner)).status_code==400
    with isolated_db() as db:
        recipient=db.get(Recipient,notify.recipient.id);recipient.verification_expires_at=service.now_utc()+timedelta(minutes=5);db.commit()
    assert client.post("/api/notifications/verify",json=payload,headers=auth(notify.owner)).status_code==200
    assert client.post("/api/notifications/verify",json=payload,headers=auth(notify.owner)).status_code==400
    assert token not in client.get("/api/notifications/recipients",headers=auth(notify.owner)).text


def test_ownership_recipient_limit_and_test_throttle(client,notify,isolated_db):
    assert client.delete(f"/api/notifications/recipients/{notify.recipient.id}",headers=auth(notify.other)).status_code==404
    assert client.get("/api/notifications/recipients",headers=auth(notify.other)).json()==[]
    for index in range(4):
        assert client.post("/api/notifications/recipients",json={"email":f"r{index}@example.com"},headers=auth(notify.owner)).status_code==201
    assert client.post("/api/notifications/recipients",json={"email":"extra@example.com"},headers=auth(notify.owner)).status_code==400
    for _ in range(3): assert client.post("/api/notifications/test",headers=auth(notify.owner)).status_code==200
    assert client.post("/api/notifications/test",headers=auth(notify.owner)).status_code==429
    assert client.get("/api/notifications/history",headers=auth(notify.other)).json()["total"]==0
    assert client.get("/api/notifications/history?page_size=1",headers=auth(notify.owner)).json()["total"]==3


def test_success_retry_and_permanent_failure(notify,isolated_db,monkeypatch):
    emit(isolated_db,notify.owner.id)
    provider=FakeProvider(DeliveryError("token=PRIVATE-PROVIDER-SECRET"))
    monkeypatch.setattr(worker,"get_provider",lambda:provider)
    asyncio.run(worker.deliver_batch())
    delivery=rows(isolated_db,Delivery)[0]
    assert delivery.state=="pending" and delivery.attempts==1 and "PRIVATE" not in delivery.failure_reason
    with isolated_db() as db:
        db.get(Delivery,delivery.id).next_retry_at=service.now_utc()-timedelta(seconds=1);db.commit()
    provider.error=None
    asyncio.run(worker.deliver_batch())
    delivery=rows(isolated_db,Delivery)[0]
    assert delivery.state=="sent" and delivery.attempts==2
    assert provider.calls[0]==provider.calls[1]
    assert len(rows(isolated_db,Attempt))==2
    emit(isolated_db,notify.owner.id,key="second")
    provider.error=DeliveryError("private message",permanent=True)
    asyncio.run(worker.deliver_batch())
    assert rows(isolated_db,Delivery)[1].state=="failed"


def test_claim_exclusion_recovery_and_age(notify,isolated_db,monkeypatch):
    emit(isolated_db,notify.owner.id)
    first=worker.claim_one()
    assert isinstance(first,dict) and worker.claim_one() is None
    with isolated_db() as db:
        row=db.get(Delivery,first["id"]);row.claimed_until=service.now_utc()-timedelta(seconds=1);db.commit()
    second=worker.claim_one()
    assert second["claim"] != first["claim"] and second["idempotency_key"]==first["idempotency_key"]
    worker.finish(first,provider_id="stale-worker")
    assert rows(isolated_db,Delivery)[0].state=="claimed"
    worker.finish(second,provider_id="accepted")
    assert rows(isolated_db,Delivery)[0].state=="sent"
    assert rows(isolated_db,Attempt)[0].state=="abandoned"
    emit(isolated_db,notify.owner.id,key="old")
    with isolated_db() as db:
        row=db.scalars(select(Delivery).order_by(Delivery.id.desc())).first();row.created_at=service.now_utc()-timedelta(hours=24);db.commit()
    assert worker.claim_one()=="processed"
    assert rows(isolated_db,Delivery)[1].state=="skipped"


@pytest.mark.parametrize("setting",["notification_daily_global_limit","notification_daily_user_limit"])
def test_daily_quotas(notify,isolated_db,monkeypatch,setting):
    monkeypatch.setattr(settings,setting,1)
    emit(isolated_db,notify.owner.id,key="one");emit(isolated_db,notify.owner.id,key="two")
    provider=FakeProvider();monkeypatch.setattr(worker,"get_provider",lambda:provider)
    asyncio.run(worker.deliver_batch())
    assert len(provider.calls)==1
    assert [d.state for d in rows(isolated_db,Delivery)]==["sent","pending"]
    assert "quota" in rows(isolated_db,Delivery)[1].failure_reason


def test_preferences_removal_and_unsubscribe(client,notify,isolated_db,monkeypatch):
    emit(isolated_db,notify.owner.id)
    token=service.token_for(notify.recipient,"unsubscribe")
    payload={"recipient_id":notify.recipient.id,"token":token}
    assert client.post("/api/notifications/unsubscribe",json=payload).status_code==200
    assert client.post("/api/notifications/unsubscribe",json=payload).status_code==400
    provider=FakeProvider();monkeypatch.setattr(worker,"get_provider",lambda:provider)
    asyncio.run(worker.deliver_batch())
    assert not provider.calls and rows(isolated_db,Delivery)[0].state=="skipped"


def test_public_demo_no_queue_no_delivery_and_no_mutations(client,notify,isolated_db,monkeypatch):
    emit(isolated_db,notify.owner.id)
    monkeypatch.setattr(settings,"public_demo",True)
    from app.seed_demo import seed_demo
    with isolated_db() as db: demo=seed_demo(db)
    for method,path,payload in [
        ("put","preferences",{"enabled":True}), ("post","recipients",{"email":"evil@example.com"}),
        ("delete",f"recipients/{notify.recipient.id}",None), ("post",f"recipients/{notify.recipient.id}/verify",None),
        ("post","verify",{"recipient_id":notify.recipient.id,"token":"a"*64}),
        ("post","test",None),("post","disable",None),
        ("post","unsubscribe",{"recipient_id":notify.recipient.id,"token":"a"*64})]:
        assert client.request(method,f"/api/notifications/{path}",json=payload,headers=auth(demo)).status_code==403
    assert client.get("/api/notifications/preferences",headers=auth(demo)).json()["public_demo"]
    assert emit(isolated_db,demo.id,key="synthetic") is None
    asyncio.run(worker.deliver_batch())
    assert rows(isolated_db,Delivery)[0].attempts==0
    monkeypatch.setattr(settings,"public_demo",False)
    with isolated_db() as db:
        db.add(Preference(owner_id=demo.id,enabled=True,event_types=json.dumps(sorted(service.EVENT_TYPES))))
        db.commit()
    assert emit(isolated_db,demo.id,key="synthetic-after-toggle") is None


def test_disabled_and_invalid_config(client,notify,isolated_db,monkeypatch):
    monkeypatch.setattr(settings,"email_notifications_enabled",False)
    assert emit(isolated_db,notify.owner.id) is None
    assert client.post("/api/notifications/test",headers=auth(notify.owner)).status_code==503
    asyncio.run(worker.deliver_batch())
    cfg=Settings(_env_file=None,email_notifications_enabled=False,resend_api_key="",email_from_address="")
    assert cfg.email_configuration_error
    monkeypatch.setattr(settings,"email_notifications_enabled",True)
    for key,value in [("resend_api_key",""),("email_from_address","bad\r\nheader"),("notification_dashboard_url","javascript:alert(1)")]:
        with monkeypatch.context() as patch:
            patch.setattr(settings,key,value)
            assert settings.email_configuration_error


def test_provider_timeout_max_retries(notify,isolated_db,monkeypatch):
    monkeypatch.setattr(settings,"notification_max_retries",0)
    emit(isolated_db,notify.owner.id)
    provider=FakeProvider(TimeoutError("PRIVATE"));monkeypatch.setattr(worker,"get_provider",lambda:provider)
    asyncio.run(worker.deliver_batch())
    assert rows(isolated_db,Delivery)[0].state=="failed"
    assert "PRIVATE" not in rows(isolated_db,Delivery)[0].failure_reason


def test_templates_escaped_and_no_credentials(notify,isolated_db):
    with isolated_db() as db:
        service.create_event(db,notify.owner.id,"service_down","escape","service:1",
            service_name='<script>bad</script> token=SECRET',incident_ref="123",status="down")
        db.commit()
    event=rows(isolated_db,Event)[0]
    content=render_email(event,notify.recipient)
    assert '<script>' not in content["html"] and '&lt;script&gt;' in content["html"]
    assert "SECRET" not in content["html"]+content["text"]
    for kind in service.EVENT_TYPES|{"verification","test"}:
        event.event_type=kind
        assert render_email(event,notify.recipient)["text"]


@pytest.mark.parametrize("status,permanent",[(400,True),(401,True),(429,False),(503,False)])
def test_resend_adapter_errors(notify,monkeypatch,status,permanent):
    real_client=httpx.AsyncClient
    def handler(request):
        assert request.url=="https://api.resend.com/emails"
        assert request.headers["idempotency-key"]=="stable-key"
        return httpx.Response(status,json={"message":"API_KEY_PRIVATE"},headers={"Retry-After":"120"})
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kwargs:real_client(transport=httpx.MockTransport(handler),**kwargs))
    with pytest.raises(DeliveryError) as error:
        asyncio.run(ResendProvider().send(sender=settings.email_from_address,reply_to="",recipient="alerts@example.com",content={"subject":"Fixed","text":"Fixed","html":"<p>Fixed</p>"},idempotency_key="stable-key"))
    assert error.value.permanent==permanent and "PRIVATE" not in str(error.value)




def test_outbox_failure_does_not_rollback_incident(notify,isolated_db,monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    with isolated_db() as db:
        incident=Incident(project_id=notify.project.id,service_id=notify.service.id,title="Keep incident")
        db.add(incident);db.flush()
        original_add=db.add
        def fail_outbox(row,*args,**kwargs):
            if isinstance(row,Event): raise SQLAlchemyError("secret outbox exception")
            return original_add(row,*args,**kwargs)
        monkeypatch.setattr(db,"add",fail_outbox)
        assert service.create_event(db,notify.owner.id,"incident_created","failure","incident:1") is None
        db.commit()
    assert len(rows(isolated_db,Incident))==1 and not rows(isolated_db,Event)


def test_verification_throttle_and_superseded_delivery(client,notify,isolated_db,monkeypatch):
    with isolated_db() as db:
        recipient=db.get(Recipient,notify.recipient.id);recipient.verified_at=None;db.commit()
    path=f"/api/notifications/recipients/{notify.recipient.id}/verify"
    assert client.post(path,headers=auth(notify.owner)).status_code==200
    assert client.post(path,headers=auth(notify.owner)).status_code==429
    with isolated_db() as db:
        recipient=db.get(Recipient,notify.recipient.id);recipient.last_verification_at=service.now_utc()-timedelta(minutes=2);db.commit()
    assert client.post(path,headers=auth(notify.owner)).status_code==200
    provider=FakeProvider();monkeypatch.setattr(worker,"get_provider",lambda:provider)
    asyncio.run(worker.deliver_batch())
    assert [d.state for d in rows(isolated_db,Delivery)]==["skipped","sent"]
    assert len(provider.calls)==1
    with isolated_db() as db:
        for _ in range(2):
            recipient=db.get(Recipient,notify.recipient.id);recipient.last_verification_at=service.now_utc()-timedelta(minutes=2);db.commit()
            response=client.post(path,headers=auth(notify.owner))
    assert response.status_code==429


def test_disabled_preference_skips_pending_and_cooldown_expires(client,notify,isolated_db,monkeypatch):
    with isolated_db() as db:
        pref=db.get(Preference,notify.owner.id);pref.cooldown_minutes=30;db.commit()
    emit(isolated_db,notify.owner.id,key="first")
    with isolated_db() as db:
        event=db.scalar(select(Event));event.created_at=service.now_utc()-timedelta(minutes=31);db.commit()
    emit(isolated_db,notify.owner.id,key="second")
    assert len(rows(isolated_db,Event))==2
    assert client.post("/api/notifications/disable",headers=auth(notify.owner)).status_code==200
    provider=FakeProvider();monkeypatch.setattr(worker,"get_provider",lambda:provider)
    asyncio.run(worker.deliver_batch())
    assert not provider.calls and all(d.state=="skipped" for d in rows(isolated_db,Delivery))


def test_concurrent_sqlite_claims_use_one_delivery(notify,monkeypatch,tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.database import Base
    from app.models import User
    engine=create_engine(f"sqlite:///{(tmp_path/'claims.db').as_posix()}",connect_args={"check_same_thread":False})
    Base.metadata.create_all(engine)
    factory=sessionmaker(bind=engine,expire_on_commit=False)
    with factory() as db:
        user=User(email="concurrent@example.com",full_name="Concurrent",password_hash="unused");db.add(user);db.flush()
        db.add(Preference(owner_id=user.id,enabled=True,event_types=json.dumps(sorted(service.EVENT_TYPES)),cooldown_minutes=0))
        db.add(Recipient(owner_id=user.id,email="alerts@example.com",verified_at=service.now_utc(),unsubscribe_generation=secrets.token_hex(16)))
        db.commit();owner_id=user.id
    emit(factory,owner_id)
    monkeypatch.setattr(worker,"SessionLocal",factory)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results=list(executor.map(lambda _:worker.claim_one(),range(2)))
    assert sum(isinstance(r,dict) for r in results)==1
    assert rows(factory,Delivery)[0].attempts==1
    engine.dispose()


def test_provider_adapter_timeout(notify,monkeypatch):
    real_client=httpx.AsyncClient
    def timeout(request): raise httpx.ReadTimeout("API_KEY_PRIVATE",request=request)
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kwargs:real_client(transport=httpx.MockTransport(timeout),**kwargs))
    with pytest.raises(DeliveryError) as error:
        asyncio.run(ResendProvider().send(sender=settings.email_from_address,reply_to="",recipient="alerts@example.com",content={"subject":"Fixed","text":"Fixed","html":"Fixed"},idempotency_key="stable-key"))
    assert not error.value.permanent and "PRIVATE" not in str(error.value)


def test_worker_cancellation_recovers_lease(notify,isolated_db,monkeypatch):
    emit(isolated_db,notify.owner.id)
    async def run():
        started=asyncio.Event()
        class Waiting:
            async def send(self,**packet):
                started.set()
                await asyncio.Event().wait()
        monkeypatch.setattr(worker,"get_provider",lambda:Waiting())
        task=asyncio.create_task(worker.deliver_batch())
        await started.wait();task.cancel()
        with pytest.raises(asyncio.CancelledError): await task
    asyncio.run(run())
    assert rows(isolated_db,Delivery)[0].state=="claimed"
    with isolated_db() as db:
        row=db.scalar(select(Delivery));row.claimed_until=service.now_utc()-timedelta(seconds=1);db.commit()
    assert isinstance(worker.claim_one(),dict)


def test_security_key_rotation_skips_old_payload(notify,isolated_db,monkeypatch):
    emit(isolated_db,notify.owner.id)
    monkeypatch.setattr(settings,"secret_key","new-test-only-signing-key-which-invalidates-old-links")
    provider=FakeProvider();monkeypatch.setattr(worker,"get_provider",lambda:provider)
    asyncio.run(worker.deliver_batch())
    assert not provider.calls and rows(isolated_db,Delivery)[0].state=="skipped"


def test_event_switches_unverified_and_schema_restrictions(client,notify,isolated_db):
    response=client.put("/api/notifications/preferences",json={"enabled":True,"event_types":["arbitrary_html"],"sender":"evil@example.com"},headers=auth(notify.owner))
    assert response.status_code==422
    with isolated_db() as db:
        recipient=db.get(Recipient,notify.recipient.id);recipient.verified_at=None
        pref=db.get(Preference,notify.owner.id);pref.event_types=json.dumps(["service_recovered"]);db.commit()
    assert emit(isolated_db,notify.owner.id) is None
    assert emit(isolated_db,notify.owner.id,kind="service_recovered",key="recover") is not None
    assert rows(isolated_db,Delivery)==[]


def test_disable_also_cancels_pending_verification(client,notify,isolated_db,monkeypatch):
    with isolated_db() as db:
        row=db.get(Recipient,notify.recipient.id);row.verified_at=None;db.commit()
    assert client.post(f"/api/notifications/recipients/{notify.recipient.id}/verify",headers=auth(notify.owner)).status_code==200
    assert client.post("/api/notifications/disable",headers=auth(notify.owner)).status_code==200
    provider=FakeProvider();monkeypatch.setattr(worker,"get_provider",lambda:provider)
    asyncio.run(worker.deliver_batch())
    assert not provider.calls and rows(isolated_db,Delivery)[0].state=="skipped"


def test_stale_worker_does_not_send_or_clobber_new_claim(notify,isolated_db,monkeypatch):
    emit(isolated_db,notify.owner.id)
    old=worker.claim_one()
    with isolated_db() as db:
        db.get(Delivery,old["id"]).claimed_until=service.now_utc()-timedelta(seconds=1);db.commit()
    current=worker.claim_one()
    packets=iter([old,None])
    monkeypatch.setattr(worker,"claim_one",lambda:next(packets))
    provider=FakeProvider();monkeypatch.setattr(worker,"get_provider",lambda:provider)
    asyncio.run(worker.deliver_batch())
    assert not provider.calls
    assert rows(isolated_db,Delivery)[0].claim_token==current["claim"]
