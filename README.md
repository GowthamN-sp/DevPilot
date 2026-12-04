# DevPilot

DevPilot is a monitoring and release intelligence dashboard for developers who manage several applications. It brings service health, incident history, and deployment activity into one workspace so you can see what changed and investigate when something goes wrong.

[Explore the live demo](https://devpilot-demo-tau.vercel.app) · [API health check](https://devpilot-api-saww.onrender.com/health)

Choose **Explore the public demo** to enter without creating an account. The demo uses read-only, simulated data for applications, incidents, and releases. The first visit after inactivity may take longer while the backend wakes up.

## What DevPilot does

| Feature | How it helps |
| --- | --- |
| Uptime and latency monitoring | Run HTTP health checks on approved endpoints, inspect response times, and see when each service was last checked. |
| Incident management | Review outages, slow responses, and recoveries alongside service history and dependencies. |
| Release intelligence | Sync Vercel deployment history, enrich releases with GitHub commit details, and compare changes in service health around a deployment. |
| Provider integrations | Browse resources from GitHub, Vercel, and Render in a private workspace. |
| Email notifications | Send configurable downtime, recovery, latency, incident, and deployment alerts through Resend in a private workspace. |
| Local recovery and audit history | Inspect logs and restart the bundled Docker demo service. Review recorded operational actions in the audit log. |

## Architecture

| Layer | Technology |
| --- | --- |
| Dashboard | React, Vite, Recharts, Vercel |
| API and monitoring | FastAPI, SQLAlchemy, Render |
| Persistent storage | PostgreSQL, Neon, Alembic |
| Email delivery | PostgreSQL transactional outbox, background worker, Resend |
| Local development | Docker Compose for PostgreSQL and the demo service |

The API records monitor results, incidents, and release data in PostgreSQL. When a configured event qualifies for an alert, DevPilot saves a delivery job in the database. The background worker sends it through Resend with retries, cooldowns, and delivery history.

Monitoring enforces an explicit hostname allowlist, validates resolved addresses, and applies request timeouts and response limits. Provider credentials stay on the backend. The API blocks write operations and provider connections in public demo mode.

## Demo scope

The hosted demo runs on Render Free, so monitoring pauses when the service sleeps. Email delivery and provider connections are available in a configured private workspace. Recovery actions support the bundled local Docker demo. AI investigation is planned.

## Developer documentation

The deployed version uses [`feature/cloud-readiness`](https://github.com/GowthamN-sp/DevPilot/tree/feature/cloud-readiness).

| Guide | What it covers |
| --- | --- |
| [Local development](https://github.com/GowthamN-sp/DevPilot/blob/feature/cloud-readiness/docs/LOCAL_DEVELOPMENT.md) | Local services, configuration, and development workflow |
| [Deployment](https://github.com/GowthamN-sp/DevPilot/blob/feature/cloud-readiness/docs/DEPLOYMENT.md) | Vercel, Render, Neon, and deployment verification |
| [Notifications](https://github.com/GowthamN-sp/DevPilot/blob/feature/cloud-readiness/docs/NOTIFICATIONS.md) | Recipient verification, alert rules, and delivery behavior |

## Author

**Gowtham N** · [GitHub](https://github.com/GowthamN-sp) · [LinkedIn](https://www.linkedin.com/in/gowtham--n/)
