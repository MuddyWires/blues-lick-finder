"""The database every process shares: its schema comes from the migrations,
and every connection can read while another process writes."""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text
from sqlmodel import SQLModel

from lick_finder.integrations import tables  # noqa: F401  (registers the tables)
from lick_finder.integrations.db import db_path, get_engine, migrate


def test_the_migrations_build_exactly_the_tables_the_models_describe(tmp_path):
    migrate(db_path(tmp_path))

    with get_engine(db_path(tmp_path)).connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), SQLModel.metadata)

    assert differences == [], "a model changed without a migration: run alembic revision"


def test_every_connection_uses_wal_mode_and_a_busy_timeout(tmp_path):
    with get_engine(db_path(tmp_path)).connect() as connection:
        journal = connection.execute(text("PRAGMA journal_mode")).scalar()
        timeout = connection.execute(text("PRAGMA busy_timeout")).scalar()

    assert journal == "wal"
    assert timeout >= 1000
