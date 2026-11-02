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

@router.get("/api/projects", response_model=list[ProjectOut])
def projects(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return list(db.scalars(select(Project).where(Project.owner_id == user.id).order_by(Project.id.desc())).all())

@router.post("/api/projects", response_model=ProjectOut)
def create_project(payload: ProjectIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = Project(owner_id=user.id, name=payload.name.strip(), description=payload.description)
    db.add(project); db.commit(); db.refresh(project)
    audit(db, user.id, "project.created", project.name)
    return project

@router.delete("/api/projects/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = db.scalar(select(Project).where(Project.id == project_id, Project.owner_id == user.id))
    if not project: raise HTTPException(404, "Project not found")
    db.delete(project); db.commit()
    audit(db, user.id, "project.deleted", str(project_id))
    return {"ok": True}

