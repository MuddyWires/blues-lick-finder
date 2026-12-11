"""`make db`: upgrade the data folder's database, then import the catalog from
the fetch output (lessons.json) and the levels file (levels.json).

New lessons are added; a changed lesson gets its new fields, sections and
comments; a lesson missing from the input stays, since no lesson is ever deleted
(ADR 0004). It all runs in one transaction, so the import is safe to re-run and
readers see the old catalog or the new one, never half of each. Each run is
logged to the data folder's logs folder. The fetch and index steps don't change:
their output is this import's input.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from sqlalchemy import Engine, delete, func
from sqlmodel import Session, select

from ..paths import DATA_DIR
from .db import db_path, get_engine, migrate
from .import_log import import_log
from .lesson_cache import read_cache
from .levels import read_levels
from .tables import Comment, Lesson, Section


@dataclass(frozen=True)
class ImportCounts:
    lessons: int  # in the database after the import
    sections: int  # in the database after the import
    comments: int  # in the database after the import
    new: int  # lessons this import added
    updated: int  # lessons this import changed


def import_catalog(engine: Engine, documents: list[dict], levels: dict) -> ImportCounts:
    """Add new lessons and update changed ones, replacing a changed lesson's
    sections and comments, in one transaction. Lessons missing from
    `documents` are left as they are."""
    # A video_id repeated in the input: the last copy wins, as when it was a dict.
    docs = {doc["video_id"]: doc for doc in documents}
    with Session(engine) as session:
        stored = {lesson.video_id: lesson for lesson in session.exec(select(Lesson))}
        stored_children = _stored_children(session)
        new = updated = 0
        for video_id, doc in docs.items():
            current = stored.get(video_id)
            # A lesson fetched but not levelled yet keeps the level it has.
            level = levels.get(video_id) or (current and _level_of(current)) or {}
            lesson = _lesson(doc, level)
            children = Children(_sections(doc), _comments(doc))
            if current is None:
                session.add(lesson)
                session.flush()  # the lesson first, so the foreign keys hold
                new += 1
            elif current.model_dump() != lesson.model_dump() or _rows(children) != (
                stored_children.get(video_id) or Children([], [])
            ):
                current.sqlmodel_update(lesson.model_dump())
                session.exec(delete(Section).where(Section.lesson_id == video_id))
                session.exec(delete(Comment).where(Comment.lesson_id == video_id))
                updated += 1
            else:
                continue
            session.add_all(children.sections)
            session.add_all(children.comments)
        session.commit()
        return ImportCounts(
            lessons=session.exec(select(func.count()).select_from(Lesson)).one(),
            sections=session.exec(select(func.count()).select_from(Section)).one(),
            comments=session.exec(select(func.count()).select_from(Comment)).one(),
            new=new,
            updated=updated,
        )


class Children(NamedTuple):
    """A lesson's sections and comments, as models or as comparable rows."""

    sections: list
    comments: list


def _stored_children(session: Session) -> dict[str, Children]:
    """Each stored lesson's sections and comments, as comparable rows."""
    children: dict[str, Children] = {}
    for section in session.exec(select(Section).order_by(Section.lesson_id, Section.position)):
        children.setdefault(section.lesson_id, Children([], [])).sections.append(
            _section_row(section)
        )
    for comment in session.exec(select(Comment).order_by(Comment.id)):
        children.setdefault(comment.lesson_id, Children([], [])).comments.append(
            _comment_row(comment)
        )
    return children


def _rows(children: Children) -> Children:
    return Children(
        [_section_row(section) for section in children.sections],
        [_comment_row(comment) for comment in children.comments],
    )


def _section_row(section: Section) -> tuple:
    return (section.position, section.title, section.start_sec, section.end_sec)


def _comment_row(comment: Comment) -> tuple:
    return (comment.text, comment.likes)


def _level_of(lesson: Lesson) -> dict:
    return {"level": lesson.level, "reason": lesson.level_reason}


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


def _comments(doc: dict) -> list[Comment]:
    return [
        Comment(
            lesson_id=doc["video_id"],
            text=comment.get("text") or "",
            likes=int(comment.get("likes") or 0),
        )
        for comment in doc.get("comments") or []
    ]


def main(data_dir: Path = DATA_DIR) -> ImportCounts:
    path = db_path(data_dir)
    with import_log(data_dir, "catalog import") as log:
        log.info("%s: migrating, then importing from %s", path, data_dir)
        migrate(path)
        counts = import_catalog(
            get_engine(path),
            read_cache(Path(data_dir) / "lessons.json"),
            read_levels(Path(data_dir) / "levels.json"),
        )
        log.info(
            "%s: %d lessons (%d new, %d updated), %d sections, %d comments",
            path,
            counts.lessons,
            counts.new,
            counts.updated,
            counts.sections,
            counts.comments,
        )
    return counts


if __name__ == "__main__":
    main()
