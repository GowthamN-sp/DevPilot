from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Project, Service, AuditLog, Integration
from app.security import current_user
from app.integrations.crypto import encrypt_secret, decrypt_secret, CredentialEncryptionError
from app.integrations.providers import verify_and_describe, list_resources
from app.url_safety import validate_monitor_url

router = APIRouter(prefix="/api/integrations", tags=["integrations"])
SUPPORTED = {"github", "vercel", "render"}

class ConnectPayload(BaseModel):
    token: str = Field(min_length=8, max_length=4096)

class ImportPayload(BaseModel):
    project_id: int
    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=8, max_length=2048)
    service_type: str = "external"
    dependency: str = ""

@router.get("")
def get_integrations(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = db.scalars(select(Integration).where(Integration.owner_id == user.id)).all()
    connected = {row.provider: row for row in rows}
    return [{"provider": p, "connected": p in connected,
             "account_label": connected[p].account_label if p in connected else None,
             "connected_at": connected[p].created_at.isoformat() if p in connected else None}
            for p in sorted(SUPPORTED)]

@router.post("/{provider}")
async def connect_provider(provider: str, payload: ConnectPayload, db: Session = Depends(get_db), user: User = Depends(current_user)):
    provider = provider.lower()
    if provider not in SUPPORTED:
        raise HTTPException(404, "Unsupported provider")
    try:
        label = await verify_and_describe(provider, payload.token.strip())
        encrypted = encrypt_secret(payload.token.strip())
    except CredentialEncryptionError as exc:
        raise HTTPException(503, str(exc))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    row = db.scalar(select(Integration).where(Integration.owner_id == user.id, Integration.provider == provider))
    if row:
        row.encrypted_token = encrypted
        row.account_label = label
    else:
        row = Integration(owner_id=user.id, provider=provider, encrypted_token=encrypted, account_label=label)
        db.add(row)
    db.add(AuditLog(user_id=user.id, action="integration.connected", target=provider, details=f"Connected {label}"))
    db.commit()
    return {"ok": True, "provider": provider, "account_label": label}

@router.delete("/{provider}")
def disconnect_provider(provider: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    row = db.scalar(select(Integration).where(Integration.owner_id == user.id, Integration.provider == provider.lower()))
    if not row:
        raise HTTPException(404, "Integration not found")
    db.delete(row)
    db.add(AuditLog(user_id=user.id, action="integration.disconnected", target=provider, details="Provider credential removed"))
    db.commit()
    return {"ok": True}

@router.get("/{provider}/resources")
async def provider_resources(provider: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    provider = provider.lower()
    row = db.scalar(select(Integration).where(Integration.owner_id == user.id, Integration.provider == provider))
    if not row:
        raise HTTPException(404, "Connect this provider first")
    try:
        token = decrypt_secret(row.encrypted_token)
        resources = await list_resources(provider, token)
    except CredentialEncryptionError as exc:
        raise HTTPException(503, str(exc))
    except ValueError as exc:
        raise HTTPException(502, str(exc))
    return {"provider": provider, "resources": resources}

@router.post("/{provider}/import")
def import_resource(provider: str, payload: ImportPayload, db: Session = Depends(get_db), user: User = Depends(current_user)):
    provider = provider.lower()
    if provider not in SUPPORTED:
        raise HTTPException(404, "Unsupported provider")
    integration = db.scalar(
        select(Integration).where(
            Integration.owner_id == user.id,
            Integration.provider == provider,
        )
    )
    if not integration:
        raise HTTPException(400, "Connect this provider before importing a resource")
    project = db.scalar(select(Project).where(Project.id == payload.project_id, Project.owner_id == user.id))
    if not project:
        raise HTTPException(404, "Project not found")
    try:
        validate_monitor_url(payload.url)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    service = Service(project_id=project.id, name=payload.name.strip(), service_type=payload.service_type,
                      url=payload.url.strip(), dependency=payload.dependency.strip())
    db.add(service)
    db.add(AuditLog(user_id=user.id, action="application.imported", target=provider,
                    details=f"Imported {payload.name} into {project.name}"))
    db.commit()
    db.refresh(service)
    return {"id": service.id, "project_id": service.project_id, "name": service.name,
            "service_type": service.service_type, "url": service.url, "status": service.status,
            "enabled": service.enabled}
