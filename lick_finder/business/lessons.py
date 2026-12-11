"""Facts about lessons, looked up in the catalog database on each call (no
network, no OpenAI), so a new `make db` import shows up without a restart."""

import re

from sqlalchemy import Engine

from ..integrations.catalog import has_lesson, read_lesson
from ..integrations.db import get_engine
from ..models import Chapter, LessonFacts, LessonPick, RecommendedLesson

# A section title that only numbers the section ("Part 2", "Section 3:", "II")
# says nothing about what it teaches, so it can't be a start point: the model
# would be guessing. The section stays in the outline.
_ONLY_A_NUMBER = re.compile(
    r"\s*(?:(?:part|section|chapter|step)\s*)?(?:\d+|[ivxlc]+)\s*[.:)\-]?\s*", re.IGNORECASE
)


class LessonStore:
    def __init__(self, engine: Engine):
        self._engine = engine

    def __contains__(self, video_id):
        return isinstance(video_id, str) and has_lesson(self._engine, video_id)

    def facts(self, video_id):
        """The facts for a video, or None if it isn't in our data."""
        found = read_lesson(self._engine, video_id) if isinstance(video_id, str) else None
        if found is None:
            return None
        lesson, sections = found

        url = f"https://www.youtube.com/watch?v={video_id}"
        chapters = [
            Chapter(title=s.title, start_sec=s.start_sec, link=f"{url}&t={s.start_sec}s")
            for s in sections
        ]
        return LessonFacts(
            video_id=video_id,
            url=url,
            title=lesson.title,
            channel=lesson.channel,
            duration_min=round((lesson.duration_sec or 0) / 60),
            views=lesson.view_count,
            level=lesson.level,
            has_transcript=bool(lesson.transcript),
            chapters=chapters,
        )

    def hydrate(self, picks: list[LessonPick]):
        """Turn the agent's picks into full lessons. Picks whose ID isn't in
        our data are dropped and returned separately, so the caller can flag them.
        A pick's start_section counts the lesson's sections from 1; one that is
        missing, out of range or names a section whose title is only a number
        ("Part 2") gives no start, and the lesson is kept."""
        lessons, unknown = [], []
        for pick in picks:
            facts = self.facts(pick.video_id)
            if facts is None:
                unknown.append(pick.video_id)
            else:
                lessons.append(
                    RecommendedLesson(facts=facts, pick=pick, start=_start_section(facts, pick))
                )
        return lessons, unknown


def _start_section(facts: LessonFacts, pick: LessonPick) -> Chapter | None:
    """The section the pick's start_section names, counting from 1, or None."""
    number = pick.start_section
    if number is None or not 1 <= number <= len(facts.chapters):
        return None
    section = facts.chapters[number - 1]
    if _ONLY_A_NUMBER.fullmatch(section.title):
        return None
    return section


def get_store():
    """The store over the current data folder's database."""
    return LessonStore(get_engine())
