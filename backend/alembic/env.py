import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

# Importing the models registers all tables in Base.metadata.
from app import models  # noqa: F401
from app.database import Base, make_engine


def run(connection: Connection) -> None:
    # SQLite cannot alter most columns in place, batch mode recreates the table instead.
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_from_command_line() -> None:
    engine = make_engine()
    async with engine.begin() as connection:
        await connection.run_sync(run)
    await engine.dispose()


# The application passes its own connection, the command line does not.
connection = context.config.attributes.get("connection")
if connection is not None:
    run(connection)
else:
    if context.config.config_file_name is not None:
        fileConfig(context.config.config_file_name)
    asyncio.run(run_from_command_line())
