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

router = APIRouter()

@router.get("/api/dashboard")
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

