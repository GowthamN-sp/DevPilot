# DevPilot Architecture

## Product boundary
DevPilot is a freelancer-oriented workspace that groups each client's application and its dependent services. It provides health monitoring, incident history, evidence collection and tightly scoped local recovery.

## Runtime
- React SPA calls FastAPI REST endpoints using a bearer access token.
- FastAPI owns authentication, authorization, project/service CRUD and incident lifecycle.
- PostgreSQL stores users, projects, services, health results, incidents and audit events.
- A lightweight asyncio monitor polls enabled HTTP endpoints and persists results.
- The bundled demo app provides a safe target for failure/recovery demonstrations.

## Data flow
1. User creates a project.
2. User registers a service URL.
3. Monitor worker performs periodic GET checks.
4. Result updates current service state and appends a health result.
5. Transition to down creates an incident; recovery from down resolves the latest open incident.
6. Dashboard reads aggregate service and incident state.

## Security boundaries
- Every project/service/incident read or mutation is checked against the authenticated owner.
- Passwords are bcrypt hashed; JWTs are signed with a configurable secret.
- Recovery is hard-coded to `docker compose restart demo-app`; no user-supplied shell command or container name.
- Logs are restricted to the bundled demo service.
- CORS is restricted to the configured frontend origin.
- Before public multi-tenant use, implement SSRF protection (DNS/IP validation and redirect revalidation), per-user rate limits, email verification, password reset, refresh-token rotation, secret management, TLS, backups, structured observability and security review.

## Scaling path
Keep the modular monolith until workload justifies extraction. If monitoring volume grows, move the polling loop to a separate worker process and use a queue. Add provider adapters behind stable interfaces; do not couple provider SDKs to route handlers.
