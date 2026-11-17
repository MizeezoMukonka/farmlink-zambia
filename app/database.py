import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# SQLite is used for local development so you can start with no setup.
# For PostgreSQL set, for example:
#   DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/farmlink
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./farmlink.db")

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
