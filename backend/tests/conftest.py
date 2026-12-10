import os

# Must be set before the app is imported (settings are read at import time).
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("SECRET_KEY", "test-secret-key-test-secret-key-0123456789")
os.environ.setdefault("DEMO_PASSWORD", "Demo@Pass123!")

import pytest
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.main import app
from app.seed import seed_demo_users, seed_reference_data

PASSWORD = "Demo@Pass123!"


@pytest.fixture(autouse=True)
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        seed_reference_data(session)
        seed_demo_users(session)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def sent(monkeypatch):
    """Captures messages that would be published to RabbitMQ."""
    messages = []
    monkeypatch.setattr("app.routers.auth.publish", lambda queue, payload: messages.append(payload) or True)
    return messages


@pytest.fixture
def client():
    return TestClient(app)


def login(client, email, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def login_as(client, email):
    r = login(client, email)
    assert r.status_code == 200, r.text
    return {"X-CSRF-Token": r.json()["csrf_token"]}
