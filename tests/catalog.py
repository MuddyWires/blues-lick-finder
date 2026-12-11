"""A throwaway catalog database for tests: migrated once per test session, then
copied and filled with the given lessons through the real import."""

import shutil
import tempfile
from functools import cache
from pathlib import Path

from sqlalchemy import text

from lick_finder.business.lessons import LessonStore
from lick_finder.integrations.catalog_import import import_catalog
from lick_finder.integrations.db import DB_NAME, get_engine, migrate


@cache
def _migrated_template() -> Path:
    path = Path(tempfile.mkdtemp(prefix="lick-db-")) / DB_NAME
    migrate(path)
    get_engine(path).dispose()  # closing the last connection moves the WAL into the file
    return path


def catalog_db(folder: Path, docs, levels=None) -> Path:
    """A new database in `folder` holding `docs` and `levels`, and nothing saved."""
    path = Path(folder) / DB_NAME
    shutil.copy(_migrated_template(), path)
    import_catalog(get_engine(path), docs, levels or {})
    return path


def catalog_store(folder: Path, docs, levels=None) -> LessonStore:
    """A lesson store over a new database in `folder` holding `docs` and `levels`."""
    return LessonStore(get_engine(catalog_db(folder, docs, levels)))


def set_saved_date(folder: Path, video_id: str, day: str) -> None:
    """Back-date a saved lesson, as if it had been saved on `day`."""
    with get_engine(Path(folder) / DB_NAME).begin() as connection:
        connection.execute(
            text("UPDATE saved_lesson SET saved_date = :day WHERE video_id = :id"),
            {"day": day, "id": video_id},
        )
