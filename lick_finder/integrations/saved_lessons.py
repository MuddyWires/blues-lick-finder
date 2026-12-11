"""Saved lessons in the database: each one points at a lesson in the catalog
(a foreign key), and every change is one short transaction, so the app,
Streamlit and later the API can share the practice log."""

from datetime import date

from sqlalchemy import Engine, func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from .tables import SavedLesson


def has_saved(engine: Engine, video_id: str) -> bool:
    with Session(engine) as session:
        return _find(session, video_id) is not None


def add_saved(engine: Engine, saved: SavedLesson) -> SavedLesson | None:
    """Insert a saved lesson; None if that lesson is already saved."""
    with Session(engine) as session:
        if _find(session, saved.video_id) is not None:
            return None
        session.add(saved)
        try:
            session.commit()
        except IntegrityError:  # another process saved it first
            session.rollback()
            if _find(session, saved.video_id) is not None:
                return None
            raise
        session.refresh(saved)
        return saved


def list_saved(engine: Engine, liked_only: bool = False) -> list[SavedLesson]:
    """Saved lessons, newest saved_date first; the same day in the order saved."""
    query = select(SavedLesson).order_by(SavedLesson.saved_date.desc(), SavedLesson.id)
    if liked_only:
        query = query.where(SavedLesson.liked)
    with Session(engine) as session:
        return list(session.exec(query).all())


def record_view(engine: Engine, video_id: str, on: date) -> SavedLesson | None:
    """Count one more view; None if the lesson isn't saved."""
    with Session(engine) as session:
        saved = _find(session, video_id)
        if saved is None:
            return None
        saved.view_count = SavedLesson.view_count + 1  # in SQL, so two views both count
        saved.last_viewed = on
        session.commit()
        session.refresh(saved)
        return saved


def like(engine: Engine, video_id: str) -> SavedLesson | None:
    """Mark a saved lesson as liked; None if the lesson isn't saved."""
    with Session(engine) as session:
        saved = _find(session, video_id)
        if saved is None:
            return None
        saved.liked = True
        session.commit()
        session.refresh(saved)
        return saved


def count_saved(engine: Engine) -> int:
    with Session(engine) as session:
        return session.exec(select(func.count()).select_from(SavedLesson)).one()


def _find(session: Session, video_id: str) -> SavedLesson | None:
    return session.exec(select(SavedLesson).where(SavedLesson.video_id == video_id)).first()
