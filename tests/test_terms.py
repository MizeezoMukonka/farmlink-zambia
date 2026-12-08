"""Agreement to the Terms of Use and Privacy Policy is required and recorded."""

import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, inspect, select

from app.database import get_db
from app.main import app
from app.models import User
from app.routers.auth import CURRENT_TERMS_VERSION
from tests.conftest import PASSWORD


def body(**extra):
    return {"email": "t@x.zm", "password": PASSWORD, "name": "T", "role": "farmer", "location": "Kafue", **extra}


def user_row(email="t@x.zm"):
    db = next(app.dependency_overrides[get_db]())
    return db.scalar(select(User).where(User.email == email))


def test_sign_up_without_agreement_is_refused_and_creates_nothing(client):
    r = client.post("/auth/register", json=body())
    assert r.status_code == 422 and "Terms" in r.json()["detail"]
    assert user_row() is None


def test_saying_no_is_refused_too(client):
    assert client.post("/auth/register", json=body(accept_terms=False)).status_code == 422
    assert user_row() is None


def test_agreement_is_recorded_with_time_and_version(client):
    assert client.post("/auth/register", json=body(accept_terms=True)).status_code == 201
    u = user_row()
    assert u.terms_version == CURRENT_TERMS_VERSION
    assert abs(datetime.now(UTC) - u.terms_accepted_at) < timedelta(seconds=30)


def test_the_version_the_person_saw_is_kept(client):
    assert client.post("/auth/register", json=body(accept_terms=True, terms_version="2026-12-08")).status_code == 201
    assert user_row().terms_version == "2026-12-08"


def test_a_malformed_version_is_refused(client):
    for bad in ("latest", "2026", "x" * 50, "2026-12-08; DROP TABLE users"):
        assert client.post("/auth/register", json=body(accept_terms=True, terms_version=bad)).status_code == 422


def test_consent_details_are_never_shown_to_other_people(client, ):
    from tests.conftest import Actor

    a = Actor(client, "a@x.zm", "farmer", "A")
    b = Actor(client, "b@x.zm", "buyer", "B", buyer_type="trader")
    for url in (f"/profiles/{a.id}", "/auth/me"):
        text = b.get(url).text
        assert "terms_accepted_at" not in text and "terms_version" not in text


def test_migration_0008_adds_and_removes_the_columns(tmp_path):
    root = Path(__file__).resolve().parent.parent
    db = tmp_path / "m8.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db}"}
    run = lambda *a: subprocess.run([sys.executable, "-m", "alembic", *a], cwd=root, env=env, capture_output=True, text=True)  # noqa: E731
    up = run("upgrade", "head")
    assert up.returncode == 0, up.stderr
    cols = lambda: {c["name"] for c in inspect(create_engine(f"sqlite:///{db}")).get_columns("users")}  # noqa: E731
    assert {"terms_accepted_at", "terms_version"} <= cols()
    down = run("downgrade", "0007")
    assert down.returncode == 0, down.stderr
    assert not ({"terms_accepted_at", "terms_version"} & cols())
