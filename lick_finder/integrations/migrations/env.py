"""Alembic runs this for every migration command. The engine comes from
db.alembic_config (so migrations use the same WAL and busy timeout settings);
the `alembic` CLI falls back to the current data folder's database."""

from alembic import context
from sqlmodel import SQLModel

from lick_finder.integrations import tables  # noqa: F401  (registers the tables)
from lick_finder.integrations.db import get_engine

config = context.config
engine = config.attributes.get("engine") or get_engine()

with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=SQLModel.metadata,
        render_as_batch=True,  # SQLite can't ALTER most things; batch mode copies the table
    )
    with context.begin_transaction():
        context.run_migrations()
