"""Facts about lessons, looked up from the cache (no network, no OpenAI)."""

import re
from functools import lru_cache

from ..integrations.lesson_cache import read_cache
from ..integrations.levels import read_levels
from ..models import Chapter, LessonFacts, LessonPick, RecommendedLesson

# A section title that only numbers the section ("Part 2", "Section 3:", "II")
# says nothing about what it teaches, so it can't be a start point: the model
# would be guessing. The section stays in the outline.
_ONLY_A_NUMBER = re.compile(
    r"\s*(?:(?:part|section|chapter|step)\s*)?(?:\d+|[ivxlc]+)\s*[.:)\-]?\s*", re.IGNORECASE
)


class LessonStore:
    def __init__(self, documents, levels):
        self._docs = {d["video_id"]: d for d in documents}
        self._levels = levels

    def __contains__(self, video_id):
        return video_id in self._docs

    def facts(self, video_id):
        """The facts for a video, or None if it isn't in our data."""
        doc = self._docs.get(video_id)
        if doc is None:
            return None

        url = f"https://www.youtube.com/watch?v={video_id}"
        chapters = []
        for c in doc.get("chapters") or []:
            start = int(c.get("start_time") or 0)
            chapters.append(
                Chapter(title=c.get("title") or "", start_sec=start, link=f"{url}&t={start}s")
            )

        return LessonFacts(
            video_id=video_id,
            url=url,
            title=doc.get("title") or "",
            channel=doc.get("channel") or "",
            duration_min=round((doc.get("duration_sec") or 0) / 60),
            views=doc.get("view_count"),
            level=self._levels.get(video_id, {}).get("level", "unclear"),
            has_transcript=bool(doc.get("transcript")),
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


@lru_cache(maxsize=1)
def get_store():
    return LessonStore(read_cache(), read_levels())
