# DevPilot

A freelancer-focused application monitoring, incident investigation and controlled recovery workspace.

## Status
This repository is a runnable, production-oriented MVP foundation. Authentication, application/service management, HTTP monitoring, incident lifecycle, dashboard metrics, local demo recovery and audit events are implemented. GitHub/Vercel integrations and Vercel deployment history are implemented; external AI investigation remains an extension point.

## Stack
- Frontend: React, Vite, JavaScript, React Router, Recharts, Lucide
- Backend: FastAPI, SQLAlchemy 2, Pydantic, JWT authentication
- Database: PostgreSQL (Docker Compose); SQLite supported for quick local development
- Monitoring: lightweight asyncio polling worker
- Local recovery: allowlisted Docker Compose action for the bundled demo service only

## Quick start (Windows PowerShell)
1. Install Docker Desktop and ensure the engine is running.
2. Optionally copy the root `.env.example` to `.env` for Docker Compose settings; change the local PostgreSQL password before using it beyond your machine. Copy `backend/.env.example` to `backend/.env` and replace `SECRET_KEY` with a long random value.
3. Start PostgreSQL and the demo service:
   ```powershell
   docker compose up -d db demo-app
   ```
4. Backend:
   ```powershell
   cd backend
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   Copy-Item .env.example .env
   alembic upgrade head
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
5. Frontend (new terminal):
   ```powershell
   cd frontend
   npm install
   copy .env.example .env
   npm run dev
   ```
6. Open http://127.0.0.1:5173 and register an account.

Backend API docs: http://127.0.0.1:8000/docs

## SQLite alternative
If you want to run without Docker/PostgreSQL, set `DATABASE_URL=sqlite:///./devpilot.db` in `backend/.env`. The demo container recovery and logs still require Docker.

## Security notes
- Set a unique, long `SECRET_KEY`; never commit `.env`.
- JWT access tokens are used for this local MVP. For a public SaaS deployment, move to short-lived access tokens plus secure HttpOnly refresh cookies, rate limiting, email verification, password reset, CSRF protections where cookie auth is used, managed secrets and HTTPS.
- The local recovery API only restarts the named `devpilot-demo` Compose service. It does not accept shell commands or arbitrary container names.
- Never expose the local backend or Docker socket to the public internet.
- AI/provider credentials are not requested or stored in this MVP.
- Monitoring endpoints should be URLs you own or are authorized to monitor. Avoid internal/private IP targets; add strict egress/SSRF controls before public multi-tenant deployment.

## Project layout
See `docs/ARCHITECTURE.md`.

## Verification
```powershell
cd backend
pytest
```
Frontend:
```powershell
cd frontend
npm run build
```

## Roadmap
1. OAuth/provider integrations (GitHub, Vercel, Render, Supabase)
2. AI investigation adapters with evidence citations and redaction
3. Isolated patch generation and GitHub PR workflow
4. Remote recovery through scoped provider APIs / installed agents
5. Teams, billing, notifications, rate limits and SaaS deployment hardening
\n\n## Phase 3 — Deployment Intelligence\nSee [Phase 3 setup and matching behavior](docs/PHASE3-DEPLOYMENT-INTELLIGENCE.md). Apply migrations with `alembic upgrade head` before restarting the backend.\n