# Optional email notifications

Email is disabled by default. The public demo needs no Resend account and never queues or delivers email, even if email environment flags are accidentally enabled. Existing monitoring remains usable without email configuration.

## Event behavior

| Event | Trigger |
| --- | --- |
| `service_down` | A health failure opens an outage incident |
| `service_recovered` | A successful check resolves the outage, or recovers from down after manual resolution |
| `high_latency` | A successful check crosses the configured latency threshold from below, or resumes above the threshold after an unsuccessful check |
| `incident_created` | Fallback when a newly opened incident's more specific downtime/deployment event is disabled |
| `incident_resolved` | Manual resolution, or fallback when automatic recovery alerts are disabled |
| `deployment_failed` | Existing release assessment first sees a failed deployment |
| `performance_regression` | Existing release correlator first detects a possible post-release regression |

Specific events take priority over generic incident alerts when both describe one transition. Downtime/opening and automatic recovery/resolution each have one deduplication key. The first enabled matching preference determines the email type. Generic incident events still work when the more specific switch is disabled. Repeated checks and repeated release reads do not produce repeated email. Manual resolution followed later by observed recovery can produce two meaningful notifications at different times.

Cooldown applies per owner, event type and service/deployment scope, across restarts. It suppresses repeated newly detected transitions inside the configured window rather than delaying or replaying them. Preferences and active/verified recipient status are checked when queuing and again before sending. Changes do not retroactively create missed events. Set cooldown to zero to disable suppression. High-latency thresholds are 100?120000 ms.

## Database and delivery

Migration `0004_notifications` follows `0003_deployments` and adds six tables: `notification_preferences`, `notification_recipients`, `notification_events`, `notification_deliveries`, `notification_attempts` and `notification_counters`. It performs no data reset. Apply it with `alembic upgrade head` only after backing up the intended database. No existing developer database was migrated during implementation.

The outbox is written in the same transaction as the incident or state transition. A unique hashed event key and unique event/recipient pair prevent duplicate work. Optional outbox write errors are isolated with a savepoint and a generic warning. PostgreSQL uses a shared short row lock plus `FOR UPDATE SKIP LOCKED`; SQLite obtains a write lock before claim selection. A real file-based SQLite two-worker test covers claim exclusion. PostgreSQL locking remains to be verified against a real PostgreSQL deployment.

The async worker processes up to ten due deliveries per batch, one HTTP request at a time. It reserves durable UTC-day global/user attempt quotas and commits a lease before contacting Resend. It never holds a database transaction during HTTP. Each attempt has history; a completion updates only the matching live claim token. Expired claims are marked abandoned and recovered. Cancellation intentionally leaves recoverable leases. Provider failures do not stop monitoring or alter committed incidents.

Retries use exponential backoff starting at 60 seconds, capped at six hours; numeric `Retry-After` is respected up to one hour. Four retries means at most five reserved attempts. Timeouts, HTTP 408/425/429/5xx and concurrent-idempotency conflicts retry. Other provider rejections fail permanently. Verification requests expire in 30 minutes; all delivery work expires after 12 hours by default, with a configurable maximum of 23 hours. Daily-quota exhaustion defers work to the next UTC midnight, but expired work will be skipped instead of sending stale alerts.

Resend retains idempotency keys for 24 hours. Stable keys and deterministic template inputs reduce duplicates after an accepted request times out or a process crashes. Maximum queue age stays below that window. Sender, reply-to, event timestamp and dashboard URL are snapshotted. Recipient opt-out/rejoin or signing-key changes invalidate old queued payloads through a stored fingerprint. Preserve compatible template rendering across deploys. This is at-least-once processing with provider deduplication, not an exactly-once delivery guarantee. See [Resend idempotency guidance](https://resend.com/docs/dashboard/emails/idempotency-keys).

`sent` means Resend accepted the request, not that it reached the inbox. Delivery/bounce webhooks are not part of this implementation. The history API displays pending, claimed, sent, failed and skipped states with attempt outcomes and sanitized reasons. There is no automatic data-retention cleanup; include notification records and quota counters in future retention planning.

## Recipient verification and unsubscribe

Add up to five recipient addresses per account, then request verification. Verification messages are the only messages allowed to unverified recipients. Their 30-minute, single-use HMAC tokens are stored only as SHA-256 hashes; the worker reconstructs them from a random generation identifier and the private signing key. API responses and event JSON never expose bearer tokens or their hashes. Completion requires authentication as the recipient record's owner. A person receiving the link must sign into that DevPilot account to confirm it.

Links use frontend URL fragments, so tokens do not appear in HTTP query strings or referrers. The dashboard opens Settings for verification links. Unsubscribe links work without registration/login but require a deliberate confirmation POST; GET/link scanners cannot opt a user out. The token is separately scoped to unsubscribe. Removing or unsubscribing an address revokes its links and causes pending delivery to be skipped. Authenticated **Disable notifications** disables account alerts and revokes outstanding verification requests. A network request already in flight cannot be recalled.

Verification and test-email requests each allow three requests per account per UTC hour. Verification adds a one-minute per-recipient throttle. All provider attempts, including verification, tests and retries, count toward daily limits. The public demo rejects every email-triggering/configuration mutation at the backend and never runs the delivery worker.

## API reference

All paths have prefix `/api/notifications`. All routes require the existing bearer authentication except the capability-protected unsubscribe POST.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/preferences` | Preferences, event options, demo/config availability |
| PUT | `/preferences` | Save enabled state, event types, threshold and cooldown |
| POST | `/disable` | Disable account notifications and revoke pending verification |
| GET | `/recipients` | List active owned recipients, without security token fields |
| POST | `/recipients` | Add `{ "email": "alerts@example.com" }` |
| DELETE | `/recipients/{id}` | Soft-remove owned recipient, preserving history |
| POST | `/recipients/{id}/verify` | Queue a verification email |
| POST | `/verify` | Confirm `{ "recipient_id": 1, "token": "<link token>" }` |
| POST | `/test` | Queue a fixed test to active verified recipients; preferences must be enabled |
| GET | `/history?page=1&page_size=20` | Owner-scoped delivery and attempt history; page size max 50 |
| POST | `/unsubscribe` | Confirm signed recipient capability; no bearer session required |

Preference payload fields are `enabled`, `event_types`, `response_time_threshold_ms` and `cooldown_minutes`. Unknown fields and event types are rejected. No route accepts sender addresses, HTML templates, subjects, provider credentials or arbitrary email headers.

## Security and operational limits

Sender and reply-to addresses are operator-only configuration. Fixed subjects and escaped HTML/plain-text templates contain concise sanitized service names, incident references, status, timestamps and safe dashboard links. They never include target URLs, incident logs or raw provider errors. Backend-only Resend credentials must not be exposed through `VITE_*`, history or logs. Verification emails necessarily contain their private confirmation links; protect inbox access.

Both monitoring and notification workers stop when free Render hosting sleeps. An incident may not be detected promptly, queued mail may wait until wake-up, and expired verification or stale notifications are skipped. No paid service or keep-alive pings are configured. Durable queueing improves recovery but cannot guarantee timely observation or inbox delivery. See [Render free hosting](https://render.com/docs/free).

Live Resend delivery, DNS sender validation, inbox rendering and PostgreSQL contention have not been tested. Automated provider tests use mocks exclusively. Before any real delivery, the operator must explicitly configure and verify the sender and recipient, review quotas, and separately authorize a real integration check.
