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

@router.post("/api/auth/register", response_model=TokenOut)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    if settings.public_demo:
        raise HTTPException(403, "Registration is disabled in public demo mode")
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(email=email, full_name=payload.full_name.strip(), password_hash=hash_password(payload.password))
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token": create_token(user.id), "user": user}

@router.post("/api/auth/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    if settings.public_demo:
        raise HTTPException(403, "Use the restricted demo session")
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    return {"access_token": create_token(user.id), "user": user}

@router.get("/api/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user

@router.get("/api/config")
def public_config():
    return {"public_demo": settings.public_demo, "monitor_interval_seconds": settings.monitor_interval_seconds}

@router.post("/api/auth/demo", response_model=TokenOut)
def demo_session(db: Session = Depends(get_db)):
    if not settings.public_demo:
        raise HTTPException(404, "Demo mode is disabled")
    user = db.scalar(select(User).where(User.email == settings.demo_email))
    if not user or user.full_name != "DevPilot Fictional Demo":
        raise HTTPException(503, "Demo data has not been seeded")
    return {"access_token": create_token(user.id), "user": user}

