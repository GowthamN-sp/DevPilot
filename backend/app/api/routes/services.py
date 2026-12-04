from pathlib import Path
import subprocess
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.core.config import settings
from app.database import get_db
from app.models import User, Project, Service, Incident, AuditLog, HealthResult
from app.schemas import RegisterIn, LoginIn, TokenOut, UserOut, ProjectIn, ProjectOut, ServiceIn, ServiceOut
from app.security import hash_password, verify_password, create_token, current_user
from app.monitor import check_service
from app.url_safety import validate_monitor_url
from app.redaction import redact_text
from app.api.routes.common import audit, owned_project, service_dict

router = APIRouter()

@router.get("/api/projects/{project_id}/services", response_model=list[ServiceOut])
def services(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    owned_project(db, project_id, user.id)
    rows = db.scalars(select(Service).where(Service.project_id == project_id).order_by(Service.id.desc())).all()
    return [service_dict(s) for s in rows]

@router.post("/api/projects/{project_id}/services", response_model=ServiceOut)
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

@router.delete("/api/services/{service_id}")
def delete_service(service_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    service = db.get(Service, service_id)
    if not service: raise HTTPException(404, "Service not found")
    owned_project(db, service.project_id, user.id)
    db.delete(service); db.commit()
    audit(db, user.id, "service.deleted", str(service_id))
    return {"ok": True}

@router.post("/api/services/{service_id}/check")
async def run_check(service_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    service = db.get(Service, service_id)
    if not service: raise HTTPException(404, "Service not found")
    owned_project(db, service.project_id, user.id)
    await check_service(service_id)
    db.refresh(service)
    return service_dict(service)

@router.get("/api/services/{service_id}/history")
def service_history(service_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    service=db.get(Service,service_id)
    if not service: raise HTTPException(404,"Service not found")
    owned_project(db,service.project_id,user.id)
    rows=db.scalars(select(HealthResult).where(HealthResult.service_id==service_id).order_by(HealthResult.checked_at.desc()).limit(50)).all()
    return [{"status":r.status,"response_ms":r.response_ms,"http_status":r.http_status,"error":redact_text(r.error),"checked_at":r.checked_at.isoformat()} for r in reversed(rows)]

@router.get("/api/services/{service_id}/logs")
def service_logs(service_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if settings.environment != "development" or settings.public_demo:
        raise HTTPException(403, "Docker logs are available only in local development")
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
        return {"logs":redact_text(output)}
    except Exception as exc:
        raise HTTPException(503,"Could not read local demo logs") from None

@router.patch("/api/services/{service_id}/enabled")
def set_service_enabled(service_id: int, enabled: bool, db: Session = Depends(get_db), user: User = Depends(current_user)):
    service = db.get(Service, service_id)
    if not service:
        raise HTTPException(404, "Service not found")
    owned_project(db, service.project_id, user.id)
    service.enabled = enabled
    db.commit()
    audit(db, user.id, "service.enabled" if enabled else "service.disabled", service.name)
    return {"ok": True, "enabled": enabled}

@router.get("/api/services/{service_id}/summary")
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
            "http_status": h.http_status, "error": redact_text(h.error),
            "checked_at": h.checked_at.isoformat()
        } for h in reversed(history)]
    }

@router.get("/api/projects/{project_id}/map")
def project_map(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    owned_project(db, project_id, user.id)
    rows = db.scalars(select(Service).where(Service.project_id == project_id)).all()
    nodes = [{"id": s.id, "name": s.name, "type": s.service_type, "status": s.status,
              "url": s.url, "dependency": s.dependency} for s in rows]
    by_name = {s.name.lower(): s.id for s in rows}
    edges = [{"from": by_name[s.dependency.lower()], "to": s.id}
             for s in rows if s.dependency and s.dependency.lower() in by_name]
    return {"nodes": nodes, "edges": edges}

@router.get("/api/projects/{project_id}/health-summary")
def project_health_summary(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    owned_project(db, project_id, user.id)
    services = db.scalars(select(Service).where(Service.project_id == project_id)).all()
    return {"total": len(services), "up": sum(s.status == "up" for s in services),
            "degraded": sum(s.status == "degraded" for s in services),
            "down": sum(s.status == "down" for s in services),
            "unknown": sum(s.status == "unknown" for s in services)}

