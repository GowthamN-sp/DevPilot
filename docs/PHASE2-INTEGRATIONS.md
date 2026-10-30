# DevPilot Phase 2 — GitHub, Vercel and Render integrations

## What this patch adds

- Connect a GitHub account with a fine-grained personal access token and list repositories the token can read.
- Connect Vercel and list projects available to the supplied access token.
- Connect Render and list services available to the supplied API key.
- Encrypt provider credentials with Fernet before saving them in the existing database.
- Import a selected provider resource into an existing DevPilot project by supplying its public deployed URL.
- Register imported URLs as normal DevPilot services so the existing monitor, health history, incidents and dashboard work with them.
- Record provider connect, disconnect and resource import actions in the audit log.
- Keep provider UI and every main workspace page in separate React files.

## What it does not do yet

- This first integration release uses personal access tokens/API keys, not OAuth login flows.
- GitHub repository metadata does not tell DevPilot where the app is deployed. Enter the actual deployed website/API URL.
- Vercel may return project aliases; if it does not, enter the production URL yourself.
- Render returns a monitor URL for supported web services. Private services and background workers do not necessarily have a public HTTP endpoint.
- This imports URLs for HTTP monitoring. It does not deploy code, fetch private source files, tail provider logs, or perform production recovery.
- Monitoring accepts public HTTP/HTTPS URLs only, apart from the bundled local demo endpoint. Redirects are not followed.
- Before offering this as a public multi-tenant service, add OAuth state/CSRF protection, strict DNS pinning/rebinding protection, per-user rate limits, credential rotation, and a security review.

## Token permissions

- **GitHub:** a fine-grained token with repository **Metadata: read-only** is sufficient for listing repositories. Use only repositories the token is authorized to read.
- **Vercel:** create an access token with read access to the projects you want DevPilot to list.
- **Render:** create an API key from Render account settings. Render currently documents API keys as workspace-scoped; treat the key as a secret and revoke it if exposed.

## Apply the patch on Windows PowerShell

1. Extract the ZIP somewhere temporary, such as `D:\Downloads\DevPilot-Phase2-Patch`.
2. Open PowerShell in the extracted `DevPilot-Phase2-Patch` folder.
3. Run:

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass -Force
   .\apply-devpilot-phase2.ps1 -ProjectPath "D:\Projects\DevPilot"
   ```

4. The script creates a timestamped backup beside your project before copying the patch. It leaves `.env`, `.venv`, `node_modules`, `.git`, and your local database out of the patch copy. The backup excludes `.env` files but includes the local SQLite database if present. Your Docker PostgreSQL named volume is not changed by this patch.

## Configure credential encryption

Open your existing `D:\Projects\DevPilot\backend\.env` file. Do not replace its current database URL, JWT secret or other settings. Add one new line:

```env
INTEGRATION_ENCRYPTION_KEY=PASTE_A_NEW_FERNET_KEY_HERE
```

Generate a key from the backend environment after installing requirements:

```powershell
cd D:\Projects\DevPilot\backend
if (Test-Path "..\.venv\Scripts\Activate.ps1") {
    & "..\.venv\Scripts\Activate.ps1"
} elseif (Test-Path ".\.venv\Scripts\Activate.ps1") {
    & ".\.venv\Scripts\Activate.ps1"
} else {
    python -m venv ..\.venv
    & "..\.venv\Scripts\Activate.ps1"
}
pip install -r requirements.txt
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
notepad .env
```

Copy the generated key into `.env`. Keep it private and back it up securely. If this key is lost, saved provider credentials cannot be decrypted. Never commit `.env` or paste provider tokens into chat.

## Run database migration and app

Backend terminal:

```powershell
cd D:\Projects\DevPilot\backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend terminal:

```powershell
cd D:\Projects\DevPilot\frontend
npm install
npm run build
npm run dev
```

Open the local DevPilot frontend, sign in, open **Integrations**, connect a provider, browse its resources, select one, choose an existing DevPilot project, and enter the public application URL to import it.

## Frontend structure

```text
frontend/src/
├── App.jsx                         # shared auth, workspace state and layout
├── api.js
├── components/
│   └── common/
│       ├── EmptyState.jsx
│       ├── IncidentList.jsx
│       ├── MetricCard.jsx
│       └── ServiceTable.jsx
└── features/
    ├── integrations/
    │   ├── IntegrationsPage.jsx
    │   ├── ProviderCard.jsx
    │   ├── ResourceImportModal.jsx
    │   ├── integrationService.js
    │   └── integrations.css
    └── pages/
        ├── AIInvestigationPage.jsx
        ├── ApplicationsPage.jsx
        ├── AuditLogPage.jsx
        ├── DeploymentsPage.jsx
        ├── IncidentsPage.jsx
        ├── LogsPage.jsx
        ├── MonitoringPage.jsx
        ├── OverviewPage.jsx
        ├── RecoveryPage.jsx
        ├── ServiceMapPage.jsx
        ├── SettingsPage.jsx
        └── StatusPage.jsx
```

`App.jsx` still coordinates shared application state and the common modals. Page markup and reusable UI have been moved into separate, readable files.
