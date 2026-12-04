# Deployment: Vercel + Render free + Neon

This is a manual deployment guide. No cloud resources have been created or deployed by the readiness work. Keep `feature/cloud-readiness` until the changes are reviewed; publishing code is a separate user action.

## 1. Neon PostgreSQL

Create a free Neon project and a dedicated database for this demo. Choose a region near Render. Copy its **direct** connection string privately from Connect, preserving `sslmode=require` and `channel_binding=require` when supplied. The application accepts `postgres://`, `postgresql://` and `postgresql+psycopg://`; it normalizes the first two to psycopg 3. Production rejects SQLite and connections without explicit TLS.

Use the direct endpoint for migrations and transaction advisory locks. This single-process deployment has a small connection pool (default maximum eight). Preserve URL encoding of passwords. Do not paste connection strings into source, issue descriptions or screenshots. See [Neon connection guidance](https://neon.com/docs/connect/connect-from-any-app).

## 2. Required environment

| Variable | Location | Value |
| --- | --- | --- |
| `DATABASE_URL` | Render secret | Neon direct PostgreSQL URL with `sslmode=require` |
| `SECRET_KEY` | Render secret | Unique random value, at least 32 characters; Blueprint generates it |
| `ENVIRONMENT` | Render | `production` |
| `PUBLIC_DEMO` | Render | `true` for the portfolio demo |
| `FRONTEND_ORIGIN` | Render | Exact Vercel HTTPS origin, no trailing slash; comma-separated explicit origins supported |
| `PYTHON_VERSION` | Render | `3.11.14` |
| `VITE_API_URL` | Vercel build | Public HTTPS Render backend origin, no `/api` suffix |

Optional backend variables:

| Variable | Default / purpose |
| --- | --- |
| `INTEGRATION_ENCRYPTION_KEY` | Empty disables persisted provider connections; use a private Fernet key for authenticated non-demo use |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60`, range 1?1440 |
| `MONITOR_ENABLED` | `true`; false disables the background loop |
| `MONITOR_INTERVAL_SECONDS` | `30`, range 10?3600 |
| `MONITOR_TIMEOUT_SECONDS` | `8`, total deadline including DNS and body |
| `MONITOR_CONCURRENCY` | `4`, range 1?16; keep default on free hosting |
| `MONITOR_MAX_RESPONSE_BYTES` | `65536` raw response bytes |
| `MONITOR_ALLOWED_HOSTS` | Empty; comma-separated exact approved public destination hostnames |
| `DEMO_LIVE_URL` | Empty; exact operator-owned live health URL, enabled only if also host-allowlisted |
| `DEMO_EMAIL` | `demo@devpilot.example`; reserved for the fictional demo account |
| `ALLOW_LOCAL_MONITORING` | Must remain `false` in production |

Never put provider tokens, database credentials, JWT secrets or encryption keys in Vercel or `VITE_*` variables. `VITE_API_URL` is public by design.

## 3. Render backend

Use `render.yaml` as a Blueprint, selecting the reviewed source branch manually, or create a free Python web service with:

- Root directory: `backend`
- Python: `3.11.14`
- Build: `pip install -r requirements.txt`
- Start: `python -m app.cloud_start`
- Health check: `/health`
- Automatic deploys: off

Supply the required environment values above. The Blueprint intentionally omits the optional integration key; add a generated Fernet key only for private provider integration use. Generate secrets privately as described in [local development](LOCAL_DEVELOPMENT.md).

Start runs `alembic upgrade head`, then the idempotent demo seeder, then one Uvicorn worker. Migration or seed failures prevent serving. This avoids relying on a paid pre-deploy command or a shell unavailable on free services. Do not add multiple workers or replicas: process-local rate quotas and SQLite overlap guarantees are designed for one worker. PostgreSQL monitoring locks add defense across restarts/process overlap, but do not make this a distributed scheduler. See [Render Blueprint settings](https://render.com/docs/blueprint-spec).

To apply migrations manually from a trusted local terminal, activate the backend environment, temporarily set its `DATABASE_URL` to the private Neon URL and `ENVIRONMENT=development`, then run `alembic upgrade head`. Never run `downgrade` against production. Back up existing data first. Runtime startup uses production validation and runs the same upgrade. A failed readiness connection returns HTTP 503 with no database error details.

## 4. Demo seeding

For the public service keep `PUBLIC_DEMO=true`. Startup automatically runs the same logic as `python -m app.seed_demo`. To seed explicitly from a trusted terminal, configure the same database and `PUBLIC_DEMO=true`, migrate, then run that command. It creates all fictional records in one transaction and checks the reserved user before rerunning. A conflicting real account causes a safe failure. Existing demo records are intentionally not refreshed or reset.

The demo session is obtained with `POST /api/auth/demo`. The UI does this without registration. API dependencies block every authenticated write in public-demo mode, even when a UI control remains visible. Docker logs and recovery are also blocked. Deployment detail reads do not recalculate or modify sample incidents. Synthetic services are disabled, and their history is clearly labeled. Other accounts are inaccessible while public demo mode is active.

For an optional live demonstration, before the first seed set `DEMO_LIVE_URL=https://health.your-domain.example/health` and `MONITOR_ALLOWED_HOSTS=health.your-domain.example`, replacing both with an endpoint you control. The endpoint must resolve exclusively to public addresses on port 443 (or 80 for HTTP), return a small response, and not redirect. Leave these variables empty for a fully simulated demo. Public visitors cannot edit targets or trigger checks; only the background worker checks the configured live service.

## 5. Vercel frontend

Import the reviewed repository, choose the Vite framework and root directory `frontend`. Use Node 22, install `npm ci`, build `npm run build`, output `dist`. Set `VITE_API_URL=https://<actual-backend>.onrender.com` for Production and any intended Preview environment **before** building. Rebuild after changes; Vite embeds it at build time.

`frontend/vercel.json` provides the SPA fallback and basic security headers. Routes are currently selected through the dashboard's internal navigation; reloads initialize the Overview page. See [Vercel SPA configuration](https://vercel.com/docs/project-configuration/vercel-json).

Set Render's `FRONTEND_ORIGIN` to the final Vercel origin and restart the service. Use explicit preview origins if needed; wildcard Vercel domains are rejected. Confirm browser network requests reach the HTTPS backend without mixed-content or CORS errors.

## 6. Free-tier scheduling and limitations

The in-process worker runs only while the web service is awake. Render documents idle sleep after 15 minutes without inbound traffic and an ephemeral filesystem; PostgreSQL holds the persistent data. See [Render free-service limits](https://render.com/docs/free). No paid worker or synthetic keep-alive traffic is configured.

External scheduling cannot supply uninterrupted monitoring inside a sleeping instance. Render scheduled jobs are not included in this free architecture; a future independent scheduled runner would need its own authenticated execution design, quota review and shared locks. It is outside this phase. Do not schedule pings merely to prevent sleep. Last-check timestamps and stale indicators remain the source of truth.

## 7. Manual acceptance checks

1. Confirm `/health` is 200 against Neon and becomes 503 during a controlled database-unavailable test.
2. Open the Vercel demo, inspect applications, incidents, history and release details, then reload a deep URL.
3. Confirm write, provider-connect, arbitrary target, Docker logs and recovery requests return 403.
4. If live checks are configured, verify real DNS/TLS egress, persistence after restart, and stale behavior after sleep.
5. Privately verify non-demo GitHub/Vercel credentials in a separate environment; the public demo deliberately disables them.
6. Review Neon usage/quotas, backup/restore options and provider free-plan terms before relying on the service.

Live Neon, Render, Vercel and provider integration tests have not been performed by the local automated suite.


## 8. Optional Resend email setup

The default Render Blueprint sets `EMAIL_NOTIFICATIONS_ENABLED=false` and `PUBLIC_DEMO=true`. Leave these defaults for a recruiter demo; no Resend account or sender is required, and Settings shows a read-only preview. Email configuration is optional and does not gate application startup.

For a separate private deployment, create a Resend free account, add a domain you control, and complete the provider's SPF/DKIM verification (and review DMARC). Use a verified sender address on that domain. Create a sending-only API key scoped to the intended domain where available, and save it only as Render's private `RESEND_API_KEY`. The provider's [sandbox/testing sender](https://resend.com/docs/knowledge-base/403-error-resend-dev-domain) has recipient restrictions; use your account's permitted testing recipient until the domain is verified. DevPilot independently requires recipient verification even if Resend permits that address. See [Resend domain verification](https://resend.com/docs/dashboard/domains/introduction).

Set `PUBLIC_DEMO=false` only for the intended authenticated private environment, and configure:

| Variable | Default / required when enabling delivery |
| --- | --- |
| `EMAIL_NOTIFICATIONS_ENABLED` | `false`; set `true` explicitly for private email delivery |
| `EMAIL_PROVIDER` | `resend` |
| `RESEND_API_KEY` | Private sending API key; required when enabling |
| `EMAIL_FROM_ADDRESS` | Plain verified email address, such as `alerts@your-domain.com`; required when enabling |
| `EMAIL_REPLY_TO` | Optional plain email address |
| `NOTIFICATION_DASHBOARD_URL` | Defaults to the first frontend origin; use the actual HTTPS dashboard URL |
| `NOTIFICATION_BATCH_SIZE` | `10`, range 1?50 |
| `NOTIFICATION_WORKER_INTERVAL_SECONDS` | `10`, range 1?300 |
| `NOTIFICATION_MAX_RETRIES` | `4` retries after the first attempt, range 0?10 |
| `NOTIFICATION_DEFAULT_COOLDOWN_MINUTES` | `30`, range 0?1440; applied to new preference defaults |
| `NOTIFICATION_DAILY_GLOBAL_LIMIT` | `90` provider-attempt reservations per UTC day |
| `NOTIFICATION_DAILY_USER_LIMIT` | `20` per owner per UTC day |
| `NOTIFICATION_MAX_AGE_HOURS` | `12`, range 1?23, below provider idempotency retention |
| `NOTIFICATION_PROVIDER_TIMEOUT_SECONDS` | `15`, range 1?30 |

Do not use `VITE_*` for any email secret. Missing/invalid sender/provider configuration leaves the delivery worker inactive and email-triggering APIs return sanitized 503 errors; monitoring continues. Existing pending items remain durable until sending becomes available, but will be skipped after their maximum age. Changing `SECRET_KEY` invalidates verification/unsubscribe links and skips previously queued payloads.

Back up the intended database and apply `alembic upgrade head`; migration `0004_notifications` adds six tables after `0003_deployments`. The cloud startup runner also upgrades before serving. This implementation did not migrate any existing developer database. Restart after setting environment values. Sign in to Settings, save preferences, add recipients and explicitly request verification. After each recipient confirms while authenticated as the owner, normal alerts become eligible. Test emails are queued, not sent by request handlers, and require enabled preferences plus a verified recipient. No real email test was performed during implementation.

Resend documents a free allowance of 100 transactional emails per UTC day and 3,000 per month, including inbound email and multiple recipients. Default app limits are deliberately lower and include every reserved attempt (verification, tests, retries and abandoned claims). Other applications sharing the same Resend account consume its allowance too. Confirm your actual account limits; do not enable paid overages or upgrade automatically. See [Resend quotas](https://resend.com/docs/knowledge-base/account-quotas-and-limits). No separate paid worker or SMTP connectivity is required.

Operational acceptance in a separately authorized environment should verify sender DNS, actual inbox receipt, verification/unsubscribe behavior, retries after provider outages, PostgreSQL concurrent claims, and behavior after service sleep/restart. `sent` records provider acceptance only. The free Render service cannot guarantee timely monitoring or email delivery. Full API and delivery details are in [NOTIFICATIONS.md](NOTIFICATIONS.md).
