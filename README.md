# Coco’s boutique de disfraces

React/Vite frontend, FastAPI backend, Postgres via Docker — same stack as mediplat.

## Prerequisites

* **Node.js** v18+ — https://nodejs.org/en/download
* **uv** — https://docs.astral.sh/uv/getting-started/installation/ (or `pip install uv`). uv fetches the right Python itself.
* **Docker** with Compose — https://docs.docker.com/desktop/

## Environment

```bash
cp .env.example .env
```

Fill in `SECRET_KEY` (see the command in `.env.example`) and `POSTGRES_PASSWORD` / `POSTGRES_TEST_PASSWORD` (anything — local only), and put the same values into `DATABASE_URL` / `TEST_DATABASE_URL`. `.env` is gitignored — never commit it.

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

### Accounts

There's no sign-up page. Create the owner's login (or reset a password) with:

```bash
uv run python src/create_user.py <username> "<display name>"
```

It asks for the password (10+ characters) without echoing it. Run it again for an existing username to **reset a forgotten password**; there's no email recovery. Sessions already open stay valid until their 12-hour cookie expires.

To manage an account in production, override `DATABASE_URL` for that one command instead of editing `.env` (environment variables win over `.env`):

```bash
DATABASE_URL='postgresql+psycopg://<production connection string>' uv run python src/create_user.py <username>
```

### API

All under `/api`, documented at `/docs`. Every data route needs a session (cookie from `POST /api/login`).

| | |
|---|---|
| `POST /api/login`, `POST /api/logout`, `GET /api/me` | session |
| `GET/POST /api/customers`, `GET/PATCH/DELETE /api/customers/{id}` | customers; `GET /{id}` includes all their orders and what they owe |
| `GET/POST /api/orders`, `GET/PATCH/DELETE /api/orders/{id}` | orders; filters: `status` (repeatable), `customer_id`, `due_before`, `q` |
| `POST /api/orders/{id}/payments`, `DELETE /api/orders/{id}/payments/{payment_id}` | payments |
| `GET /api/orders/months` | months that have orders, with count and value (`before` to skip recent ones); list one with `ordered_from` / `ordered_before` on `GET /api/orders` |
| `GET /api/summary` | the Resumen page: open orders due this week and next, this month's money collected, sales booked and deliveries vs. last month, and the same by month for this year |

Each order has a **folio**, the number customers see: 8 random characters without 0/O or 1/I/L, shown as `QN7W-P6NK`. It doesn't reveal how many orders there are or let one be guessed from another; the integer `id` stays the internal key. Searching orders (`q`) matches it, typed with or without the dash.

Rules live in `src/store.py`, shared by the API and the MCP server: an order is one item; its balance is total minus payments (never stored); payments can't exceed the balance; cancelled orders take no payments; a customer with orders can't be deleted.

Money counts in the month it was **paid** (collected), sales in the month the order was **taken** (booked), deliveries when the order was **handed over** (`delivered_at`, set when its status becomes delivered). "This month" and "this week" (Monday to Sunday) follow `BUSINESS_TIMEZONE` (default `America/Mexico_City`), whatever zone the server runs in.

### MCP server

`/mcp` (streamable HTTP), behind OAuth. Add `http://127.0.0.1:8000/mcp` to an MCP client; it opens the frontend's `/oauth2.0/mcp` page to sign in. Tools: `search_customers`, `get_customer`, `create_customer`, `list_orders`, `orders_overview`, `sales_summary`, `get_order`, `get_order_by_folio`, `create_order`, `set_order_status`, `record_payment`.

Deployed, set `BACKEND_PUBLIC_URL` and `FRONTEND_URL` to the public URLs. OAuth clients and refresh tokens live in memory: a restart signs MCP clients out (access tokens last an hour), and it needs a single backend process.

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

The UI is in Spanish. The login page shows a live backend/database status indicator.

## Conventions

* Call the API with relative paths (`/api/...`) through `apiFetch` in `src/api.ts` — it adds `credentials: 'include'`, and Vite's dev proxy forwards `/api` to the backend.
* Every route lives under `/api` so it works through the proxy.
* **Sessions:** login sets a signed JWT in an **httpOnly** cookie, so JavaScript (and any XSS) can't read it. The frontend learns who's signed in from `GET /api/me`. MCP clients get separate Bearer tokens bound to the `/mcp` URL; neither kind works in the other's place.
* **Money:** amounts are `Numeric(10, 2)` in the database and `Decimal` in Python, never floats. The API returns them as JSON numbers of pesos.
* **Inspecting data:** connect any Postgres client (`psql`, TablePlus, the VS Code *PostgreSQL* extension) to `127.0.0.1:5434` with the credentials from `.env`.
