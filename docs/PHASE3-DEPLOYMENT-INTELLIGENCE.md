# Phase 3 — Deployment Intelligence

## What is implemented
- Authenticated `POST /api/deployments/sync` calls the Vercel Projects and Deployments APIs using the current user's encrypted Vercel token.
- Deployment snapshots are upserted by `(owner_id, provider, provider_deployment_id)`, so repeated syncs update records instead of duplicating them.
- Vercel Git metadata is used to associate repository, branch, commit SHA, message and author when the provider supplies them.
- If a GitHub integration is connected and repository + SHA are available, DevPilot calls the GitHub commit endpoint to enrich commit metadata. GitHub lookup failure does not discard valid Vercel metadata.
- Service association is exact hostname matching against a monitored service URL. A deployment is not silently assigned to a workspace based on a similar project name.
- Deployment history and details are available in the UI.
- Release health compares the 30 minutes before and after the deployment, requiring at least two checks on each side. It flags unhealthy checks or a significant median latency increase.
- A possible release-related incident is created for a matched service, with duplicate open incidents suppressed.
- The assessment explicitly says temporal correlation does not prove causation.

## API
- `POST /api/deployments/sync` — discover/update deployments from connected Vercel account.
- `GET /api/deployments?limit=100` — list current user's deployment records.
- `GET /api/deployments/{deployment_id}` — get details and refresh the release assessment.

All endpoints require the existing bearer-token authentication. Queries are scoped to the authenticated owner.

## Matching rules and limitations
1. Provider deployment ID is the durable identity used for deduplication.
2. Repository association uses Vercel's Git metadata (`githubCommitRepo`, `githubCommitOrg`, commit SHA/ref) or project Git repository metadata. No fuzzy repo-name matching is performed.
3. Commit enrichment uses the GitHub `GET /repos/{owner}/{repo}/commits/{sha}` endpoint. A GitHub fine-grained token needs access to the repository and Contents: Read. If this is unavailable, Vercel commit metadata is retained.
4. Service matching uses deployment hostname against a monitored service hostname. Vercel preview hostnames will not match a production custom domain unless the exact hostname is monitored. Unmatched deployments remain visible and unassigned.
5. The current sync is user-triggered polling. It is not a webhook listener and does not claim instant event delivery. Schedule/background polling and verified webhooks can be added later.
6. The release assessment is a heuristic, not a causal proof. It may be insufficient until enough health samples exist after deployment.

## Setup (Windows PowerShell)
From the project root:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
```
Restart the backend, open DevPilot → Deployments → **Sync Vercel deployments**. Ensure Vercel is connected in Integrations. GitHub is optional for commit enrichment.

## Database safety
Migration `0003_deployments` is additive. It creates a new table and indexes; it does not drop or rewrite existing users, projects, services, incidents, integrations, provider credentials, or health history. Back up the database before applying any migration as standard practice.

## Backend route organization
`app/main.py` now only composes the FastAPI app, middleware, lifespan and routers. Existing endpoints are organized under `app/api/routes/` by auth, projects, services, dashboard, incidents, recovery and audit. Shared route helpers live in `common.py`. Integrations and deployments remain in their own API modules. Existing endpoint paths are preserved.
