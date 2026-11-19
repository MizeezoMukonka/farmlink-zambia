"""Bring the database up to date. Runs at start-up, and can be run by hand:

    alembic upgrade head
"""
from pathlib import Path

from alembic import command
from alembic.config import Config

from .database import DATABASE_URL, engine

_ROOT = Path(__file__).resolve().parent.parent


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
