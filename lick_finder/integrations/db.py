"""The SQLite database of a data folder: where it lives, how to connect, and
upgrading it to the latest schema.

Every connection turns on WAL mode (readers never wait for a writer) and a busy
timeout (a writer waits for another writer instead of failing at once), so the
app, Streamlit and an import can share the file.
"""

from functools import cache
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, event
from sqlmodel import create_engine

from ..paths import DATA_DIR

DB_NAME = "lick_finder.db"
BUSY_TIMEOUT_MS = 5000
MIGRATIONS = Path(__file__).parent / "migrations"


def db_path(data_dir: Path = DATA_DIR) -> Path:
    return Path(data_dir) / DB_NAME


def get_engine(path: Path | None = None) -> Engine:
    """One engine per database file, shared by the process."""
    return _engine(Path(path or db_path()).resolve())


@cache
def _engine(path: Path) -> Engine:
    engine = create_engine(f"sqlite:///{path}")
    event.listen(engine, "connect", _configure)
    return engine


def _configure(dbapi_connection, _record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def alembic_config(path: Path | None = None) -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.attributes["engine"] = get_engine(path or db_path())
    return config


def migrate(path: Path | None = None) -> None:
    """Create the database if needed and upgrade it to the latest migration."""
    command.upgrade(alembic_config(path), "head")


if __name__ == "__main__":  # the Docker app upgrades its database on startup
    migrate()
