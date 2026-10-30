# Local runbook

## Start
```powershell
cd D:\DevPilot
docker compose up -d --build db demo-app
```
Backend terminal:
```powershell
cd D:\DevPilot\backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Frontend terminal:
```powershell
cd D:\DevPilot\frontend
npm install
Copy-Item .env.example .env
npm run dev
```

## Demo
1. Register and sign in.
2. Create a project.
3. Add a service named `DevPilot Demo` with URL `http://127.0.0.1:8001/health`.
4. Run a manual check or wait for the monitor interval.
5. View logs and service health.
6. Use Recovery Center to restart the demo container (after intentionally stopping it with `docker compose stop demo-app`).
7. Confirm the next check returns healthy and the incident resolves.

## Stop
```powershell
docker compose down
```
Use `docker compose down -v` only if you intentionally want to delete the local PostgreSQL data volume.
