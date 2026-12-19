"""SQLite connection. All amounts in the database are integers in minor units."""

import os
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated

from alembic import command
from alembic.config import Config
from fastapi import Depends, Request
from sqlalchemy import Connection, event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PATH = BACKEND_DIR / "janfinance.db"


class Base(DeclarativeBase):
    pass


def make_engine(url: str | None = None, **options) -> AsyncEngine:
    if url is None:
        url = f"sqlite+aiosqlite:///{os.environ.get('JANFINANCE_DB', DEFAULT_PATH)}"
    engine = create_async_engine(url, **options)

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(connection, _record):
        # SQLite does not enforce foreign keys without this.
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    # Rows stay readable after a commit, async sessions cannot reload them on access.
    async with AsyncSession(request.app.state.engine, expire_on_commit=False) as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def upgrade_database(engine: AsyncEngine) -> None:
    """Applies pending Alembic migrations, creating the tables in a new database."""

    def upgrade(connection: Connection) -> None:
        config = Config(BACKEND_DIR / "alembic.ini")
        config.attributes["connection"] = connection
        command.upgrade(config, "head")

    async with engine.begin() as connection:
        await connection.run_sync(upgrade)
