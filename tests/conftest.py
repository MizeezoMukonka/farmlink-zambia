import os

# Must be set before the app is imported so tests never touch a real database file.
os.environ["DATABASE_URL"] = "sqlite://"

from datetime import date, timedelta  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

PASSWORD = "correct-horse-1"


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    """Every test starts with empty sign-in and sign-up counters."""
    from app import throttle

    throttle.reset()
    yield
    throttle.reset()


@pytest.fixture(autouse=True)
def fast_password_hashing(monkeypatch):
    """Cheap Argon2 settings so tests run quickly. Production keeps the defaults."""
    from pwdlib import PasswordHash
    from pwdlib.hashers.argon2 import Argon2Hasher

    from app import security

    monkeypatch.setattr(
        security, "_password_hash", PasswordHash((Argon2Hasher(time_cost=1, memory_cost=8, parallelism=1),))
    )


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


class Actor:
    """A logged-in test user."""

    def __init__(self, client, email, role, name, buyer_type=None, location="Lusaka", **extra):
        body = {
            "email": email,
            "password": PASSWORD,
            "name": name,
            "role": role,
            "location": location,
            "accept_terms": True,
        }
        if buyer_type:
            body["buyer_type"] = buyer_type
        body.update(extra)
        r = client.post("/auth/register", json=body)
        assert r.status_code == 201, r.text
        self.client = client
        self.id = r.json()["id"]
        r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert r.status_code == 200, r.text
        self.headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    def get(self, url, **kw):
        return self.client.get(url, headers=self.headers, **kw)

    def post(self, url, json=None):
        return self.client.post(url, headers=self.headers, json=json)


@pytest.fixture()
def make_actor(client):
    return lambda *a, **kw: Actor(client, *a, **kw)


def future(days=5):
    return (date.today() + timedelta(days=days)).isoformat()


def harvest_body(crop="tomatoes", kg=500, price="18.00", days=5):
    return {
        "crop": crop,
        "quantity_kg": kg,
        "expected_date": future(days),
        "asking_price_per_kg": price,
        "location": "Chongwe",
    }


def demand_body(crop="tomatoes", kg=100, price="16.00", days=10):
    return {
        "crop": crop,
        "quantity_kg": kg,
        "price_per_kg": price,
        "needed_by": future(days),
        "location": "Lusaka",
    }
