"""SQLite connection. All amounts in the database are integers in minor units."""

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from alembic import command
from alembic.config import Config
from fastapi import Depends, Request
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PATH = BACKEND_DIR / "janfinance.db"


class Base(DeclarativeBase):
    pass


def make_engine(url: str | None = None, **options) -> Engine:
    if url is None:
        url = f"sqlite:///{os.environ.get('JANFINANCE_DB', DEFAULT_PATH)}"
    engine = create_engine(url, connect_args={"check_same_thread": False}, **options)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        # SQLite does not enforce foreign keys without this.
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def upgrade_database(engine: Engine) -> None:
    """Applies pending Alembic migrations, creating the tables in a new database."""
    config = Config(BACKEND_DIR / "alembic.ini")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
