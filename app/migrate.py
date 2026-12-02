"""Bring the database up to date. Runs at start-up, and can be run by hand:

    alembic upgrade head
"""
from pathlib import Path

from alembic import command
from alembic.config import Config

from .database import DATABASE_URL, engine

_ROOT = Path(__file__).resolve().parent.parent


def lock_down_tables(conn) -> int:
    """On PostgreSQL, switch on row level security for every table, with no policies.

    Hosts such as Supabase publish a web API straight onto the database, guarded only by a key that is
    not secret. With row level security on and no policies, that public key can read nothing. FarmLink
    itself connects as the database owner, which is not affected. Safe to repeat; also covers tables
    that later migrations add. Returns how many tables it touched.
    """
    if conn.dialect.name != "postgresql":
        return 0
    from sqlalchemy import text

    names = conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")).scalars().all()
    for name in names:
        conn.execute(text(f'ALTER TABLE public."{name}" ENABLE ROW LEVEL SECURITY'))
    return len(names)


def upgrade_to_head() -> None:
    # An in-memory database vanishes on exit and is only used by tests, which
    # build their own tables.
    if DATABASE_URL in ("sqlite://", "sqlite:///:memory:"):
        return
    cfg = Config(str(_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_ROOT / "migrations"))
    cfg.attributes["configure_logger"] = False
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        lock_down_tables(conn)
