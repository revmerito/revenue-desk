# Revenue Desk

Revenue management for independent hotels. React + TypeScript frontend, FastAPI backend.
No sample data: every number comes from the hotel's channel manager (STAAH) or from settings the hotel enters.
Screens whose data source is not built yet say so instead of showing invented numbers. Plan: [ROADMAP.md](ROADMAP.md).

## Run locally

```bash
# backend  (http://127.0.0.1:8000, docs at /docs)
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # Linux/Mac: .venv/bin/pip
.venv/Scripts/python -m app.cli create-admin --org "Your group" --name "Your name" --email you@example.com
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
.venv/Scripts/python -m app.worker                 # scheduled STAAH sync (separate terminal)

# frontend (http://localhost:5173, proxies /api to the backend)
cd frontend
npm install
npm run dev
```

Then: **All hotels → Add a hotel** (with its STAAH Max ID) → **Hotel settings → Data sources** → connect STAAH → **Sync now** → **Pull booking history** (12–24 months, for same-time-last-year).

Tests: `cd backend && .venv/Scripts/python -m pytest -q`

## STAAH connection (read only)

| Mode | What | When |
|---|---|---|
| Partner API | STAAH's Third Party Partner API: client ID + secret, server IP on STAAH's allow-list | Production, once STAAH enables it. Endpoint URLs go in `RD_STAAH_PARTNER_*`. |
| Pasted session | `Authorization` (+ `propid`, `propertyAuthKey`) headers copied from a logged-in STAAH Max browser session | Interim web path: paste one superadmin/group session under **All hotels → Connect STAAH**; each hotel adds its own propid. Dies when the session expires — paste a fresh one. |

**The in-app email/password STAAH login cannot work and has been removed.** STAAH's web login
requires a Google reCAPTCHA token bound to STAAH's own domain, so a login driven from Revenue
Desk's server is always rejected. A person logs in on STAAH's own site and pastes the session;
Revenue Desk never sends a STAAH username, password or captcha anywhere.

Revenue Desk never writes to STAAH. Booking guest names, phones, emails and cards are not stored.
If the web-app answers change shape, `python -m app.cli probe --hotel 1` saves their structure (text values hidden) to fix the parsers in `app/staah/web.py`.

## Configuration (backend env vars, or `backend/.env`)

| Var | Default | Notes |
|---|---|---|
| `RD_DATABASE_URL` | `sqlite:///./revenue_desk.db` | Production: `postgresql+psycopg://...`, then `alembic upgrade head` |
| `RD_AUTO_CREATE_TABLES` | `true` | Set `false` when using Alembic migrations |
| `RD_JWT_SECRET` | dev value | **Set a long random secret in production** |
| `RD_SECRET_KEY` | derived from JWT secret | Fernet key for stored channel-manager credentials |
| `RD_CORS_ORIGINS` | `http://localhost:5173,...` | Comma separated |
| `RD_ALLOW_SIGNUP` | `false` | Internal tool: admins create accounts |
| `RD_STAAH_PARTNER_BASE`, `_TOKEN_PATH`, `_ARI_PATH`, `_BOOKINGS_PATH` | empty | From STAAH's Partner API page once enabled |
| `RD_STAAH_PAUSE` | `0.6` | Seconds between STAAH calls |
| `RD_STAAH_ARI_DAYS` | `120` | Nights of rates/inventory read ahead |

## Structure

```
backend/app
  staah/base.py       shapes every STAAH client returns + tolerant parsers
  staah/web.py        web-app endpoints with a pasted session (tests)
  staah/partner.py    Third Party Partner API (production)
  staah/sync.py       setup, rates & inventory, bookings, history, nightly snapshot
  analytics.py        Today, calendar, night detail, pace, channel mix, portfolio — from synced data
  reports.py          flash, pickup, cancellations as structured documents (rendered + CSV)
  routers/            auth + team, hotels + screens, settings + data sources
  cli.py worker.py    admin commands, scheduled sync
  migrations/         Alembic
frontend/src
  pages/              Portfolio, Today, Calendar, Pace, Channels, Reports, Hotel settings (7 tabs), Team
                      Leak, Compset, Group, Reputation, OTA content: "not live yet" until their phase
```

## Roles

| Role | Hotels | Change settings | Team |
|---|---|---|---|
| Admin | all | yes | yes |
| Revenue manager | all | yes | no |
| General manager | assigned | no | no |
| Owner | assigned | no | no |
| Front office | assigned | no | no |
