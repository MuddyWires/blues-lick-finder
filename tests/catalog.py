"""A throwaway catalog database for tests: migrated once per test session, then
copied and filled with the given lessons through the real import."""

import shutil
import tempfile
from functools import cache
from pathlib import Path

from lick_finder.business.lessons import LessonStore
from lick_finder.integrations.catalog_import import import_catalog
from lick_finder.integrations.db import DB_NAME, get_engine, migrate


@cache
def _migrated_template() -> Path:
    path = Path(tempfile.mkdtemp(prefix="lick-db-")) / DB_NAME
    migrate(path)
    get_engine(path).dispose()  # closing the last connection moves the WAL into the file
    return path


def catalog_store(folder: Path, docs, levels=None) -> LessonStore:
    """A lesson store over a new database in `folder` holding `docs` and `levels`."""
    path = Path(folder) / DB_NAME
    shutil.copy(_migrated_template(), path)
    engine = get_engine(path)
    import_catalog(engine, docs, levels or {})
    return LessonStore(engine)
