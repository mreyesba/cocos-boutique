from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import CORS_ORIGINS
from database import Base, engine
# Imported so its model classes register on Base.metadata before create_all
# runs below — without this import, create_all would create zero tables.
import models  # noqa: F401
from mcp_server import mcp
from routes import auth, customers, health, oauth, orders, summary
from store import StoreError

# Automatically build database tables on startup
Base.metadata.create_all(bind=engine)

# MCP ASGI app: the MCP endpoint at /mcp plus its OAuth routes (/authorize,
# /token, /register, /revoke) and discovery documents under /.well-known/.
# Clients look for those at the origin root, so it's mounted at "/" below.
mcp_app = mcp.http_app(path="/mcp")

app = FastAPI(title="Coco’s boutique de disfraces API", lifespan=mcp_app.lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(StoreError)
def store_error(_: Request, exc: StoreError):
    """Business-rule errors from store.py: 400 invalid, 404 not found, 409 conflict."""
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(customers.router)
app.include_router(orders.router)
app.include_router(summary.router)
app.include_router(oauth.router)

# Must stay LAST: a root mount receives every path no route above matched,
# so anything registered after it would never be reached.
app.mount("/", mcp_app)
