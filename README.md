# ERP Portal – Role-Based Login System (Assignment 1)

FastAPI + React + PostgreSQL + RabbitMQ, fully containerised. **One command starts everything, including migrations and demo data.**

```bash
docker compose up --build
```

## Quick start (installs Docker for you)

One script per OS. It installs Docker + Docker Compose **only if they are missing** (an existing install is detected and left alone), makes sure the daemon is running, then builds and starts this project **and the sibling ERP project if it sits next to it** (`erp` + `erp2`).

| OS | Command |
|---|---|
| macOS / Ubuntu / Debian | `./scripts/setup.sh` |
| Windows 10/11 (PowerShell) | `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1` |

Options: `--only-this` / `-OnlyThis` (just this project) · `--install-only` / `-InstallOnly` (install Docker, start nothing). Safe to re-run any time.

What to expect: **macOS** uses Homebrew if present (else the official Docker Desktop installer; asks for your password and may show a one-time permission prompt) · **Ubuntu/Debian** adds Docker's official apt repo and installs Docker Engine + the Compose plugin (uses `sudo`; you're added to the `docker` group, which applies at next login) · **Windows** installs Docker Desktop via winget (or the official installer), asks for Administrator (UAC), and enables WSL 2 if needed, which requires one **restart**; then run the script again.

| Service | URL | Notes |
|---|---|---|
| **App (React)** | http://localhost:3200 | nginx serves the SPA and proxies `/api` to the backend |
| API docs (Swagger) | http://localhost:3200/docs | disabled when `APP_ENV=production` |
| pgAdmin | http://localhost:5050 | login `admin@example.com` / `admin`; server "ERP Postgres" is pre-registered, DB password `erp_dev_password` |
| RabbitMQ UI | http://localhost:15673 | `erp` / `erp_dev_password` |
| Mailpit (caught e-mails) | http://localhost:8025 | password-reset links land here |
| Postgres (host access) | `localhost:5440` | db/user `erp` |

Host ports were chosen to avoid common clashes; override any of them in `.env` (see `.env.example`).

## Demo accounts
All demo accounts share the password **`Demo@Pass123!`**.

| Role | E-mail pattern | Example |
|---|---|---|
| Admin | `admin@example.com` | – |
| Manager | `manager.<loc>.<team>@example.com` | `manager.in.epa@example.com` |
| User | `user.<loc>.<team>@example.com` | `user.eu.pri@example.com` |

`<loc>` ∈ `us, in, eu, au` and `<team>` ∈ `ar, epa, pri` – one manager and one user for **every** location × team combination (25 accounts). The login page has click-to-fill shortcuts.

**Themes:** light (*Warm Alabaster*) and dark (*Obsidian Nocturne*) – follows the OS, toggle in the header; tokens in `DESIGN.md`.

## What you can do
* **Sign in / out**, server-side session revocation, 5-strike lockout (15 min), rate-limited endpoints.
* **Forgot / reset password** – e-mail is queued on RabbitMQ and sent by a worker (view it in Mailpit).
* **Dashboard** – every role sees all of their own details (name, role, location, team, status, last sign-in, inherited permissions).
* **Role-based navigation** – nav items derive from permissions: *Users* (Admin: everyone, create/suspend/unlock; Manager: read-only, own location+team), *Audit log* (Admin).
* **My profile** – edit name, change password (other sessions are revoked).

## Do we need queues? (decision)
**Yes, narrowly.** RabbitMQ carries work that is slow or can fail independently of the request: **password-reset e-mail** (SMTP latency/outage must not slow or fail the API; retries with back-off, dead-letter parking in `email.failed`). The audit log is deliberately **not** queued – it is written in the same DB transaction as the state it describes (e.g. the failed-attempt counter) so it cannot be lost or reordered. The same broker is the natural home for Assignment 2's large Excel imports.

## Project layout
```
backend/   FastAPI app (app/), Alembic migration, pytest suite (tests/), worker (app/worker.py)
frontend/  React + TypeScript (Vite), nginx.conf
docker/    pgAdmin server definition
docs/      DATABASE.md · API.md · ARCHITECTURE.md · SECURITY.md · TEST_SCENARIOS.md
```

## Environment configuration
Everything has a working dev default; copy `.env.example` → `.env` to override.

| Variable | Default | Meaning |
|---|---|---|
| `APP_ENV` | `development` | `production` hides `/docs` and **refuses to boot with the default `SECRET_KEY`** |
| `SECRET_KEY` | dev value | JWT signing key (≥32 chars). Generate: `openssl rand -hex 32` |
| `COOKIE_SECURE` | `false` | set `true` behind HTTPS |
| `ACCESS_TOKEN_MINUTES` | `30` | session lifetime |
| `MAX_FAILED_ATTEMPTS` / `LOCKOUT_MINUTES` | `5` / `15` | lockout policy |
| `LOGIN_RATE_LIMIT`, `FORGOT_RATE_LIMIT`, `DEFAULT_RATE_LIMIT` | `10/minute`, `5/minute`, `200/minute` | per-IP limits |
| `POSTGRES_*`, `RABBITMQ_*` | see `.env.example` | credentials for the containers |
| `SEED_DEMO_DATA` | `true` | create the 25 demo users (reference data is always seeded) |

## Tests
```bash
docker compose --profile test run --rm backend-tests      # 20 tests, in-memory DB
```
Covers login/lockout/timing-uniform errors, CSRF, revoked-token replay, deactivation kicking active sessions, reset-token single use, RBAC scoping, SQL-injection/wildcard search, password policy.

## Local development without Docker for the app
```bash
docker compose up -d db rabbitmq mailpit
cd backend && pip install -r requirements-dev.txt
DATABASE_URL=postgresql+psycopg://erp:erp_dev_password@localhost:5440/erp alembic upgrade head
DATABASE_URL=... python -m app.seed && DATABASE_URL=... uvicorn app.main:app --reload --port 8100
cd ../frontend && npm install && npm run dev        # http://localhost:5173, proxies /api -> :8100
```

## Extending
New **role / location / team** = an `INSERT` (or an entry in `backend/app/seed.py`): they are rows, not enums, and the UI reads them from `/api/meta/*`. A new role's permissions are rows in `role_permissions`; nav and guards key off permission codes, so no frontend change is needed.

## Assumptions
* Login is by e-mail (unique, stored lower-case); one location and one team per user.
* "Admin" may manage all users; "Manager" can see (not edit) users sharing their location **and** team.
* Account lock is temporary and also clearable by an admin or by a password reset.
* Lock/inactive state is only disclosed *after* a correct password, to avoid account enumeration.
* Assignment 2 (patient data + encryption) is intentionally not started; the schema, permission model and queue are ready for it.
