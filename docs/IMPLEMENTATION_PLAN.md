# Implementation Plan

## Phase 1 — Local foundation (this package)
- Authentication and account isolation
- Projects and services
- HTTP monitoring and response-time history
- Incident creation/resolution
- Dashboard and service map
- Demo logs and allowlisted restart
- PostgreSQL Compose setup and tests

## Phase 2 — Provider integrations
- GitHub App/OAuth with least-privilege permissions
- Vercel, Render and Supabase adapters
- Webhook signature verification
- Deployment records and commit correlation

## Phase 3 — AI investigation
- Provider abstraction (Gemini/Groq/OpenAI, configurable)
- Evidence bundle with timestamps and source references
- Secret/PII redaction before model calls
- Separate facts, hypotheses and confidence
- Human review before any code action

## Phase 4 — Safe repair
- Isolated Git branch/worktree
- Patch generation and tests in a sandbox
- Diff review and approval
- GitHub PR creation
- Post-deployment verification and rollback plan

## Phase 5 — SaaS hardening
- Organization/team membership and roles
- Refresh-token rotation, email verification, password reset
- SSRF and network egress controls
- Rate limits, retention controls, backups and billing
- Hosted deployment, TLS, monitoring and incident response
