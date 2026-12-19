from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from sqlalchemy.pool import StaticPool

from app.database import Base, make_engine, upgrade_database


def test_migrations_match_models():
    engine = make_engine("sqlite://", poolclass=StaticPool)
    upgrade_database(engine)
    upgrade_database(engine)  # a second start changes nothing
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
        assert "accounts" in inspect(connection).get_table_names()
