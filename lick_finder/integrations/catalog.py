"""Reading lessons from the catalog database: one lookup at a time, so a new
import is visible without a restart, or every lesson at once for the search
indexes."""

from sqlalchemy import Engine, literal_column
from sqlmodel import Session, select

from .tables import Comment, Lesson, Section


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


def read_documents(engine: Engine) -> list[dict]:
    """Every lesson as a search document, in import order (the order of the
    lesson data file), with its level, link and comments. The search indexes
    chunk these exactly as they chunked the lesson data file, so the embeddings
    still match."""
    with Session(engine) as session:
        # rowid is SQLite's insertion order: the chunk order the embeddings were built in.
        lessons = session.exec(select(Lesson).order_by(literal_column("lesson.rowid"))).all()
        comments: dict[str, list[dict]] = {}
        for comment in session.exec(select(Comment).order_by(Comment.id)):
            comments.setdefault(comment.lesson_id, []).append(
                {"text": comment.text, "likes": comment.likes}
            )
        return [_document(lesson, comments.get(lesson.video_id, [])) for lesson in lessons]


def _document(lesson: Lesson, comments: list[dict]) -> dict:
    return {
        "video_id": lesson.video_id,
        "title": lesson.title,
        "channel": lesson.channel,
        "description": lesson.description,
        "tags": lesson.tags,
        "duration_sec": lesson.duration_sec,
        "view_count": lesson.view_count,
        "topic": lesson.topic,
        "transcript": lesson.transcript,
        "url": f"https://www.youtube.com/watch?v={lesson.video_id}",
        "level": lesson.level,
        "comments": comments,
    }
