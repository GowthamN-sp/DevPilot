"""GitHub commit metadata lookup used to enrich Vercel deployment records."""
from app.integrations.providers import request_json

async def get_commit(token: str, repository: str, sha: str):
    parts = repository.split("/", 1)
    if len(parts) != 2 or not all(parts) or not sha:
        return None
    owner, repo = parts
    return await request_json(
        "GET", f"https://api.github.com/repos/{owner}/{repo}/commits/{sha}",
        token, provider="github",
    )
