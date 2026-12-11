"""The practice log: saved lessons and what the student did with them, kept in
the data folder's database next to the catalog.

Business operations only. They return data or raise the errors below. Nothing
here knows an LLM exists: no prompts, no reply text.
"""

from datetime import date

from sqlalchemy import Engine

from ..integrations import saved_lessons
from ..integrations.tables import SavedLesson
from .lessons import LessonStore


class LessonNotInCatalog(Exception):
    """The video_id is not in the lesson data."""


class LessonAlreadySaved(Exception):
    """The lesson is already in the practice log."""


class LessonNotSaved(Exception):
    """The lesson is not in the practice log."""


class PracticeLog:
    def __init__(self, engine: Engine):
        self._engine = engine
        self._catalog = LessonStore(engine)

    def has(self, video_id: str) -> bool:
        return saved_lessons.has_saved(self._engine, video_id)

    def add(self, video_id: str, song: str, technique: str, key: str, level: str) -> dict:
        # Checked here so the reply is the usual one; the foreign key is the backstop.
        if video_id not in self._catalog:
            raise LessonNotInCatalog

        saved = saved_lessons.add_saved(
            self._engine,
            SavedLesson(
                video_id=video_id,
                song=song,
                technique=technique,
                key=key,
                level=level,
                saved_date=date.today(),
            ),
        )
        if saved is None:
            raise LessonAlreadySaved
        return _entry(saved)

    def list(self, filter: str | None = None, liked_only: bool = False, limit: int | None = 10):
        """Saved lessons, newest first; limit=None lists them all."""
        entries = [_entry(s) for s in saved_lessons.list_saved(self._engine, liked_only)]

        if filter:
            needle = filter.lower()
            entries = [
                e
                for e in entries
                if needle
                in " ".join(str(e.get(f, "")) for f in ("song", "technique", "key")).lower()
            ]

        return entries[:limit]

    def record_view(self, video_id: str) -> dict:
        saved = saved_lessons.record_view(self._engine, video_id, date.today())
        if saved is None:
            raise LessonNotSaved
        return _entry(saved)

    def like(self, video_id: str) -> dict:
        saved = saved_lessons.like(self._engine, video_id)
        if saved is None:
            raise LessonNotSaved
        return _entry(saved)


def _entry(saved: SavedLesson) -> dict:
    """A saved lesson in the shape the tools have always returned."""
    return {
        "video_id": saved.video_id,
        "url": f"https://www.youtube.com/watch?v={saved.video_id}",
        "song": saved.song,
        "technique": saved.technique,
        "key": saved.key,
        "level": saved.level,
        "saved_date": saved.saved_date.isoformat(),
        "liked": saved.liked,
        "view_count": saved.view_count,
        "last_viewed": saved.last_viewed.isoformat() if saved.last_viewed else None,
    }
