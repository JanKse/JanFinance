"""SQLite connection. All amounts in the database are integers in minor units."""

import asyncio
import logging
import os
import sqlite3
from collections.abc import AsyncIterator, Callable
from contextlib import closing
from pathlib import Path
from typing import Annotated

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import Depends, Request
from sqlalchemy import Connection, event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PATH = BACKEND_DIR / "janfinance.db"

logger = logging.getLogger(__name__)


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


async def migrate(engine: AsyncEngine, run: Callable[[Connection], None]) -> None:
    """Runs migrations in one transaction, so an interrupted one leaves the database unchanged."""
    async with engine.connect() as connection:
        # With foreign keys on, recreating a table in batch mode would delete the rows linked to it.
        # This has no effect inside a transaction.
        await connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        try:
            # Python starts a transaction only before changes of data, not of tables.
            await connection.exec_driver_sql("BEGIN")
            await connection.run_sync(run)
            broken = (await connection.exec_driver_sql("PRAGMA foreign_key_check")).all()
            if broken:
                tables = ", ".join(sorted({row[0] for row in broken}))
                raise RuntimeError(f"Migration would break links between records in: {tables}")
            await connection.commit()
        except BaseException:
            await connection.rollback()
            raise
        finally:
            await connection.exec_driver_sql("PRAGMA foreign_keys=ON")


def back_up(database: Path, revision: str) -> Path:
    """Copies the database next to itself. Includes changes that are still in the journal."""
    target = database.with_name(f"{database.stem}-pred-migraciou-{revision}.db")
    unfinished = target.with_suffix(".db-tmp")
    unfinished.unlink(missing_ok=True)
    with closing(sqlite3.connect(database)) as source, closing(sqlite3.connect(unfinished)) as copy:
        source.backup(copy)
    unfinished.replace(target)
    return target


async def upgrade_database(engine: AsyncEngine) -> None:
    """Applies pending Alembic migrations, creating the tables in a new database."""
    config = Config(BACKEND_DIR / "alembic.ini")

    def current_revision(connection: Connection) -> str | None:
        return MigrationContext.configure(connection).get_current_revision()

    def upgrade(connection: Connection) -> None:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")

    async with engine.connect() as connection:
        revision = await connection.run_sync(current_revision)
    if revision == ScriptDirectory.from_config(config).get_current_head():
        return
    path = engine.url.database
    if revision is not None and path and path != ":memory:":
        backup = await asyncio.to_thread(back_up, Path(path), revision)
        logger.info("Database backed up before migration: %s", backup)
    await migrate(engine, upgrade)
