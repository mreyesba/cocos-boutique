from sqlalchemy.exc import OperationalError

from database import get_db
from main import app


def test_liveness_is_ok(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_is_ok_when_database_answers(client):
    response = client.get("/api/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


class _BrokenSession:
    def execute(self, *args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def test_readiness_is_503_when_database_is_down(client):
    app.dependency_overrides[get_db] = lambda: _BrokenSession()

    response = client.get("/api/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unreachable"}


def test_liveness_does_not_touch_database(client):
    # Liveness must stay green during a DB outage, or the host would restart
    # a perfectly healthy process.
    app.dependency_overrides[get_db] = lambda: _BrokenSession()

    response = client.get("/api/health")

    assert response.status_code == 200
