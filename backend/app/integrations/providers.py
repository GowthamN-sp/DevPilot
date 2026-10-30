from typing import Any
import httpx

TIMEOUT = httpx.Timeout(15.0, connect=5.0)

async def request_json(method: str, url: str, token: str, *, provider: str, params=None) -> Any:
    headers = {"Accept": "application/json"}
    if provider == "github":
        headers.update({"Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2022-11-28"})
    elif provider == "vercel":
        headers["Authorization"] = f"Bearer {token}"
    elif provider == "render":
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as client:
            response = await client.request(method, url, headers=headers, params=params)
    except httpx.RequestError as exc:
        raise ValueError(f"Could not reach {provider.title()} API: {exc.__class__.__name__}.") from exc
    if response.status_code == 401 or response.status_code == 403:
        raise ValueError(f"{provider.title()} rejected this credential or its permissions (HTTP {response.status_code}).")
    if response.status_code >= 400:
        message = "Provider API request failed"
        try:
            body = response.json()
            message = body.get("message") or body.get("error") or message
        except Exception:
            pass
        raise ValueError(f"{provider.title()}: {message} (HTTP {response.status_code}).")
    return response.json()

async def verify_and_describe(provider: str, token: str):
    if provider == "github":
        data = await request_json("GET", "https://api.github.com/user", token, provider=provider)
        return str(data.get("login") or "GitHub account")
    if provider == "vercel":
        data = await request_json("GET", "https://api.vercel.com/v2/user", token, provider=provider)
        user = data.get("user", {})
        return str(user.get("username") or user.get("name") or "Vercel account")
    if provider == "render":
        await request_json("GET", "https://api.render.com/v1/services", token, provider=provider, params={"limit": 1})
        return "Render account"
    raise ValueError("Unsupported provider.")

async def list_resources(provider: str, token: str):
    if provider == "github":
        rows = await request_json("GET", "https://api.github.com/user/repos", token, provider=provider,
                                  params={"per_page": 100, "sort": "updated", "affiliation": "owner,collaborator,organization_member"})
        return [{"id": str(x["id"]), "name": x["full_name"], "url": "",
                 "repository_url": x["html_url"], "description": x.get("description") or "",
                 "kind": "repository", "default_branch": x.get("default_branch", "main")}
                for x in rows]
    if provider == "vercel":
        data = await request_json("GET", "https://api.vercel.com/v9/projects", token, provider=provider,
                                  params={"limit": 100})
        projects = []
        for item in data.get("projects", []):
            aliases = item.get("targets", {}).get("production", {}).get("alias", []) or []
            domains = [alias if isinstance(alias, str) else alias.get("domain") or alias.get("name")
                       for alias in aliases]
            projects.append({
                "id": str(item.get("id") or item.get("name")),
                "name": item.get("name") or "Vercel project",
                "url": "",
                "description": "Vercel deployment project",
                "kind": "project",
                "domains": [domain for domain in domains if domain],
            })
        return projects
    if provider == "render":
        rows = await request_json("GET", "https://api.render.com/v1/services", token, provider=provider,
                                  params={"limit": 100})
        result = []
        for item in rows:
            service = item.get("service", item)
            url = service.get("serviceDetails", {}).get("url") or service.get("url") or ""
            if not url and service.get("name"):
                url = ""
            result.append({
                "id": str(service.get("id", "")),
                "name": service.get("name") or "Render service",
                "url": "",
                "monitor_url": url,
                "description": service.get("type", "Render service"),
                "kind": "service",
            })
        return result
    raise ValueError("Unsupported provider.")
