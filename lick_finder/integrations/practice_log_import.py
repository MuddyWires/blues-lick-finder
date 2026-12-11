"""`make import-practice-log`: copy the old practice log file (practice_log.json)
into the data folder's database, once.

It refuses to run when the database already has saved lessons, so it can't
duplicate or overwrite them, and it copies every entry or none: an entry whose
lesson isn't in the catalog fails the whole import (run `make db` first). The
file is left where it is, as a backup; the app no longer reads it.
"""

import json
from datetime import date
from pathlib import Path

from sqlalchemy import Engine, func
from sqlmodel import Session, select

from ..paths import DATA_DIR
from .db import db_path, get_engine, migrate
from .import_log import import_log
from .tables import Lesson, SavedLesson

LOG_NAME = "practice_log.json"


class ImportRefused(Exception):
    """The import would duplicate saved lessons or point at missing lessons."""


def import_practice_log(engine: Engine, entries: list[dict]) -> int:
    """Copy every entry, in the file's order, in one transaction."""
    with Session(engine) as session:
        if session.exec(select(func.count()).select_from(SavedLesson)).one():
            raise ImportRefused("the database already has saved lessons; nothing was imported")
        ids = [entry["video_id"] for entry in entries]
        repeated = sorted({video_id for video_id in ids if ids.count(video_id) > 1})
        if repeated:
            raise ImportRefused(
                f"saved more than once: {', '.join(repeated)}; nothing was imported"
            )
        known = set(session.exec(select(Lesson.video_id).where(Lesson.video_id.in_(ids))).all())
        missing = [video_id for video_id in ids if video_id not in known]
        if missing:
            raise ImportRefused(
                f"not in the catalog (run `make db` first?): {', '.join(missing)}; "
                "nothing was imported"
            )
        session.add_all(_saved(entry) for entry in entries)
        session.commit()
    return len(entries)


def _saved(entry: dict) -> SavedLesson:
    last_viewed = entry.get("last_viewed")
    return SavedLesson(
        video_id=entry["video_id"],
        song=entry.get("song") or "",
        technique=entry.get("technique") or "",
        key=entry.get("key") or "",
        level=entry.get("level") or "",
        saved_date=date.fromisoformat(entry["saved_date"]),
        liked=bool(entry.get("liked")),
        view_count=int(entry.get("view_count") or 0),
        last_viewed=date.fromisoformat(last_viewed) if last_viewed else None,
    )


def main(data_dir: Path = DATA_DIR) -> int:
    source = Path(data_dir) / LOG_NAME
    path = db_path(data_dir)
    with import_log(data_dir, "practice log import") as log:
        if not source.exists():
            log.info("%s: not found, nothing to import", source)
            return 0
        migrate(path)
        try:
            copied = import_practice_log(get_engine(path), json.loads(source.read_text()))
        except ImportRefused as refused:
            log.error("%s: %s", path, refused)
            copied = None
        else:
            log.info(
                "%s: %d saved lessons imported from %s (the file is kept)", path, copied, source
            )
    if copied is None:
        raise SystemExit(1)
    return copied


if __name__ == "__main__":
    main()
