import asyncio
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import Connection, event, inspect, text
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.pool import StaticPool

from app.copy_db import copy_database
from app.database import BACKEND_DIR, Base, make_engine, migrate, upgrade_database


def check(connection: Connection) -> None:
    assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    assert "accounts" in inspect(connection).get_table_names()


def test_migrations_match_models():
    async def run():
        engine = make_engine("sqlite+aiosqlite://", poolclass=StaticPool)
        await upgrade_database(engine)
        await upgrade_database(engine)  # a second start changes nothing
        async with engine.connect() as connection:
            await connection.run_sync(check)
        await engine.dispose()

    asyncio.run(run())


FIRST = "f349f4fffbee"


def config_for(connection: Connection) -> Config:
    config = Config(BACKEND_DIR / "alembic.ini")
    config.attributes["connection"] = connection
    return config


async def old_database(path: Path) -> AsyncEngine:
    """The first version of the database, with a paid subscription."""
    engine = make_engine(f"sqlite+aiosqlite:///{path}")
    await migrate(engine, lambda connection: command.upgrade(config_for(connection), FIRST))
    async with engine.begin() as connection:
        for row in (
            "accounts VALUES (1, 'A', 'bezny', 'EUR', 0, '2026-01-01', 0, 19, 0)",
            "subscriptions VALUES (1, 'S', 100, '2026-02-01', 1, 1, '', 1)",
            "transactions VALUES (1, '2026-01-01', 'vydavok', 100, 1, NULL, NULL, '', '')",
            "subscription_payments VALUES (1, 1, '2026-01-01')",
        ):
            await connection.execute(text(f"INSERT INTO {row}"))
    return engine


async def count(engine: AsyncEngine, table: str) -> int:
    async with engine.connect() as connection:
        return (await connection.execute(text(f"SELECT count(*) FROM {table}"))).scalar_one()


def test_interrupted_migration_changes_nothing(tmp_path):
    def interrupt(_connection, _cursor, statement, *_):
        if "RENAME TO exchange_rates" in statement:
            raise RuntimeError("interrupted")

    async def run():
        engine = await old_database(tmp_path / "a.db")
        event.listen(engine.sync_engine, "before_cursor_execute", interrupt)
        with pytest.raises(RuntimeError, match="interrupted"):
            await upgrade_database(engine)
        event.remove(engine.sync_engine, "before_cursor_execute", interrupt)
        async with engine.connect() as connection:
            names = await connection.run_sync(lambda c: inspect(c).get_table_names())
        assert "portfolio_positions" not in names

        await upgrade_database(engine)
        async with engine.connect() as connection:
            await connection.run_sync(check)
            assert (await connection.execute(text("PRAGMA foreign_keys"))).scalar_one() == 1
        assert await count(engine, "subscription_payments") == 1
        assert await count(engine, "account_rates") == 1
        await engine.dispose()

    asyncio.run(run())


def test_backup_before_migration(tmp_path):
    async def run():
        engine = await old_database(tmp_path / "a.db")
        await upgrade_database(engine)
        await upgrade_database(engine)
        await engine.dispose()

    asyncio.run(run())
    [backup] = tmp_path.glob("a-*")
    assert backup.name == f"a-pred-migraciou-{FIRST}.db"
    with closing(sqlite3.connect(backup)) as copy:
        assert copy.execute("SELECT version_num FROM alembic_version").fetchall() == [(FIRST,)]
        assert copy.execute("SELECT count(*) FROM transactions").fetchone() == (1,)


def test_recreated_table_keeps_linked_rows(tmp_path):
    def recreate(connection: Connection) -> None:
        operations = Operations(MigrationContext.configure(connection))
        with operations.batch_alter_table("subscriptions", recreate="always"):
            pass

    def break_link(connection: Connection) -> None:
        connection.execute(text("DELETE FROM subscriptions"))

    async def run():
        engine = await old_database(tmp_path / "a.db")
        await migrate(engine, recreate)
        assert await count(engine, "subscription_payments") == 1
        with pytest.raises(RuntimeError, match="subscription_payments"):
            await migrate(engine, break_link)
        assert await count(engine, "subscriptions") == 1
        await engine.dispose()

    asyncio.run(run())


def test_copy_of_a_database(tmp_path):
    source, target = tmp_path / "a.db", tmp_path / "b.db"
    with pytest.raises(SystemExit, match="neexistuje"):
        copy_database(source, target)
    assert not target.exists()
    asyncio.run(old_database(source))
    target.write_bytes(b"")
    copy_database(source, target)
    with closing(sqlite3.connect(target)) as copy:
        assert copy.execute("SELECT count(*) FROM transactions").fetchone() == (1,)
