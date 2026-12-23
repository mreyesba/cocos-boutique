import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from database import Base, SessionLocal, get_db
from main import app

# Isolated testing engine, pointed at the postgres-test container
# (docker-compose.yml) — never the dev database.
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
if not TEST_DATABASE_URL:
    raise RuntimeError(
        "TEST_DATABASE_URL environment variable is required to run tests. "
        "Set it in .env at the repo root (see .env.example) and make sure "
        "the postgres-test container is running "
        "(docker compose up -d postgres-test)."
    )
test_engine = create_engine(TEST_DATABASE_URL)


# Create tables once for the whole test session
@pytest.fixture(scope="session", autouse=True)
def setup_database():
    connection = test_engine.connect()
    Base.metadata.create_all(bind=connection)
    connection.commit()

    yield connection

    Base.metadata.drop_all(bind=connection)
    connection.commit()
    connection.close()


# A clean database transaction per test, rolled back afterwards
@pytest.fixture
def db():
    connection = test_engine.connect()
    transaction = connection.begin()
    session = SessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


# A TestClient whose routes use the transactional test session above
@pytest.fixture
def client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


# --- accounts ------------------------------------------------------------------

OWNER_PASSWORD = "correct horse battery"


@pytest.fixture
def owner(db):
    import models
    from security import hash_password

    user = models.User(username="owner", display_name="Coco", password=hash_password(OWNER_PASSWORD))
    db.add(user)
    db.commit()
    return user


@pytest.fixture
def logged_in(client, owner):
    """The test client with the owner's session cookie."""
    response = client.post("/api/login", json={"username": "owner", "password": OWNER_PASSWORD})
    assert response.status_code == 200, response.text
    return client
