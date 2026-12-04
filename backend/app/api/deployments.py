from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Deployment, Project
from app.security import current_user
from app.services.deployment_sync import sync_vercel_deployments
from app.monitoring.release_correlator import assess_release
from app.integrations.crypto import CredentialEncryptionError
from app.core.config import settings

router = APIRouter(prefix="/api/deployments", tags=["deployments"])

def deployment_out(row: Deployment):
    return {
        "id": row.id, "provider": row.provider,
        "provider_deployment_id": row.provider_deployment_id,
        "provider_project_id": row.provider_project_id,
        "provider_project_name": row.provider_project_name,
        "project_id": row.project_id, "service_id": row.service_id,
        "deployment_url": row.deployment_url, "target": row.target,
        "state": row.state, "repository": row.repository, "branch": row.branch,
        "commit_sha": row.commit_sha, "commit_message": row.commit_message,
        "commit_author": row.commit_author,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "ready_at": row.ready_at.isoformat() if row.ready_at else None,
        "synced_at": row.synced_at.isoformat() if row.synced_at else None,
        "release_assessment": row.release_assessment,
        "release_summary": row.release_summary,
    }

@router.post("/sync")
async def sync_deployments(db: Session = Depends(get_db), user: User = Depends(current_user)):
    try:
        result = await sync_vercel_deployments(db, user)
    except CredentialEncryptionError as exc:
        raise HTTPException(503, str(exc))
    except ValueError as exc:
        raise HTTPException(502, str(exc))
    rows = db.scalars(select(Deployment).where(
        Deployment.owner_id == user.id, Deployment.provider == "vercel"
    )).all()
    for row in rows:
        assess_release(db, row)
    db.commit()
    return {"ok": True, **result}

@router.get("")
def list_deployments(
    project_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    statement = select(Deployment).where(Deployment.owner_id == user.id)
    if project_id is not None:
        owned = db.scalar(select(Project.id).where(
            Project.id == project_id, Project.owner_id == user.id
        ))
        if not owned:
            raise HTTPException(404, "Project not found")
        statement = statement.where(Deployment.project_id == project_id)
    rows = db.scalars(statement.order_by(Deployment.created_at.desc()).limit(limit)).all()
    return [deployment_out(row) for row in rows]

@router.get("/{deployment_id}")
def get_deployment(deployment_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    row = db.scalar(select(Deployment).where(
        Deployment.id == deployment_id, Deployment.owner_id == user.id
    ))
    if not row:
        raise HTTPException(404, "Deployment not found")
    if not settings.public_demo:
        assess_release(db, row)
        db.commit()
    return deployment_out(row)
