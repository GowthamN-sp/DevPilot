# DevPilot

Application monitoring, incident management and release intelligence for developers managing several applications.

DevPilot brings endpoint health, incidents and deployment evidence into one dark dashboard. It helps answer which service needs attention, when its state changed, and whether a recent release coincided with a regression.

## Implemented features

- Account authentication and owner-isolated application workspaces.
- HTTP health checks, latency history, dependency maps and incident resolution.
- Bounded asynchronous polling with persisted results and deduplicated outage incidents.
- Encrypted GitHub, Vercel and Render credentials; provider resource discovery and import.
- Vercel release synchronization, GitHub commit enrichment and evidence-based release correlation.
- Allowlisted Docker recovery and logs for the bundled local demo.
- Optional verified-recipient email notifications through Resend, with transactional outbox, delivery history, retries, quotas and per-event preferences.
- Registration-free, read-only public demo with fictional applications, incidents, releases and response history.
- Production configuration for Vercel, Render and Neon; SQLite and Docker Compose remain available locally.

## Technology

React 18, Vite, React Router, Recharts and Lucide; Python 3.11, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL/SQLite, HTTPX, PyJWT, bcrypt and Fernet.

## Architecture

```mermaid
flowchart LR
    Browser[React SPA / Vercel] --> API[FastAPI / Render]
    API --> DB[(PostgreSQL / Neon)]
    Worker[Async polling in API process] --> DB
    Worker --> Targets[Approved public HTTP endpoints]
    API --> Providers[GitHub / Vercel / Render APIs]
    Mail[Optional outbox worker] --> DB
    Mail --> Resend[Resend HTTPS API]
```

Monitoring and optional email delivery workers run inside one backend process. The email worker claims committed outbox deliveries; provider calls never run inside incident transactions or API handlers. Each check validates all resolved addresses and connects to a validated IP with the original hostname for HTTP and TLS. Redirects are blocked. PostgreSQL transaction advisory locks prevent simultaneous checks of the same service across processes. Local SQLite uses process-level overlap protection.

## Security

Bearer JWTs have required expiration; passwords use bcrypt. Production rejects development secrets, non-TLS databases, wildcard origins and local monitoring. Provider credentials stay on the backend and use a separate Fernet encryption key. Public demo mutations, provider connections and Docker actions are denied by the API. Monitoring uses exact host approval, public-IP validation, connection pinning, deadlines, bounded concurrency and response limits.

## Honest limitations

Render free hosting sleeps when idle, so checks pause and can miss incidents. Recorded timestamps and stale indicators describe the last observation; they do not imply continuous uptime. Demo history is simulated. Release correlation does not establish causation. AI investigation and automatic rollback remain outside this phase. Email notifications are optional and disabled by default; the public demo never sends email.

Rate limits are bounded and process-local; the cloud startup deliberately uses one worker and conservative shared quotas behind Render's proxy. Browser tokens remain in localStorage. Email verification, password recovery, refresh sessions, managed retention, restore drills and independent penetration testing remain future work. This is a portfolio demo, not an always-on monitoring SLA.

## Project information

Maintainer: [GowthamN-sp](https://github.com/GowthamN-sp). Repository: [DevPilot](https://github.com/GowthamN-sp/DevPilot).

- [Local development](docs/LOCAL_DEVELOPMENT.md)
- [Deployment instructions](docs/DEPLOYMENT.md)
- [Deployment readiness and verification](DEPLOYMENT_READINESS.md)
- [Security boundaries](docs/SECURITY.md)
- [Email notifications and API](docs/NOTIFICATIONS.md)

No screenshots were present in the repository at the time of this update.
