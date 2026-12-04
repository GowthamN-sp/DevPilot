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
from app.api.routes.common import audit, owned_project, service_dict
from app.notifications.service import service_event

router = APIRouter()

@router.get("/api/incidents")
def incidents(db: Session = Depends(get_db), user: User = Depends(current_user)):
    pids = select(Project.id).where(Project.owner_id == user.id)
    rows = db.scalars(select(Incident).where(Incident.project_id.in_(pids)).order_by(Incident.created_at.desc()).limit(100)).all()
    return [{"id":i.id,"project_id":i.project_id,"service_id":i.service_id,"title":i.title,"severity":i.severity,
             "status":i.status,"details":i.details,"created_at":i.created_at.isoformat(),
             "resolved_at":i.resolved_at.isoformat() if i.resolved_at else None} for i in rows]

@router.post("/api/incidents/{incident_id}/resolve")
def resolve_incident(incident_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    incident = db.get(Incident, incident_id)
    if not incident: raise HTTPException(404, "Incident not found")
    owned_project(db, incident.project_id, user.id)
    if incident.status == "resolved":
        return {"ok":True}
    incident.status="resolved"; incident.resolved_at=datetime.now(timezone.utc)
    service = db.get(Service, incident.service_id)
    if service:
        service_event(db, service, "incident_resolved", f"incident:{incident.id}:resolved", incident.id)
    db.commit(); audit(db,user.id,"incident.resolved",str(incident_id))
    return {"ok":True}

