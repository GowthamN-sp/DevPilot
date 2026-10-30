# Feature inventory

## Implemented in the local MVP
- User registration/login with bcrypt password hashes and signed JWT bearer tokens.
- Owner-scoped project, service and incident operations.
- Project creation/deletion and service registration/deletion.
- Enable/disable monitoring for a service.
- Background HTTP health polling and manual check.
- Health result history and uptime summary endpoint.
- Incident creation on transition to down; automatic resolution after recovery; manual resolve.
- Dashboard aggregate metrics, service table, response-time chart.
- Application dependency map endpoint and UI overview.
- Bundled demo container logs and fixed allowlisted restart action.
- Audit event endpoint and UI.
- PostgreSQL Compose environment and SQLite development fallback.

## Explicitly not implemented yet
- Production OAuth connections to GitHub/Vercel/Render/Supabase.
- AI provider calls or AI-generated patches.
- Remote provider restart/deploy actions.
- Multi-user organizations/roles, billing and public status-page publishing.
- Browser extension and OpenTelemetry ingestion.
