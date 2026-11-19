"""Migrations must build the same schema as the models and never harm existing data."""
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

ROOT = Path(__file__).resolve().parent.parent
LEGACY_TABLES = ["users", "harvest_plans", "demand_listings", "offers"]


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


def test_existing_database_keeps_its_data(tmp_path):
    """A database made by the pre-migration app (no profiles, no version table)."""
    from app.database import Base

    db = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{db}")
    legacy = [t for n, t in Base.metadata.tables.items() if n in LEGACY_TABLES]
    Base.metadata.create_all(engine, tables=legacy)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO users (email, hashed_password, name, role, location, created_at) "
                "VALUES ('old@x.zm', 'h', 'Old Farmer', 'farmer', 'Chongwe', '2026-01-01 00:00:00')"
            )
        )
    _upgrade(db)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT name FROM users")).scalar() == "Old Farmer"
    assert "profiles" in inspect(engine).get_table_names()
    _upgrade(db)  # running it again changes nothing and does not fail
