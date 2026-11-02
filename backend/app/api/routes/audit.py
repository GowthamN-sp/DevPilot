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

@router.get("/api/audit")
def audit_events(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows=db.scalars(select(AuditLog).where(AuditLog.user_id==user.id).order_by(AuditLog.created_at.desc()).limit(50)).all()
    return [{"id":r.id,"action":r.action,"target":r.target,"details":r.details,"created_at":r.created_at.isoformat()} for r in rows]

