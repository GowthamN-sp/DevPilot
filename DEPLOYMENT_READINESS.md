# Deployment readiness

Assessment date: 2026-11-27. Branch: `feature/cloud-readiness`.

## Assessment

The source is prepared for a manually configured, read-only portfolio demo on Vercel, Render free and Neon, plus optional email delivery in a separate authenticated private environment. Local verification passed. Live cloud deployment and integration acceptance remain required before calling the deployment verified. No commit, push, merge, deployment, database deletion or user-data reset was performed.

## Existing functionality audited

The original application already provided JWT/bcrypt authentication, owner-isolated projects/services/incidents, dashboard metrics, persisted asynchronous monitoring, local Docker logs/recovery, encrypted GitHub/Vercel/Render connections, provider imports, Vercel deployment sync and release correlation. These paths were retained. Original migrations, Compose configuration and SQLite support remain in place.

## Implemented changes

- Validated environment settings, PostgreSQL URL normalization, explicit TLS requirement, bounded pool and connection timeout, explicit production origins and secret checks.
- Database-backed `/health` readiness returning 503 on failure; single-process cloud startup migrates and seeds before serving; bounded shutdown and disposal.
- Exact monitoring host approval; all-address DNS validation, IPv4/IPv6 private/reserved/metadata and transition blocking, pinned TCP destination with original Host/TLS hostname, no redirects or environment proxies, raw-body byte limit, total timeout and bounded DNS/concurrency/task batches.
- Per-service process overlap guard, PostgreSQL transaction advisory lock, open-incident lookup independent of previous status, outage recovery resolution, one attempt per cycle and controlled retry after failures. A database failure no longer ends the polling loop.
- Backend-enforced restricted demo sessions, disabled registration and authenticated writes, fictional seed dataset with atomic/idempotent initialization and optional exact live target. Demo worker avoids ordinary user records and synthetic services.
- Production Docker denial while retaining fixed local Compose actions. Provider error sanitization, validation input redaction, generic monitoring errors, conservative legacy/log redaction, encrypted credentials and bounded request quotas.
- Updated vulnerable dependencies; PyJWT replaces python-jose while preserving valid HS256 tokens. Test-only dependency separated into `requirements-dev.txt`.
- Render Blueprint, Vercel SPA fallback, API build configuration guard, demo/freshness indicators, disabled demo service actions and safe integration/recovery views. Existing dark styling and mobile layout retained.
- Rewritten portfolio README, separate local/deployment guides and current security/architecture notes.

## Verification results

| Check | Result | Scope |
| --- | --- | --- |
| Backend `python -m pytest -q -p no:cacheprovider` | **74 passed**, one test-client deprecation warning | Python 3.11.14; preserves all 40 cloud-readiness tests and adds 34 notification/migration tests |
| Frontend `npm run build` | **Passed** | Node 22.16.0; explicit placeholder HTTPS API origin |
| `npm audit` after router update | **0 known vulnerabilities** | Resolved frontend dependency tree |
| `python -m pip_audit --progress-spinner off --cache-dir .tool-cache/audit` | **No known vulnerabilities found** | Isolated installed backend environment, including audit/test tooling |
| SQLite Alembic upgrade twice | **Passed** | Real temporary SQLite file; all application tables present |
| `git diff --check` | **Passed** | No whitespace errors |
| Neon/PostgreSQL, Render, Vercel, GitHub credentials | **Not run** | No real cloud resources or provider tokens used |

Regression coverage includes missing authentication, cross-owner service/project/deployment reads and mutations, real password login and expired/missing-expiry tokens, demo backend write denial, idempotent sample counts, DNS pinning/rebinding, redirects, IPv4/IPv6 SSRF, response caps, total timeout, concurrency/overlap, incident deduplication/resolution, worker recovery/shutdown, production Docker restrictions, database health failure, encryption and credential redaction.

Network checks use mocked DNS/HTTP transports. Their assertions verify the pinned IP, Host header, TLS hostname extension and blocked redirect behavior; they do not establish live TLS or hostile DNS correctness on the cloud. Concurrency/dedup tests use SQLite and mocked HTTP results. PostgreSQL advisory-lock behavior remains a required real integration test. The migration smoke test uses a real isolated SQLite database; no existing database was migrated. Test fixtures override database access and disable real monitoring.

The frontend build emits a warning for a roughly 713 kB JavaScript chunk (211 kB gzip). Automated browser/visual QA and mobile interaction testing were not performed. The Starlette test client warns that HTTPX support is deprecated in favor of httpx2; current tests pass and runtime HTTPX monitoring is unaffected.

## Security findings and limits

Initial dependency auditing identified vulnerable backend packages and two moderate frontend router findings. Affected packages were updated, the JWT dependency was replaced, and subsequent audits passed. Counts reflect published advisory data at verification time, not an assurance of future safety.

The public demo is intentionally read-only. Private multi-user production use still needs session-storage review, email verification/password recovery, stronger account-abuse handling, managed backups/restore drills, retention management and independent security testing. Tokens remain in localStorage. Log redaction is conservative and cannot identify every free-form secret. Provider credentials must never appear in user-visible configuration or container logs.

API quotas are process-local, with bounded buckets and a global cap. Cloud startup ignores forwarded client headers, so Render proxy addresses can share per-address limits. This favors a small portfolio demo and can throttle simultaneous visitors; use a reviewed shared limiter and trusted proxy configuration before scaling. Keep one worker.

Render free services can sleep after idle periods and have ephemeral storage; the worker cannot monitor during sleep. There are no paid workers, artificial keep-alive requests or external scheduled pings. External scheduling was evaluated and is not a substitute for an independent always-running monitor. See [Render's limits](https://render.com/docs/free). Neon persists recorded results; stale labels describe the age of the latest observation.

## Required configuration and remaining manual actions

1. Provision a dedicated Neon database and verify direct PostgreSQL TLS connections, migrations, restart persistence and advisory-lock behavior.
2. Set backend `ENVIRONMENT=production`, `PUBLIC_DEMO=true`, random `SECRET_KEY`, private `DATABASE_URL` with `sslmode=require`, and exact HTTPS `FRONTEND_ORIGIN`. Render uses `PYTHON_VERSION=3.11.14`.
3. Set frontend `VITE_API_URL` to the actual HTTPS Render origin before building. Configure Vercel root `frontend` and Render root `backend` using the supplied files.
4. Leave `ALLOW_LOCAL_MONITORING=false`. Optional live checks need an operator-owned `DEMO_LIVE_URL` plus its exact `MONITOR_ALLOWED_HOSTS`. Optional private provider connections need a stable Fernet `INTEGRATION_ENCRYPTION_KEY`; the public demo needs no provider account.
5. Perform the acceptance checklist in [DEPLOYMENT.md](docs/DEPLOYMENT.md), including real health failure, CORS, deep reload, read-only restrictions, live target TLS, worker restart/sleep freshness and separate private provider verification.
6. Review provider quotas and backup arrangements. Current source remains uncommitted; publication/deployment is a separate user action.

## Email notification implementation

Email remains disabled by default. The public demo remains usable with no Resend account or credentials. Previous uncommitted cloud-readiness work was preserved and no existing developer database was migrated or modified. No real email, commit, push, deployment or paid provisioning was performed.

Implemented events: service downtime/recovery, threshold-crossing high response time, incident creation, automatic/manual incident resolution, deployment failure and supported release performance regression. Specific outage/release events and their generic incident fallback share one transition/deduplication key; repeated polling does not create a new message. Per-event cooldowns and recipient/event preferences apply before queuing and are rechecked before sending.

Six new models/tables are provided by additive Alembic migration `0004_notifications` after `0003_deployments`: NotificationPreference, NotificationRecipient, NotificationEvent, NotificationDelivery, NotificationAttempt and NotificationCounter. Existing migration history is unchanged. Event and delivery inserts share the incident/state transaction with a savepoint; SQLite explicitly starts an outer transaction to prevent premature savepoint commits. Deduplication and event/recipient/attempt uniqueness are database-enforced.

The async delivery worker uses durable pending state, a serialized short claim transaction, PostgreSQL row locking/skip-locked selection, SQLite write-lock compatibility, claim tokens, expiration and abandoned-claim recovery. It sends sequential bounded batches over HTTPS and never holds a database transaction during provider calls. Attempts reserve durable global/owner UTC-day quotas; exponential backoff, numeric Retry-After handling, maximum retries, permanent failures and maximum queue age bound delivery work. Stable Resend idempotency keys and deterministic snapshots reduce duplicate acceptance after timeouts/crashes. Stale claim holders cannot send or overwrite a newer claim. No new runtime dependencies were required.

Recipient verification uses single-use, 30-minute HMAC capability tokens stored only as SHA-256 hashes. Random generation identifiers enable token reconstruction for the worker without plaintext token storage. Recipient/key fingerprints invalidate queued payloads after opt-out/rejoin or signing-key rotation. Unsubscribe is purpose-separated, revocable, available without registration, and requires explicit POST confirmation. Normal notification APIs use bearer authentication and owner predicates. Five-recipient caps, three verification/test requests per account per UTC hour, per-recipient verification cooldown, input validation and backend-only sender configuration constrain abuse.

Fixed HTML/plain-text templates provide all requested alert types plus verification and test messages. They escape HTML and include only short sanitized service names, incident references, status, timestamps, and operator-configured dashboard links. They omit target URLs, logs, provider response bodies and backend credentials. Verification links use URL fragments and require an owning authenticated session to complete. Provider failures use fixed sanitized reasons. The worker checks demo ownership independently of the global demo flag.

Settings now includes enabled state, event switches, threshold/cooldown fields, save/disable actions, verified-recipient management, queued test email, paginated delivery/attempt history, accessible labels, responsive styles and loading/error/success/empty states. Demo Settings shows a read-only preview. The app handles verification and explicit unsubscribe links without redesigning unrelated pages.

### API endpoints

Prefix `/api/notifications`:

| Method | Endpoint |
| --- | --- |
| GET / PUT | `/preferences` |
| GET / POST | `/recipients` |
| DELETE | `/recipients/{id}` |
| POST | `/recipients/{id}/verify` |
| POST | `/verify` |
| POST | `/test` |
| POST | `/disable` |
| GET | `/history?page=1&page_size=20` |
| POST | `/unsubscribe` (signed capability; no bearer session) |

All authenticated notification mutations are denied in public demo mode; unsubscribe has its own explicit demo rejection. Verification/test handlers only enqueue work. See [the notification guide](docs/NOTIFICATIONS.md) for payloads and delivery semantics.

### Notification verification results

- Final backend suite: **74 passed**, one existing Starlette/HTTPX test-client deprecation warning. All 40 prior tests remain passing.
- Frontend production build: **passed** with explicit placeholder HTTPS API origin; existing bundle-size warning remains (713 kB / 211 kB gzip).
- Backend pip-audit: **no known vulnerabilities found**. Frontend npm audit: **zero vulnerabilities**.
- Git whitespace check: **passed**.
- Temporary SQLite tests cover fresh upgrades, upgrading an existing 0003 schema without losing its user record, and two concurrent file-based SQLite delivery claims.
- Offline PostgreSQL SQL generation for `0003_deployments:head` passes. This is SQL compilation, not a real PostgreSQL integration test.
- Notification tests cover transaction rollback and outbox failure isolation, meaningful transitions, deduplication, cooldown expiry, preferences, recipient verification/expiry/single use, ownership, limits, unsubscribe/disable, provider timeouts/error classification, deterministic retry payloads, permanent/max-attempt failures, age limits, abandoned/stale claims, cancellation, key rotation, template escaping/redaction and demo exclusions.
- Every provider call in automated tests is mocked or explicitly prohibited by test fixtures. No real email was sent. Frontend browser/mobile interaction, real inbox rendering, live Resend and PostgreSQL contention were not tested.

### Email environment and remaining acceptance

No new environment values are required while email is disabled. To opt in privately, set `PUBLIC_DEMO=false`, `EMAIL_NOTIFICATIONS_ENABLED=true`, `EMAIL_PROVIDER=resend`, private `RESEND_API_KEY`, a verified `EMAIL_FROM_ADDRESS`, and the actual frontend URL through `NOTIFICATION_DASHBOARD_URL` or `FRONTEND_ORIGIN`. `EMAIL_REPLY_TO` is optional. Batch size, interval, retry count, default cooldown and daily global/user limits are documented with defaults in [DEPLOYMENT.md](docs/DEPLOYMENT.md) and `backend/.env.example`; maximum age defaults to 12 hours and provider timeout to 15 seconds.

Before a real integration check, back up and migrate the intended database, verify sender DNS/domain and recipient consent, review actual Resend quotas, and separately authorize real email delivery. Resend's documented free allowance is 100/day and 3,000/month; default app reservations cap at 90/day globally and 20/day per owner, counting tests, verification and retries. Other applications sharing the provider account reduce available headroom. See [Resend quotas](https://resend.com/docs/knowledge-base/account-quotas-and-limits).

The outbox is at-least-once with provider idempotency, not exactly-once inbox delivery. `sent` records provider acceptance; bounce/delivery webhooks and inbox rendering verification are not implemented. In-flight requests cannot be recalled by a simultaneous disable. Maximum queue age stays below Resend's 24-hour idempotency retention. Retain compatible template rendering across deploys. Pending/failed history and quota counters have no automatic retention cleanup yet.

Free Render sleep delays both monitoring and email, and older deliveries or verification links may expire before wake-up. No paid worker, external scheduler or artificial keep-alive was added. Real PostgreSQL locks, provider authentication, sender verification, inbox receipt and post-sleep operational behavior remain manual integration blockers. Local implementation is complete and tested; real production email delivery remains unverified.

## Files

Current uncommitted inventory includes the preserved cloud-readiness work and this notification implementation.

Created:
- `DEPLOYMENT_READINESS.md`
- `TASKS.md`
- `backend/alembic/versions/0004_notifications.py`
- `backend/app/api/notifications.py`
- `backend/app/cloud_start.py`
- `backend/app/notifications/__init__.py`
- `backend/app/notifications/providers.py`
- `backend/app/notifications/service.py`
- `backend/app/notifications/templates.py`
- `backend/app/notifications/worker.py`
- `backend/app/redaction.py`
- `backend/app/seed_demo.py`
- `backend/requirements-dev.txt`
- `backend/tests/conftest.py`
- `backend/tests/test_cloud_readiness.py`
- `backend/tests/test_migrations.py`
- `backend/tests/test_notifications.py`
- `docs/DEPLOYMENT.md`
- `docs/LOCAL_DEVELOPMENT.md`
- `docs/NOTIFICATIONS.md`
- `frontend/src/features/notifications/NotificationSettings.jsx`
- `frontend/src/features/notifications/notifications.css`
- `frontend/vercel.json`
- `render.yaml`

Modified:
- `.gitignore`
- `README.md`
- `backend/.env.example`
- `backend/app/api/deployments.py`
- `backend/app/api/routes/auth.py`
- `backend/app/api/routes/common.py`
- `backend/app/api/routes/incidents.py`
- `backend/app/api/routes/recovery.py`
- `backend/app/api/routes/services.py`
- `backend/app/core/config.py`
- `backend/app/database.py`
- `backend/app/integrations/providers.py`
- `backend/app/main.py`
- `backend/app/models.py`
- `backend/app/monitor.py`
- `backend/app/monitoring/release_correlator.py`
- `backend/app/schemas.py`
- `backend/app/security.py`
- `backend/app/url_safety.py`
- `backend/requirements.txt`
- `docs/ARCHITECTURE.md`
- `docs/SECURITY.md`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/src/App.jsx`
- `frontend/src/api.js`
- `frontend/src/components/common/ServiceTable.jsx`
- `frontend/src/features/deployments/pages/DeploymentsPage.jsx`
- `frontend/src/features/pages/SettingsPage.jsx`
- `frontend/vite.config.js`

Ignored local tooling: `.cloud-venv/` and `.tool-cache/`; frontend build output remains ignored. Existing secrets and database files were not edited.
