import asyncio

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Connection, inspect
from sqlalchemy.pool import StaticPool

from app.database import Base, make_engine, upgrade_database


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
