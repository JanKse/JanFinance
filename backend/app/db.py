"""SQLite connection. All amounts in the database are integers in minor units."""

import os
from collections.abc import Iterator
from pathlib import Path

from fastapi import HTTPException, Request
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "janfinance.db"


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


def get_or_404[T](session: Session, model: type[T], id: int, message: str) -> T:
    row = session.get(model, id)
    if row is None:
        raise HTTPException(404, message)
    return row
