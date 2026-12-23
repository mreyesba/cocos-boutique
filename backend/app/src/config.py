import logging
import os
from dotenv import load_dotenv

# Every module that needs a config value imports it from here, so .env is
# guaranteed to be loaded before it's read, regardless of import order.
load_dotenv()

# Signs session and MCP tokens. Anyone with it can mint tokens: keep it out of git
# and use a different one per environment.
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY environment variable is required. "
        "Set it in .env at the repo root (see .env.example)."
    )

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL environment variable is required. "
        "Set it in .env at the repo root (see .env.example)."
    )

# Off by default — flip on locally to log every SQL statement SQLAlchemy runs.
DEBUG = os.getenv("DEBUG", "False").strip().lower() in ("1", "true", "yes")

# "development" locally, "production" on the deployed backend.
ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()
IS_PRODUCTION = ENVIRONMENT == "production"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("backend_logger")

# Comma-separated list of origins allowed to call this API with credentials.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

# Public URLs, used by the MCP server's OAuth flow: the backend hosts the OAuth
# endpoints and the MCP endpoint; the frontend hosts the sign-in page clients
# send the owner to. Both must be what a browser outside your machine sees.
BACKEND_PUBLIC_URL = os.getenv("BACKEND_PUBLIC_URL", "http://127.0.0.1:8000").rstrip("/")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")

# The business's time zone: decides what "today", "this week" and "this month"
# mean in the summary, whatever zone the server runs in. An IANA name, read by
# Postgres (so no tz database is needed in Python).
BUSINESS_TIMEZONE = os.getenv("BUSINESS_TIMEZONE", "America/Mexico_City").strip()
