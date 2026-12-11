"""The catalog tables and the saved lessons that point at them. Alembic owns the schema (see migrations/): change a model,
then add a migration, or the migrations check fails."""

from datetime import date

from sqlmodel import Field, SQLModel


class Lesson(SQLModel, table=True):
    """One lesson and its level. The link is built from video_id, not stored."""

    video_id: str = Field(primary_key=True)
    title: str = ""
    channel: str = ""
    description: str = ""
    tags: str = ""
    duration_sec: int | None = None
    view_count: int | None = None
    topic: str = ""
    transcript: str | None = None
    level: str = "unclear"
    level_reason: str = ""


class Section(SQLModel, table=True):
    """A lesson's section, numbered from 1 in the lesson's order."""

    lesson_id: str = Field(foreign_key="lesson.video_id", primary_key=True)
    position: int = Field(primary_key=True)
    title: str = ""
    start_sec: int = 0
    end_sec: int | None = None


class Comment(SQLModel, table=True):
    """A viewer comment on a lesson, with its like count."""

    id: int | None = Field(default=None, primary_key=True)  # keeps the lesson's order
    lesson_id: str = Field(foreign_key="lesson.video_id", index=True)
    text: str = ""
    likes: int = 0


class SavedLesson(SQLModel, table=True):
    """A lesson the learner saved to the practice log, with the song, technique,
    key and level they saved it with. The link is built from video_id."""

    __tablename__ = "saved_lesson"

    id: int | None = Field(default=None, primary_key=True)  # keeps the order they were saved
    video_id: str = Field(foreign_key="lesson.video_id", unique=True)
    song: str = ""
    technique: str = ""
    key: str = ""
    level: str = ""
    saved_date: date
    liked: bool = False
    view_count: int = 0
    last_viewed: date | None = None
