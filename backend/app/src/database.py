from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from config import DATABASE_URL, DEBUG

# pool_pre_ping drops dead pooled connections (e.g. after Postgres restarts or
# a hosted DB idles them out) instead of failing the next request with them.
engine = create_engine(DATABASE_URL, echo=DEBUG, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


# Dependency provider injected into API routes
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
