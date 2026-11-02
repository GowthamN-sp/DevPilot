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

def audit(db, user_id, action, target="", details=""):
    db.add(AuditLog(user_id=user_id, action=action, target=target, details=details))
    db.commit()

def owned_project(db, project_id, user_id):
    project = db.scalar(select(Project).where(Project.id == project_id, Project.owner_id == user_id))
    if not project: raise HTTPException(404, "Project not found")
    return project

def service_dict(s):
    return {"id":s.id, "project_id":s.project_id, "name":s.name, "service_type":s.service_type,
            "url":s.url, "dependency":s.dependency, "enabled":s.enabled, "status":s.status,
            "response_ms":s.response_ms, "last_checked_at":s.last_checked_at.isoformat() if s.last_checked_at else None}

