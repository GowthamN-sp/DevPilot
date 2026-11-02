"""Small, explicit Vercel API client; credentials are supplied per request."""
from datetime import datetime, timezone
from typing import Any
from app.integrations.providers import request_json

def parse_timestamp(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        # Vercel timestamps are milliseconds since epoch.
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None

async def list_projects(token: str) -> list[dict[str, Any]]:
    data = await request_json("GET", "https://api.vercel.com/v9/projects", token,
                              provider="vercel", params={"limit": 100})
    return data.get("projects", [])

async def list_project_deployments(token: str, project_id: str, limit: int = 50) -> list[dict[str, Any]]:
    data = await request_json(
        "GET", "https://api.vercel.com/v6/deployments", token,
        provider="vercel", params={"projectId": project_id, "limit": limit},
    )
    return data.get("deployments", [])
