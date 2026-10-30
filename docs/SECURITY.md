# Security checklist before public deployment

- [ ] Replace development secret with a cryptographically random secret.
- [ ] HTTPS everywhere; secure cookie-based refresh sessions and CSRF protections.
- [ ] Email verification, password reset and login throttling.
- [ ] Tenant isolation tests for every endpoint.
- [ ] SSRF defense: block loopback/private/link-local/multicast/reserved IPs; resolve and revalidate DNS; revalidate redirects; prevent metadata-service access.
- [ ] Network egress allowlist for monitoring workers.
- [ ] Provider tokens encrypted at rest, scoped, revocable and never logged.
- [ ] Signed webhook validation and replay protection.
- [ ] AI prompt/log redaction and explicit user consent.
- [ ] Sandboxed patch execution; tests and human approval before PR/deploy.
- [ ] Immutable audit log export and retention policy.
- [ ] Database backups and restore drills.
- [ ] Dependency scanning, SAST, DAST and external security review.
