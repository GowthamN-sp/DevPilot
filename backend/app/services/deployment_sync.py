"""Synchronize Vercel deployment records and enrich commits from GitHub."""
from datetime import datetime, timezone
from urllib.parse import urlparse
from sqlalchemy import select
from app.models import Integration, Deployment, Service
from app.integrations.crypto import decrypt_secret
from app.integrations.vercel.client import list_projects, list_project_deployments, parse_timestamp
from app.integrations.github.commit_client import get_commit

def _repository(meta: dict, project: dict) -> str:
    repo = meta.get("githubCommitRepo") or meta.get("githubRepo") or ""
    owner = meta.get("githubCommitOrg") or meta.get("githubOrg") or ""
    if repo and "github.com/" in repo:
        path = urlparse(repo if "://" in repo else "https://" + repo).path.strip("/")
        return path[:-4] if path.endswith(".git") else path
    if repo and "/" in repo:
        return repo.strip("/")
    if owner and repo:
        return f"{owner}/{repo}"
    git = project.get("link") or project.get("gitRepository") or {}
    if isinstance(git, dict):
        org = git.get("org") or git.get("owner") or ""
        name = git.get("repo") or git.get("name") or ""
        if org and name:
            return f"{org}/{name}"
    return ""

def _match_service(db, owner_id: int, url: str):
    if not url:
        return None
    host = urlparse(url if "://" in url else "https://" + url).hostname
    if not host:
        return None
    services = db.scalars(
        select(Service).join(Service.project).where(
            Service.project.has(owner_id=owner_id)
        )
    ).all()
    for service in services:
        service_host = urlparse(service.url).hostname
        if service_host and (host == service_host or host.endswith("." + service_host)):
            return service
    return None

async def sync_vercel_deployments(db, user):
    vercel = db.scalar(select(Integration).where(
        Integration.owner_id == user.id, Integration.provider == "vercel"
    ))
    if not vercel:
        raise ValueError("Connect Vercel before syncing deployment history.")
    vercel_token = decrypt_secret(vercel.encrypted_token)
    github = db.scalar(select(Integration).where(
        Integration.owner_id == user.id, Integration.provider == "github"
    ))
    github_token = decrypt_secret(github.encrypted_token) if github else None

    projects = await list_projects(vercel_token)
    created = updated = 0
    for project in projects:
        project_id = str(project.get("id") or "")
        project_name = project.get("name") or "Vercel project"
        if not project_id:
            continue
        rows = await list_project_deployments(vercel_token, project_id)
        for raw in rows:
            deployment_id = str(raw.get("uid") or raw.get("id") or "")
            if not deployment_id:
                continue
            meta = raw.get("meta") or {}
            repo = _repository(meta, project)
            sha = str(meta.get("githubCommitSha") or meta.get("gitCommitSha") or "")
            branch = str(meta.get("githubCommitRef") or meta.get("gitCommitRef") or "")
            commit_message = str(meta.get("githubCommitMessage") or "")
            commit_author = str(meta.get("githubCommitAuthorLogin") or meta.get("githubCommitAuthorName") or "")
            if github_token and repo and sha:
                try:
                    commit = await get_commit(github_token, repo, sha)
                    if commit:
                        commit_message = (commit.get("commit") or {}).get("message") or commit_message
                        author = (commit.get("commit") or {}).get("author") or {}
                        commit_author = author.get("name") or commit_author
                except ValueError:
                    # Vercel metadata remains usable if GitHub commit lookup is unavailable.
                    pass

            deployment_url = raw.get("url") or ""
            if deployment_url and not deployment_url.startswith(("http://", "https://")):
                deployment_url = "https://" + deployment_url
            aliases = raw.get("alias") or []
            if isinstance(aliases, str):
                aliases = [aliases]
            normalized_aliases = [
                value if value.startswith(("http://", "https://")) else "https://" + value
                for value in aliases if isinstance(value, str) and value
            ]
            service = _match_service(db, user.id, deployment_url)
            if service is None:
                for alias in normalized_aliases:
                    service = _match_service(db, user.id, alias)
                    if service:
                        deployment_url = alias
                        break
            record = db.scalar(select(Deployment).where(
                Deployment.owner_id == user.id,
                Deployment.provider == "vercel",
                Deployment.provider_deployment_id == deployment_id,
            ))
            values = {
                "project_id": service.project_id if service else (record.project_id if record else None),
                "service_id": service.id if service else (record.service_id if record else None),
                "provider_project_id": project_id,
                "provider_project_name": project_name,
                "deployment_url": deployment_url,
                "target": str(raw.get("target") or ""),
                "state": str(raw.get("readyState") or raw.get("state") or "unknown").lower(),
                "repository": repo,
                "branch": branch,
                "commit_sha": sha,
                "commit_message": commit_message,
                "commit_author": commit_author,
                "created_at": parse_timestamp(raw.get("createdAt")),
                "ready_at": parse_timestamp(raw.get("ready")),
                "synced_at": datetime.now(timezone.utc),
            }
            if record:
                for key, value in values.items():
                    setattr(record, key, value)
                updated += 1
            else:
                db.add(Deployment(
                    owner_id=user.id, provider="vercel",
                    provider_deployment_id=deployment_id, **values
                ))
                created += 1
    db.commit()
    return {"created": created, "updated": updated, "projects_scanned": len(projects)}
