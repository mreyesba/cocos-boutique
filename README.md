# Cocos Boutique

React/Vite frontend, FastAPI backend, Postgres via Docker — same stack as mediplat.

## Prerequisites

* **Node.js** v18+ — https://nodejs.org/en/download
* **uv** — https://docs.astral.sh/uv/getting-started/installation/ (or `pip install uv`). uv fetches the right Python itself.
* **Docker** with Compose — https://docs.docker.com/desktop/

## Environment

```bash
cp .env.example .env
```

Fill in `POSTGRES_PASSWORD` / `POSTGRES_TEST_PASSWORD` (anything — local only) and put the same values into `DATABASE_URL` / `TEST_DATABASE_URL`. `.env` is gitignored — never commit it.

## Database

```bash
docker compose up -d
docker compose ps        # both containers should be "healthy"
```

Dev DB listens on `127.0.0.1:5434`, test DB on `127.0.0.1:5435` (not 5432/5433, so mediplat's containers can keep running alongside).

## Backend

```bash
cd backend/app
uv sync
uv run fastapi dev src/main.py
```

* API: http://localhost:8000 — docs at http://localhost:8000/docs
* Tests: `uv run pytest -q` (needs the `postgres-test` container)

### Health checks

| Endpoint | Touches DB | 200 | 503 |
|---|---|---|---|
| `GET /api/health` | no | process is up | — |
| `GET /api/health/ready` | yes (`SELECT 1`) | API + DB are up | DB unreachable |

Point the host's restart/liveness probe at `/api/health` (a DB outage shouldn't restart a healthy process) and uptime monitoring at `/api/health/ready`.

## Frontend

```bash
cd frontend
npm install
npm run dev              # http://localhost:5173
npm run test             # vitest browser mode (first time: npx playwright install chromium)
```

The home page shows a live backend/database status indicator.

## Conventions

* Call the API with relative paths (`/api/...`) through `apiFetch` in `src/api.ts` — it adds `credentials: 'include'`, and Vite's dev proxy forwards `/api` to the backend.
* Every route lives under `/api` so it works through the proxy.
