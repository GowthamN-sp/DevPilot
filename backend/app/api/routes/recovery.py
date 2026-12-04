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

@router.post("/api/recovery/demo/restart")
def restart_demo(db: Session = Depends(get_db), user: User = Depends(current_user)):
    if settings.environment != "development" or settings.public_demo:
        raise HTTPException(403, "Docker recovery is available only in local development")
    compose=Path(settings.demo_compose_file).resolve()
    try:
        result=subprocess.run(["docker","compose","-f",str(compose),"restart","demo-app"],
                              capture_output=True,text=True,timeout=30,check=False)
        if result.returncode != 0: raise RuntimeError(result.stderr[-1000:])
        audit(db,user.id,"recovery.demo.restart","devpilot-demo","User-approved local demo restart")
        return {"ok":True,"message":"Demo service restart requested"}
    except Exception as exc:
        raise HTTPException(503,"Demo restart failed; check the local Docker service") from None

