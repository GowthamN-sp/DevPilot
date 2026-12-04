# Security boundaries and findings

## Implemented

- Owner-scoped project, service, incident, audit, deployment and integration access.
- HS256 JWT verification requires both subject and expiration; production requires a non-development secret of at least 32 characters. Existing valid HS256 sessions remain compatible after the PyJWT migration.
- bcrypt password hashing; registration rejects passwords over bcrypt's 72-byte limit.
- Bounded process-local request quotas: 20 authentication and 120 other requests per minute per connection address, plus a global 600-request quota. At most 4096 rate-limit buckets exist. `/health` is exempt for platform readiness checks. Untrusted forwarding headers are ignored.
- Production requires PostgreSQL TLS and explicit HTTPS CORS origins. Validation responses omit submitted credentials and generic server errors omit exception text.
- Provider credentials are Fernet-encrypted on the backend. Missing keys produce safe errors. Provider error bodies are not reflected to clients. Runtime access logs are disabled by cloud startup.
- Monitoring only permits exact approved hosts and standard ports, rejecting embedded credentials, fragments, private/local/reserved/multicast/metadata IPs, mapped IPv4 and IPv6 translation/transition ranges. All DNS answers must pass. A pinned address is used for TCP with the original hostname for Host and certificate validation. Redirects are never followed, environment proxies are ignored, and raw response bodies are streamed under a byte limit and a total deadline.
- DNS work is bounded; worker concurrency and scheduled task batches are bounded. PostgreSQL transaction advisory locks and an in-process guard prevent simultaneous checks of a service. Errors stored by new checks use generic text. Legacy error text and local Docker logs receive conservative pattern redaction on response.
- Public demo sessions reject authenticated mutations, personal accounts, integration writes, manual checks, recovery and Docker logs. Sample services are disabled. The worker only permits the configured operator-owned live demonstration in the demo workspace.
- Docker recovery remains a fixed local-development command with no shell and no command/container input. No Docker socket or recovery functionality is configured in cloud hosting.

## Remaining limits

The read-only public portfolio demo is the intended public deployment in this phase. localStorage bearer sessions, process-local/shared proxy quotas, missing email verification/password recovery, absent account lockout, growing health history, no independent security assessment and no configured backup/restore drill remain limitations. Redaction patterns cannot recognize every possible free-form secret; never log credentials in application/container output.

Allowlisting assumes the operator approves destinations they control or are authorized to monitor. Cloud network-level egress policy would add defense in depth. DNS/TLS pinning is covered by a mocked transport regression, not a live hostile-DNS integration test. Direct PostgreSQL advisory locking is implemented but remains unverified against Neon. Keep one Uvicorn worker on the free deployment.

Dependency audits were run during readiness verification; see [the readiness report](../DEPLOYMENT_READINESS.md). Audit results describe the advisory databases at that time and do not replace ongoing updates. No webhooks, AI investigation, arbitrary execution, auto-rollback were added. Optional email notifications are described below.


## Notification security

Email is disabled by default. Missing sender/key configuration leaves delivery inactive and queue-triggering APIs return sanitized 503 errors, without preventing monitoring or application startup. The public demo blocks all configuration/verification/test mutations and event production, and worker checks exclude demo-owned records even if demo mode is later disabled.

Only active, verified addresses receive normal notifications. Verification messages are the deliberate exception. Five recipients per owner are allowed; owner mutations serialize the cap check. Verification and test requests each allow three requests per owner per UTC hour; verification also has a one-minute recipient cooldown. Every provider attempt, including verification, tests, retries and abandoned reservations, counts against durable global/per-owner UTC-day limits. Default daily caps are 90 globally and 20 per owner.

Verification tokens expire after 30 minutes, are single-use, use constant-time digest comparison and are stored only as SHA-256 hashes. Random generation identifiers permit deterministic HMAC token construction inside the worker without storing plaintext bearer tokens. `SECRET_KEY` must stay strong and private. Its rotation invalidates old links and skips pending old payloads. Removing a recipient revokes links; disabling notifications also revokes pending verification requests. Unsubscribe capability tokens are purpose-separated, revocable and only act after explicit POST confirmation. They disable one address, not other recipients.

API payloads reject unknown fields. Sender/reply-to addresses and dashboard origin are backend configuration, never user-supplied email headers. Templates have fixed subjects and escaped HTML values; event contexts contain only short sanitized names, status, incident references, timestamps and an operator-approved dashboard link. They exclude target URLs, logs, provider bodies and credentials. Tokens appear in email links as necessary, but not API history, logs, query strings or database context JSON. Provider errors use fixed sanitized reasons.

The outbox provides at-least-once processing, not a claim of exactly-once inbox delivery. Resend idempotency reduces duplicates within its retention window. Retry age is capped below that window; sender, reply-to, event timestamp and dashboard link are snapshotted for stable retries. Keep template rendering compatible across rolling deployments; changed payloads under an old provider key are rejected rather than retried with a new key. An already in-flight network request cannot be recalled by a simultaneous disable/unsubscribe. Provider acceptance is recorded as `sent`; bounce/inbox-confirmation webhooks are not implemented. Real PostgreSQL/Resend integration and an independent security review remain required.
