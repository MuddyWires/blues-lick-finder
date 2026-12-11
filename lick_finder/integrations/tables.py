"""The catalog tables. Alembic owns the schema (see migrations/): change a model,
then add a migration, or the migrations check fails."""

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
