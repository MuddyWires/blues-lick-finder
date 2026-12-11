"""`make db`: upgrade the data folder's database, then import the catalog from
the fetch output (lessons.json) and the levels file (levels.json).

Lessons already in the database are left as they are, and no lesson is ever
deleted (ADR 0004), so the import is safe to re-run. The fetch and index steps
don't change: their output is this import's input.
"""

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine, func
from sqlmodel import Session, select

from ..paths import DATA_DIR
from .db import db_path, get_engine, migrate
from .lesson_cache import read_cache
from .levels import read_levels
from .tables import Lesson, Section


@dataclass(frozen=True)
class ImportCounts:
    lessons: int  # in the database after the import
    sections: int  # in the database after the import
    new: int  # lessons this import added


def import_catalog(engine: Engine, documents: list[dict], levels: dict) -> ImportCounts:
    """Add the lessons that aren't in the database yet, with their sections and
    levels, in one transaction."""
    with Session(engine) as session:
        known = set(session.exec(select(Lesson.video_id)).all())
        # A video_id repeated in the input: the last copy wins, as when it was a dict.
        added = list(
            {doc["video_id"]: doc for doc in documents if doc["video_id"] not in known}.values()
        )
        session.add_all(_lesson(doc, levels.get(doc["video_id"]) or {}) for doc in added)
        session.flush()  # lessons first, so the sections' foreign keys hold
        session.add_all(section for doc in added for section in _sections(doc))
        session.commit()
        return ImportCounts(
            lessons=session.exec(select(func.count()).select_from(Lesson)).one(),
            sections=session.exec(select(func.count()).select_from(Section)).one(),
            new=len(added),
        )


def _lesson(doc: dict, level: dict) -> Lesson:
    return Lesson(
        video_id=doc["video_id"],
        title=doc.get("title") or "",
        channel=doc.get("channel") or "",
        description=doc.get("description") or "",
        tags=doc.get("tags") or "",
        duration_sec=doc.get("duration_sec"),
        view_count=doc.get("view_count"),
        topic=doc.get("topic") or "",
        transcript=doc.get("transcript"),
        level=level.get("level") or "unclear",
        level_reason=level.get("reason") or "",
    )


def _sections(doc: dict) -> list[Section]:
    return [
        Section(
            lesson_id=doc["video_id"],
            position=position,
            title=chapter.get("title") or "",
            start_sec=int(chapter.get("start_time") or 0),
            end_sec=None if chapter.get("end_time") is None else int(chapter["end_time"]),
        )
        for position, chapter in enumerate(doc.get("chapters") or [], 1)
    ]


def main(data_dir: Path = DATA_DIR) -> ImportCounts:
    path = db_path(data_dir)
    migrate(path)
    counts = import_catalog(
        get_engine(path),
        read_cache(Path(data_dir) / "lessons.json"),
        read_levels(Path(data_dir) / "levels.json"),
    )
    print(f"{path}: {counts.lessons} lessons ({counts.new} new), {counts.sections} sections")
    return counts


if __name__ == "__main__":
    main()
