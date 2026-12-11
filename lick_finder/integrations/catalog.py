"""Reading lessons from the catalog database, one lookup at a time, so a new
import is visible without a restart."""

from sqlalchemy import Engine
from sqlmodel import Session, select

from .tables import Lesson, Section


def has_lesson(engine: Engine, video_id: str) -> bool:
    with Session(engine) as session:
        return session.get(Lesson, video_id) is not None


def read_lesson(engine: Engine, video_id: str) -> tuple[Lesson, list[Section]] | None:
    """A lesson and its sections in order, or None if it isn't in the catalog."""
    with Session(engine) as session:
        lesson = session.get(Lesson, video_id)
        if lesson is None:
            return None
        sections = session.exec(
            select(Section).where(Section.lesson_id == video_id).order_by(Section.position)
        ).all()
        return lesson, list(sections)
