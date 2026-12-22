from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import CORS_ORIGINS
from database import Base, engine
# Imported so its model classes register on Base.metadata before create_all
# runs below — without this import, create_all would create zero tables.
import models  # noqa: F401
from routes import health

# Automatically build database tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Cocos Boutique API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
