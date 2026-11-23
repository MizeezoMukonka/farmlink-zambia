"""Migrations must build the same schema as the models and never harm existing data."""
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

ROOT = Path(__file__).resolve().parent.parent


def _upgrade(db_file: Path) -> None:
    import os

    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db_file}"}
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr


def test_fresh_database_matches_models(tmp_path):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.database import Base

    db = tmp_path / "fresh.db"
    _upgrade(db)
    engine = create_engine(f"sqlite:///{db}")
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == [], diff
    assert "profiles" in inspect(engine).get_table_names()


LEGACY_DDL = """
CREATE TABLE users (id INTEGER PRIMARY KEY, email VARCHAR(254) NOT NULL, hashed_password VARCHAR(255) NOT NULL,
  name VARCHAR(120) NOT NULL, role VARCHAR(20) NOT NULL, buyer_type VARCHAR(20), location VARCHAR(120) NOT NULL,
  created_at DATETIME NOT NULL);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE TABLE harvest_plans (id INTEGER PRIMARY KEY, farmer_id INTEGER NOT NULL REFERENCES users (id),
  crop VARCHAR(60) NOT NULL, quantity_kg INTEGER NOT NULL, expected_date DATE NOT NULL,
  asking_price_per_kg NUMERIC(10, 2) NOT NULL, location VARCHAR(120) NOT NULL, created_at DATETIME NOT NULL);
CREATE INDEX ix_harvest_plans_farmer_id ON harvest_plans (farmer_id);
CREATE INDEX ix_harvest_plans_crop ON harvest_plans (crop);
CREATE TABLE demand_listings (id INTEGER PRIMARY KEY, buyer_id INTEGER NOT NULL REFERENCES users (id),
  crop VARCHAR(60) NOT NULL, quantity_kg INTEGER NOT NULL, price_per_kg NUMERIC(10, 2) NOT NULL,
  needed_by DATE NOT NULL, location VARCHAR(120) NOT NULL, is_open BOOLEAN NOT NULL, created_at DATETIME NOT NULL);
CREATE INDEX ix_demand_listings_buyer_id ON demand_listings (buyer_id);
CREATE INDEX ix_demand_listings_crop ON demand_listings (crop);
CREATE TABLE offers (id INTEGER PRIMARY KEY, harvest_id INTEGER NOT NULL REFERENCES harvest_plans (id),
  demand_id INTEGER NOT NULL REFERENCES demand_listings (id), quantity_offered_kg INTEGER NOT NULL,
  quantity_confirmed_kg INTEGER NOT NULL, status VARCHAR(20) NOT NULL, created_at DATETIME NOT NULL,
  responded_at DATETIME);
CREATE INDEX ix_offers_harvest_id ON offers (harvest_id);
CREATE INDEX ix_offers_demand_id ON offers (demand_id);
"""


def test_existing_database_keeps_its_data(tmp_path):
    """A database made by the very first version of the app (no migrations, no later tables)."""
    db = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{db}")
    with engine.begin() as conn:
        for stmt in [x for x in LEGACY_DDL.split(";") if x.strip()]:
            conn.execute(text(stmt))
        conn.execute(
            text(
                "INSERT INTO users (id, email, hashed_password, name, role, location, created_at) "
                "VALUES (1, 'old@x.zm', 'h', 'Old Farmer', 'farmer', 'Chongwe', '2026-01-01 00:00:00')"
            )
        )
        for hid, crop in [(1, "tomatoes"), (2, "green maize"), (3, "dragon fruit")]:
            conn.execute(
                text(
                    "INSERT INTO harvest_plans (id, farmer_id, crop, quantity_kg, expected_date, asking_price_per_kg, "
                    "location, created_at) VALUES (:i, 1, :c, 100, '2026-12-30', 15, 'Chongwe', '2026-01-02 00:00:00')"
                ),
                {"i": hid, "c": crop},
            )
    _upgrade(db)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT name FROM users")).scalar() == "Old Farmer"
        rows = conn.execute(
            text("SELECT crop, quantity_kg, category, unit, currency, description, updated_at FROM harvest_plans ORDER BY id")
        ).all()
    assert [(r[0], r[1], r[2]) for r in rows] == [
        ("tomatoes", 100, "vegetables"), ("green maize", 100, "cereals_grains"), ("dragon fruit", 100, "other")
    ]
    assert all(r[3] == "kg" and r[4] == "ZMW" and r[5] == "" and r[6] is not None for r in rows)
    tables = inspect(engine).get_table_names()
    assert {"profiles", "locations", "produce_images"} <= set(tables)
    _upgrade(db)  # running it again changes nothing and does not fail


def test_enquiries_table_is_created_and_reversible(tmp_path):
    import os

    db = tmp_path / "enq.db"
    _upgrade(db)
    engine = create_engine(f"sqlite:///{db}")
    cols = {c["name"] for c in inspect(engine).get_columns("enquiries")}
    assert {"listing_id", "buyer_id", "quantity", "status", "response", "buyer_seen"} <= cols
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db}"}
    r = subprocess.run([sys.executable, "-m", "alembic", "downgrade", "0004"], cwd=ROOT, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "enquiries" not in inspect(create_engine(f"sqlite:///{db}")).get_table_names()
