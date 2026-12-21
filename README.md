# Revenue Desk

Revenue management SaaS for independent hotels. React + TypeScript frontend, FastAPI backend.
Built from the MVP in `../revenue-desk-demo/` — same screens, same numbers (the Python engine reproduces the MVP's sample data exactly).

## Run locally

```bash
# backend  (http://127.0.0.1:8000, docs at /docs)
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # Linux/Mac: .venv/bin/pip
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# frontend (http://localhost:5173, proxies /api to the backend)
cd frontend
npm install
npm run dev
```

Demo logins (seeded on first start):
- `demo@revenuedesk.app` / `demo1234` — admin / revenue manager, all hotels
- `owner@revenuedesk.app` / `demo1234` — owner, Hotel Aravali Grand only, cannot change prices

Tests: `cd backend && .venv/Scripts/python -m pytest -q`

## Configuration (backend env vars, or `backend/.env`)

| Var | Default | Notes |
|---|---|---|
| `RD_DATABASE_URL` | `sqlite:///./revenue_desk.db` | Use Postgres in production, e.g. `postgresql+psycopg://...` |
| `RD_JWT_SECRET` | dev value | **Set a long random secret in production** |
| `RD_CORS_ORIGINS` | `http://localhost:5173,...` | Comma separated |
| `RD_BUSINESS_DATE` | `2026-11-17` | The sample-data engine is anchored to this date |
| `RD_SEED_DEMO` | `true` | Creates the demo org and users on startup |

## Structure

```
backend/app
  engine/core.py      per-hotel model: demand, compset, recommendations, history, leaks
  engine/views.py     one payload per screen
  engine/reports.py   8 reports as structured documents (rendered + CSV export)
  hotel_templates.py  the 3 MVP properties, used as templates for new hotels
  models.py           orgs, users, hotels, rate overrides, restrictions, rate log, reviews, OTA tasks
  routers/            auth + team, hotels + all screen/action endpoints
frontend/src
  components/         Shell (nav, hotel switcher), DayDrawer, Charts, ReportView
  pages/              Portfolio, Today, Leak, Calendar, Pace, Compset, Channels, Group,
                      Reports, Reputation, OTA content, Roadmap, Team, Hotel settings
```

## Roles

| Role | Hotels | Change prices | Reply to reviews | Team / settings |
|---|---|---|---|---|
| Admin | all | yes | yes | yes |
| Revenue manager | all | yes | yes | settings |
| General manager | assigned | yes | yes | no |
| Owner | assigned | no | no | no |
| Front office | assigned | no | yes | no |

## Not built yet (needs external services)

PMS / channel manager / rate shop integrations (numbers are still generated sample data),
email or WhatsApp delivery of scheduled reports, password reset emails, billing.
