import logging
import os
from dotenv import load_dotenv

# Every module that needs a config value imports it from here, so .env is
# guaranteed to be loaded before it's read, regardless of import order.
load_dotenv()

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
