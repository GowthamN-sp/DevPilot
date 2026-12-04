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
5. A failed check creates one open outage incident; a successful check resolves matching outage incidents. PostgreSQL advisory locks and process-level guards prevent overlapping checks.
6. Dashboard reads aggregate service and incident state.

## Security boundaries
- Every project/service/incident read or mutation is checked against the authenticated owner.
- Passwords are bcrypt hashed; JWTs are signed with a configurable secret.
- Recovery is hard-coded to `docker compose restart demo-app`; no user-supplied shell command or container name.
- Logs are restricted to the bundled demo service.
- CORS is restricted to the configured frontend origin.
- Monitoring requires exact destination approval and public DNS answers; connections use a validated IP with original HTTP Host and TLS SNI. Redirects are blocked. Response sizes, total time and concurrency are bounded.
- Public demo sessions are read-only and see a fictional owner workspace. Production disables Docker access and requires TLS PostgreSQL and explicit HTTPS CORS origins.
- Process-local API quotas are bounded; the free cloud deployment uses one worker. Email verification, password reset, refresh sessions, managed backups and independent security review remain future work.
- See [deployment limitations](DEPLOYMENT.md) for sleeping Render instances and [readiness results](../DEPLOYMENT_READINESS.md) for validation scope.

## Scaling path
Keep the modular monolith until workload justifies extraction. If monitoring volume grows, move the polling loop to a separate worker process and use a queue. Add provider adapters behind stable interfaces; do not couple provider SDKs to route handlers.


## Optional email notifications

The monitoring engine, incident resolution route and release correlator write `notification_events` and `notification_deliveries` in the same SQLAlchemy transaction as their state changes. A savepoint isolates optional outbox write failures; SQLite explicitly begins an outer transaction so releasing a savepoint cannot prematurely commit an event. Event keys and event/recipient pairs have unique constraints. Downtime/incident creation and automatic recovery/resolution use a single prioritized notification for each transition.

`notification_preferences` controls event types, enabled state, response-time threshold and cooldown. `notification_recipients` holds active/verified state, SHA-256 verification-token digests, generation identifiers and expiration. Bearer verification tokens are derived with a keyed HMAC and are never stored in event payloads. `notification_attempts` records delivery outcomes; `notification_counters` serializes claims and UTC-day reservations across processes.

The delivery worker selects due rows with PostgreSQL `FOR UPDATE SKIP LOCKED` plus a short shared claim/counter lock. SQLite obtains a write lock before selecting claims. It commits a lease and quota reservation before contacting Resend over HTTPS, then conditionally finalizes using the claim token. No database transaction spans a provider call. Expired leases recover after a crash; retries reuse deterministic payloads and stable provider idempotency keys. A recipient/key fingerprint skips old deliveries after opt-out/rejoin or signing-key rotation.

The worker is sequential and bounded by batch size, total provider timeout, retry count and maximum age. It rechecks ownership, verification, preferences and demo exclusions before sending. Cancellation retains the lease for recovery. Both background tasks receive the same shutdown event and shut down concurrently before engine disposal. No external scheduler or paid worker is required; sleeping free hosting delays both observation and delivery.

Settings exposes recipient management, preferences and paginated attempt history. Verification links carry tokens in a URL fragment and require authenticated confirmation by the owning account. Unsubscribe links use a separate HMAC purpose and require an explicit POST confirmation; GET requests and link scanners do not mutate subscriptions. Public demo settings are a read-only preview.
