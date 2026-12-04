# Local development

Use Python 3.11 and Node 22. Keep all `.env` files private. Commands below are PowerShell from the repository root.

## Backend with SQLite

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Edit `backend/.env`: set `DATABASE_URL=sqlite:///./devpilot.db`, `ENVIRONMENT=development`, `PUBLIC_DEMO=false`, and a random `SECRET_KEY`. Generate a secret privately with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Do not paste generated secrets into logs or commit them.

```powershell
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API documentation: http://127.0.0.1:8000/docs. Database tables are managed with Alembic; startup does not silently recreate them. Back up an existing database before migrations. Do not downgrade or delete a database to troubleshoot startup.

## Docker PostgreSQL and bundled service

From the repository root, copy `.env.example` to `.env` if needed, select a local PostgreSQL password, then run:

```powershell
docker compose up -d db demo-app
```

Set the backend database URL to `postgresql+psycopg://devpilot:<URL-encoded-password>@127.0.0.1:5433/devpilot` and run `alembic upgrade head`. Keep Compose and backend passwords consistent.

For the bundled target `http://127.0.0.1:8001/health`, set `ALLOW_LOCAL_MONITORING=true` with `ENVIRONMENT=development`. Other private targets remain blocked. Recovery only runs the fixed `docker compose restart demo-app` action; it accepts no command or container input. Docker must run locally; never expose its socket publicly.

Remote monitoring requires `MONITOR_ALLOWED_HOSTS=api.your-domain.example` (replace with an endpoint you control). Exact hosts only, ports 80/443, no redirects. Register the final health URL.

## Frontend

In a second terminal:

```powershell
cd frontend
Copy-Item .env.example .env
npm ci
npm run dev
```

Open http://127.0.0.1:5173 and register. `VITE_API_URL` defaults to the local backend during development; use the same hostname as `FRONTEND_ORIGIN` for CORS.

## Optional provider connections

Generate a Fernet key privately using `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Put it in `INTEGRATION_ENCRYPTION_KEY` before connecting provider tokens through the authenticated interface. Keep the key stable and backed up separately. An absent key disables credential persistence with a safe error. Provider tokens must never be put in `VITE_*` variables.

## Restricted demo locally

Use a separate empty SQLite database for the demo, set `PUBLIC_DEMO=true` and `ALLOW_LOCAL_MONITORING=false`, migrate, then run:

```powershell
python -m app.seed_demo
```

The login page offers **Explore the public demo**. No public password is needed. Running the seed command again preserves the existing fictional dataset. It never deletes or resets user data. To inspect optional live behavior, configure an operator-owned exact `DEMO_LIVE_URL` and its hostname in `MONITOR_ALLOWED_HOSTS` before the first seed. Existing seeds are not changed automatically.

## Verification

```powershell
cd backend
pytest -q -p no:cacheprovider
```

Tests use an isolated in-memory SQLite database; the migration smoke test uses a temporary SQLite file. They do not access the developer database or live providers.

```powershell
cd frontend
$env:VITE_API_URL='https://your-backend.onrender.com'
npm run build
```

The production build requires an explicit API URL. The project-local `.cloud-venv` and `.tool-cache` directories are ignored tooling artifacts from readiness verification and are not required for normal development.


## Optional email notification development

Leave `EMAIL_NOTIFICATIONS_ENABLED=false` and all email credentials empty for ordinary local development and the public demo. The Settings notification section can display configuration availability without contacting an email provider. No extra package is required; the adapter uses existing HTTPX over HTTPS.

Before testing this feature, apply the additive `0004_notifications` migration to your own backed-up development database with `alembic upgrade head`. Implementation tests only migrate temporary files. To work without real email, run `pytest tests/test_notifications.py tests/test_migrations.py -q -p no:cacheprovider`; fixtures block real worker provider calls and mock the HTTP adapter.

For a separately authorized real integration check, configure a private environment with `PUBLIC_DEMO=false`, `EMAIL_NOTIFICATIONS_ENABLED=true`, `EMAIL_PROVIDER=resend`, private `RESEND_API_KEY`, a Resend-verified `EMAIL_FROM_ADDRESS`, and `NOTIFICATION_DASHBOARD_URL=http://127.0.0.1:5173` (HTTPS required in production). Optional `EMAIL_REPLY_TO` must be a plain address. Review the limits in [DEPLOYMENT.md](DEPLOYMENT.md) before enabling any delivery. Do not use a provider account or credentials for automated tests.

In Settings save preferences, add a recipient, request verification, and confirm the email link while signed in to the same DevPilot account. Links open Settings using a URL fragment. A test notification requires saved enabled preferences and a verified address. Unsubscribe links have an explicit confirmation page and do not need a signed-in session. See [NOTIFICATIONS.md](NOTIFICATIONS.md) for all endpoints, retry behavior and security constraints.
