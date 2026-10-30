import asyncio
import subprocess
from pathlib import Path
from datetime import datetime, timezone
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.core.config import settings
from app.database import Base, engine, get_db, SessionLocal
from app.models import User, Project, Service, Incident, AuditLog, HealthResult, Integration
from app.api.integrations import router as integrations_router
from app.schemas import RegisterIn, LoginIn, TokenOut, UserOut, ProjectIn, ProjectOut, ServiceIn, ServiceOut
from app.security import hash_password, verify_password, create_token, current_user
from app.monitor import monitor_loop, check_service
from app.url_safety import validate_monitor_url

app = FastAPI(title="DevPilot API", version="1.0.0")
app.include_router(integrations_router)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
stop_event = asyncio.Event()
monitor_task = None

@app.on_event("startup")
async def startup():
    global monitor_task
    Base.metadata.create_all(bind=engine)
    stop_event.clear()
    monitor_task = asyncio.create_task(monitor_loop(stop_event, settings.monitor_interval_seconds))

@app.on_event("shutdown")
async def shutdown():
    stop_event.set()
    if monitor_task:
        await monitor_task

def audit(db, user_id, action, target="", details=""):
    db.add(AuditLog(user_id=user_id, action=action, target=target, details=details))
    db.commit()

@app.get("/health")
def health():
    return {"status": "ok", "service": "devpilot-api"}

@app.post("/api/auth/register", response_model=TokenOut)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(email=email, full_name=payload.full_name.strip(), password_hash=hash_password(payload.password))
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token": create_token(user.id), "user": user}

@app.post("/api/auth/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    return {"access_token": create_token(user.id), "user": user}

@app.get("/api/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user

@app.get("/api/projects", response_model=list[ProjectOut])
def projects(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return list(db.scalars(select(Project).where(Project.owner_id == user.id).order_by(Project.id.desc())).all())

@app.post("/api/projects", response_model=ProjectOut)
def create_project(payload: ProjectIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = Project(owner_id=user.id, name=payload.name.strip(), description=payload.description)
    db.add(project); db.commit(); db.refresh(project)
    audit(db, user.id, "project.created", project.name)
    return project

@app.delete("/api/projects/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = db.scalar(select(Project).where(Project.id == project_id, Project.owner_id == user.id))
    if not project: raise HTTPException(404, "Project not found")
    db.delete(project); db.commit()
    audit(db, user.id, "project.deleted", str(project_id))
    return {"ok": True}

def owned_project(db, project_id, user_id):
    project = db.scalar(select(Project).where(Project.id == project_id, Project.owner_id == user_id))
    if not project: raise HTTPException(404, "Project not found")
    return project

@app.get("/api/projects/{project_id}/services", response_model=list[ServiceOut])
def services(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    owned_project(db, project_id, user.id)
    rows = db.scalars(select(Service).where(Service.project_id == project_id).order_by(Service.id.desc())).all()
    return [service_dict(s) for s in rows]

def service_dict(s):
    return {"id":s.id, "project_id":s.project_id, "name":s.name, "service_type":s.service_type,
            "url":s.url, "dependency":s.dependency, "enabled":s.enabled, "status":s.status,
            "response_ms":s.response_ms, "last_checked_at":s.last_checked_at.isoformat() if s.last_checked_at else None}

@app.post("/api/projects/{project_id}/services", response_model=ServiceOut)
def create_service(project_id: int, payload: ServiceIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    owned_project(db, project_id, user.id)
    try:
        validate_monitor_url(payload.url)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    service = Service(project_id=project_id, **payload.model_dump())
    db.add(service); db.commit(); db.refresh(service)
    audit(db, user.id, "service.created", service.name)
    return service_dict(service)

@app.delete("/api/services/{service_id}")
def delete_service(service_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    service = db.get(Service, service_id)
    if not service: raise HTTPException(404, "Service not found")
    owned_project(db, service.project_id, user.id)
    db.delete(service); db.commit()
    audit(db, user.id, "service.deleted", str(service_id))
    return {"ok": True}

@app.post("/api/services/{service_id}/check")
async def run_check(service_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    service = db.get(Service, service_id)
    if not service: raise HTTPException(404, "Service not found")
    owned_project(db, service.project_id, user.id)
    await check_service(service_id)
    db.refresh(service)
    return service_dict(service)

@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_ids = list(db.scalars(select(Project.id).where(Project.owner_id == user.id)).all())
    if not project_ids:
        return {"projects":0,"services":0,"up":0,"degraded":0,"down":0,"open_incidents":0,"avg_response_ms":0,"recent_incidents":[]}
    service_rows = db.scalars(select(Service).where(Service.project_id.in_(project_ids))).all()
    incidents = db.scalars(select(Incident).where(Incident.project_id.in_(project_ids), Incident.status=="open").order_by(Incident.created_at.desc()).limit(8)).all()
    latencies = [s.response_ms for s in service_rows if s.response_ms is not None]
    return {"projects":len(project_ids),"services":len(service_rows),
            "up":sum(s.status=="up" for s in service_rows),
            "degraded":sum(s.status=="degraded" for s in service_rows),
            "down":sum(s.status=="down" for s in service_rows),
            "open_incidents":len(incidents),
            "avg_response_ms":round(sum(latencies)/len(latencies),1) if latencies else 0,
            "recent_incidents":[{"id":i.id,"title":i.title,"severity":i.severity,"status":i.status,"created_at":i.created_at.isoformat()} for i in incidents]}

@app.get("/api/incidents")
def incidents(db: Session = Depends(get_db), user: User = Depends(current_user)):
    pids = select(Project.id).where(Project.owner_id == user.id)
    rows = db.scalars(select(Incident).where(Incident.project_id.in_(pids)).order_by(Incident.created_at.desc()).limit(100)).all()
    return [{"id":i.id,"project_id":i.project_id,"service_id":i.service_id,"title":i.title,"severity":i.severity,
             "status":i.status,"details":i.details,"created_at":i.created_at.isoformat(),
             "resolved_at":i.resolved_at.isoformat() if i.resolved_at else None} for i in rows]

@app.post("/api/incidents/{incident_id}/resolve")
def resolve_incident(incident_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    incident = db.get(Incident, incident_id)
    if not incident: raise HTTPException(404, "Incident not found")
    owned_project(db, incident.project_id, user.id)
    incident.status="resolved"; incident.resolved_at=datetime.now(timezone.utc)
    db.commit(); audit(db,user.id,"incident.resolved",str(incident_id))
    return {"ok":True}

@app.get("/api/services/{service_id}/history")
def service_history(service_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    service=db.get(Service,service_id)
    if not service: raise HTTPException(404,"Service not found")
    owned_project(db,service.project_id,user.id)
    rows=db.scalars(select(HealthResult).where(HealthResult.service_id==service_id).order_by(HealthResult.checked_at.desc()).limit(50)).all()
    return [{"status":r.status,"response_ms":r.response_ms,"http_status":r.http_status,"error":r.error,"checked_at":r.checked_at.isoformat()} for r in reversed(rows)]

@app.get("/api/services/{service_id}/logs")
def service_logs(service_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    service=db.get(Service,service_id)
    if not service: raise HTTPException(404,"Service not found")
    owned_project(db,service.project_id,user.id)
    if service.url not in ("http://127.0.0.1:8001","http://localhost:8001","http://127.0.0.1:8001/health","http://localhost:8001/health"):
        raise HTTPException(400,"Logs are available only for the bundled local demo service")
    compose = Path(settings.demo_compose_file).resolve()
    try:
        result=subprocess.run(["docker","compose","-f",str(compose),"logs","--tail=100","demo-app"],
                              capture_output=True,text=True,timeout=10,check=False)
        output=(result.stdout + result.stderr)[-12000:]
        if result.returncode != 0: raise RuntimeError(output or "Docker logs unavailable")
        return {"logs":output}
    except Exception as exc:
        raise HTTPException(503,f"Could not read demo logs: {exc}")

@app.post("/api/recovery/demo/restart")
def restart_demo(db: Session = Depends(get_db), user: User = Depends(current_user)):
    compose=Path(settings.demo_compose_file).resolve()
    try:
        result=subprocess.run(["docker","compose","-f",str(compose),"restart","demo-app"],
                              capture_output=True,text=True,timeout=30,check=False)
        if result.returncode != 0: raise RuntimeError(result.stderr[-1000:])
        audit(db,user.id,"recovery.demo.restart","devpilot-demo","User-approved local demo restart")
        return {"ok":True,"message":"Demo service restart requested"}
    except Exception as exc:
        raise HTTPException(503,f"Demo restart failed: {exc}")



@app.patch("/api/services/{service_id}/enabled")
def set_service_enabled(service_id: int, enabled: bool, db: Session = Depends(get_db), user: User = Depends(current_user)):
    service = db.get(Service, service_id)
    if not service:
        raise HTTPException(404, "Service not found")
    owned_project(db, service.project_id, user.id)
    service.enabled = enabled
    db.commit()
    audit(db, user.id, "service.enabled" if enabled else "service.disabled", service.name)
    return {"ok": True, "enabled": enabled}

@app.get("/api/services/{service_id}/summary")
def service_summary(service_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    service = db.get(Service, service_id)
    if not service:
        raise HTTPException(404, "Service not found")
    owned_project(db, service.project_id, user.id)
    total = db.scalar(select(func.count(HealthResult.id)).where(HealthResult.service_id == service_id)) or 0
    up = db.scalar(select(func.count(HealthResult.id)).where(
        HealthResult.service_id == service_id, HealthResult.status == "up"
    )) or 0
    history = db.scalars(select(HealthResult).where(
        HealthResult.service_id == service_id
    ).order_by(HealthResult.checked_at.desc()).limit(100)).all()
    return {
        "service": service_dict(service),
        "checks": total,
        "uptime_percent": round((up / total) * 100, 2) if total else None,
        "history": [{
            "status": h.status, "response_ms": h.response_ms,
            "http_status": h.http_status, "error": h.error,
            "checked_at": h.checked_at.isoformat()
        } for h in reversed(history)]
    }

@app.get("/api/projects/{project_id}/map")
def project_map(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    owned_project(db, project_id, user.id)
    rows = db.scalars(select(Service).where(Service.project_id == project_id)).all()
    nodes = [{"id": s.id, "name": s.name, "type": s.service_type, "status": s.status,
              "url": s.url, "dependency": s.dependency} for s in rows]
    by_name = {s.name.lower(): s.id for s in rows}
    edges = [{"from": by_name[s.dependency.lower()], "to": s.id}
             for s in rows if s.dependency and s.dependency.lower() in by_name]
    return {"nodes": nodes, "edges": edges}

@app.get("/api/projects/{project_id}/health-summary")
def project_health_summary(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    owned_project(db, project_id, user.id)
    services = db.scalars(select(Service).where(Service.project_id == project_id)).all()
    return {"total": len(services), "up": sum(s.status == "up" for s in services),
            "degraded": sum(s.status == "degraded" for s in services),
            "down": sum(s.status == "down" for s in services),
            "unknown": sum(s.status == "unknown" for s in services)}

@app.get("/api/audit")
def audit_events(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows=db.scalars(select(AuditLog).where(AuditLog.user_id==user.id).order_by(AuditLog.created_at.desc()).limit(50)).all()
    return [{"id":r.id,"action":r.action,"target":r.target,"details":r.details,"created_at":r.created_at.isoformat()} for r in rows]
