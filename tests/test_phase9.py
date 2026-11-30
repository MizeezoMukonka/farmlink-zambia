"""Phase 9: password reset by email, and email notifications about enquiries."""

import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from app import mailer, throttle
from app.database import get_db
from app.main import app
from app.models import PasswordReset
from tests.conftest import PASSWORD
from tests.test_enquiries import ask as enquire
from tests.test_marketplace import buyer, create, farmer, other_farmer, upload_dir  # noqa: F401

NEW = "a-better-pass-77"


@pytest.fixture(autouse=True)
def empty_outbox(monkeypatch):
    monkeypatch.delenv("FARMLINK_SMTP_HOST", raising=False)
    mailer.outbox.clear()
    yield
    mailer.outbox.clear()


def forgot(client, email):
    return client.post("/auth/forgot", json={"email": email})


def token_from_mail(index=-1):
    return re.search(r"token=([\w-]+)", mailer.outbox[index]["body"]).group(1)


def reset(client, token, password=NEW):
    return client.post("/auth/reset", json={"token": token, "new_password": password})


def login(client, email, password):
    return client.post("/auth/login", data={"username": email, "password": password})


# --- forgot password ----------------------------------------------------------------------------


def test_forgot_sends_one_link_to_the_account_email(client, farmer):
    r = forgot(client, "f@x.zm")
    assert r.status_code == 202
    assert len(mailer.outbox) == 1
    mail = mailer.outbox[0]
    assert mail["to"] == "f@x.zm" and "/reset?token=" in mail["body"]


def test_forgot_answers_the_same_for_unknown_emails(client, farmer):
    known, unknown = forgot(client, "f@x.zm"), forgot(client, "nobody@x.zm")
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert len(mailer.outbox) == 1  # only the real account got mail


def test_forgot_is_limited_per_address_but_never_says_so(client, farmer):
    for _ in range(throttle.RESET_PER_EMAIL + 3):
        assert forgot(client, "f@x.zm").status_code == 202
    assert len(mailer.outbox) == throttle.RESET_PER_EMAIL


def test_forgot_is_limited_per_visitor(client, farmer):
    codes = [forgot(client, f"x{i}@x.zm").status_code for i in range(throttle.RESET_PER_VISITOR + 2)]
    assert codes[: throttle.RESET_PER_VISITOR] == [202] * throttle.RESET_PER_VISITOR
    assert codes[-1] == 429


def test_the_secret_is_stored_only_as_a_hash(client, farmer):
    forgot(client, "f@x.zm")
    token = token_from_mail()
    db = next(app.dependency_overrides[get_db]())
    row = db.scalar(select(PasswordReset))
    assert token not in (row.token_hash, str(row.id)) and len(row.token_hash) == 64


# --- using the link -----------------------------------------------------------------------------


def test_reset_sets_a_new_password_and_signs_in(client, farmer):
    forgot(client, "f@x.zm")
    r = reset(client, token_from_mail())
    assert r.status_code == 200
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code == 200
    assert login(client, "f@x.zm", NEW).status_code == 200
    assert login(client, "f@x.zm", PASSWORD).status_code == 401


def test_a_link_works_only_once(client, farmer):
    forgot(client, "f@x.zm")
    token = token_from_mail()
    assert reset(client, token).status_code == 200
    second = reset(client, token, "yet-another-pass-5")
    assert second.status_code == 400
    assert login(client, "f@x.zm", NEW).status_code == 200


def test_an_expired_link_is_refused(client, farmer):
    forgot(client, "f@x.zm")
    db = next(app.dependency_overrides[get_db]())
    row = db.scalar(select(PasswordReset))
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    assert reset(client, token_from_mail()).status_code == 400
    assert login(client, "f@x.zm", PASSWORD).status_code == 200


def test_a_wrong_or_made_up_link_is_refused(client, farmer):
    assert reset(client, "x" * 43).status_code == 400
    assert reset(client, "short").status_code == 422


def test_a_new_link_cancels_nothing_but_using_one_kills_the_others(client, farmer):
    forgot(client, "f@x.zm")
    forgot(client, "f@x.zm")
    first, second = token_from_mail(0), token_from_mail(1)
    assert reset(client, second).status_code == 200
    assert reset(client, first, "third-pass-word-3").status_code == 400


def test_reset_signs_out_every_other_device(client, farmer):
    old_headers = farmer.headers
    import time

    time.sleep(0.01)
    forgot(client, "f@x.zm")
    assert reset(client, token_from_mail()).status_code == 200
    assert client.get("/auth/me", headers=old_headers).status_code == 401


def test_reset_enforces_password_strength(client, farmer):
    forgot(client, "f@x.zm")
    token = token_from_mail()
    assert reset(client, token, "password").status_code == 422
    assert reset(client, token, "aaaaaaaa").status_code == 422
    assert reset(client, token).status_code == 200  # the failed tries did not use up the link


def test_guessing_links_is_limited(client, farmer):
    codes = [reset(client, f"{i:02d}" + "z" * 40).status_code for i in range(throttle.LOGIN_PER_ACCOUNT + 2)]
    assert codes[-1] == 429


def test_a_link_belongs_to_its_own_account(client, farmer, buyer):
    forgot(client, "b@x.zm")
    assert reset(client, token_from_mail()).status_code == 200
    assert login(client, "f@x.zm", PASSWORD).status_code == 200  # the farmer is untouched


# --- notifications ------------------------------------------------------------------------------


def subjects():
    return [(m["to"], m["subject"]) for m in mailer.outbox]


def test_the_whole_enquiry_conversation_sends_the_right_emails(client, farmer, buyer):
    h = create(farmer, kg=500)
    e = enquire(buyer, h["id"], 100).json()
    assert subjects() == [("f@x.zm", "New enquiry on FarmLink")]
    assert farmer.post(f"/enquiries/{e['id']}/respond", json={"action": "accept", "note": "ok"}).status_code == 200
    assert subjects()[-1] == ("b@x.zm", "Your enquiry was accepted")
    assert farmer.post(f"/enquiries/{e['id']}/complete").status_code == 200
    assert subjects()[-1] == ("b@x.zm", "Sale marked as completed")


def test_declining_and_cancelling_notify_the_other_side(client, farmer, buyer):
    h = create(farmer, kg=500)
    e1 = enquire(buyer, h["id"], 50).json()
    farmer.post(f"/enquiries/{e1['id']}/respond", json={"action": "reject", "note": "sorry"})
    assert subjects()[-1] == ("b@x.zm", "Your enquiry was declined")
    e2 = enquire(buyer, h["id"], 50).json()
    buyer.post(f"/enquiries/{e2['id']}/cancel")
    assert subjects()[-1] == ("f@x.zm", "An enquiry was cancelled")
    e3 = enquire(buyer, h["id"], 50).json()
    farmer.post(f"/enquiries/{e3['id']}/respond", json={"action": "accept", "note": ""})
    farmer.post(f"/enquiries/{e3['id']}/cancel")
    assert subjects()[-1] == ("b@x.zm", "An accepted enquiry was cancelled")


def test_emails_never_contain_contact_details_or_private_places(client, farmer, buyer):
    farmer.client.put("/locations/me", headers=farmer.headers, json={"province": "Lusaka", "district": "Chongwe", "latitude": -15.33017, "longitude": 28.68013})
    h = create(farmer, kg=500)
    e = enquire(buyer, h["id"], 100, message="call me on 0977123456").json()
    farmer.post(f"/enquiries/{e['id']}/respond", json={"action": "accept", "note": "ring 0966000111"})
    text = " ".join(m["body"] + m["subject"] for m in mailer.outbox)
    assert "0977123456" not in text and "0966000111" not in text  # messages stay inside the app
    assert "b@x.zm" not in text and "f@x.zm" not in text.replace("to", "")  # no one's email goes to the other side
    assert "-15.33" not in text and "28.68" not in text


def test_people_can_switch_notifications_off_and_on(client, farmer, buyer):
    assert farmer.get("/auth/me").json()["email_notifications"] is True
    r = client.put("/auth/notifications", headers=farmer.headers, json={"enabled": False})
    assert r.status_code == 200 and r.json()["email_notifications"] is False
    h = create(farmer, kg=500)
    enquire(buyer, h["id"], 100)
    assert mailer.outbox == []
    client.put("/auth/notifications", headers=farmer.headers, json={"enabled": True})
    enquire(buyer, create(farmer, crop="maize", kg=500)["id"], 100)
    assert len(mailer.outbox) == 1


def test_a_broken_mail_server_never_breaks_the_request(client, farmer, buyer, monkeypatch):
    monkeypatch.setattr(mailer, "send", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("smtp down")))
    h = create(farmer, kg=500)
    assert enquire(buyer, h["id"], 100).status_code == 201


def test_with_a_smtp_host_mail_goes_out_in_the_background(client, farmer, monkeypatch):
    sent = []
    monkeypatch.setenv("FARMLINK_SMTP_HOST", "smtp.test")
    monkeypatch.setattr(mailer, "_deliver", lambda msg, host: sent.append((host, msg["To"], msg["Subject"])))
    forgot(client, "f@x.zm")
    import time

    for _ in range(50):
        if sent:
            break
        time.sleep(0.02)
    assert sent == [("smtp.test", "f@x.zm", "Reset your FarmLink password")]
    assert mailer.outbox == []


# --- migration 0007 -----------------------------------------------------------------------------


def test_migration_0007_adds_the_table_and_column_and_reverses(tmp_path):
    import os
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    db = tmp_path / "m7.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db}"}
    up = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=root, env=env, capture_output=True, text=True)
    assert up.returncode == 0, up.stderr
    eng = create_engine(f"sqlite:///{db}")
    assert "password_resets" in inspect(eng).get_table_names()
    assert "email_notifications" in {c["name"] for c in inspect(eng).get_columns("users")}
    down = subprocess.run([sys.executable, "-m", "alembic", "downgrade", "0006"], cwd=root, env=env, capture_output=True, text=True)
    assert down.returncode == 0, down.stderr
    eng2 = create_engine(f"sqlite:///{db}")
    assert "password_resets" not in inspect(eng2).get_table_names()
    assert "email_notifications" not in {c["name"] for c in inspect(eng2).get_columns("users")}
