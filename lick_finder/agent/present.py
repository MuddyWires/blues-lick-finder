"""Turn the model's structured answer into what the user sees.

The model only returns picks: a video_id, a reason and optionally a section
number. Everything else about a lesson (title, channel, level, link, outline of
sections, the "Start here" section's time and link) is copied from our own data
by LessonStore.hydrate(). A pick whose video_id is not in the data is dropped and
flagged, so a made-up or mistyped lesson never reaches the user as if it were real.
"""

import re
from dataclasses import dataclass

from ..models import AgentResponse, LessonFacts, RecommendedLesson, Reply

NO_SECTIONS_NOTE = "No sections listed for this lesson."
DROPPED_NOTE = (
    "Note: {n} recommended lesson(s) were left out because they are not in the lesson data."
)


def _clock(seconds: int) -> str:
    """A start time as YouTube shows it: 1:35, or 1:02:05 past an hour."""
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02}:{secs:02}" if hours else f"{minutes}:{secs:02}"


def _start_here(lesson: RecommendedLesson) -> str:
    """The "Start here" line, or nothing when there is no start section."""
    if lesson.start is None:
        return ""
    start = lesson.start
    return f"   Start here: {_clock(start.start_sec)} {start.title}  {start.link}\n"


def _outline(facts: LessonFacts) -> str:
    """Each section on its own line: start time, title, a link that starts there."""
    if not facts.chapters:
        return f"   {NO_SECTIONS_NOTE}\n"
    return "".join(
        f"     {_clock(chapter.start_sec)} {chapter.title}  {chapter.link}\n"
        for chapter in facts.chapters
    )


@dataclass
class Presented:
    answer: str
    lessons: list[RecommendedLesson]
    dropped: list[str]  # video_ids that were not in the data


def present(response: Reply | AgentResponse, store) -> Presented:
    lessons, dropped = store.hydrate(getattr(response, "lessons", []))
    return Presented(response.answer, lessons, dropped)


def render_lessons(presented: Presented) -> str:
    """The recommended lessons as plain text, built from our data. Empty when
    there is nothing to show."""
    blocks = []
    for number, lesson in enumerate(presented.lessons, 1):
        facts = lesson.facts
        blocks.append(
            f"{number}. {facts.title}\n"
            f"   {facts.channel} · {facts.level} · {facts.duration_min} min\n"
            f"   {facts.url}\n"
            + _start_here(lesson)
            + _outline(facts)
            + f"   Why: {lesson.pick.reason}"
        )
    if presented.dropped:
        blocks.append(DROPPED_NOTE.format(n=len(presented.dropped)))
    return "\n\n".join(blocks)


def render(presented: Presented) -> str:
    """Answer plus lessons, for places that show one block of text."""
    extra = render_lessons(presented)
    return f"{presented.answer}\n\n{extra}" if extra else presented.answer


def _escape_markdown(text: str) -> str:
    """Titles and channel names are other people's text: show them as text, not as
    Markdown links or formatting."""
    return re.sub(r"([\\`*_{}\[\]()#+!<>|~])", r"\\\1", text)


def _start_here_markdown(lesson: RecommendedLesson) -> str:
    """The "Start here" line as Markdown: the time is the link, the title is escaped."""
    if lesson.start is None:
        return ""
    start = lesson.start
    return (
        f"   Start here: [{_clock(start.start_sec)}]({start.link}) "
        f"{_escape_markdown(start.title)}  \n"
    )


def _outline_markdown(facts: LessonFacts) -> str:
    """The outline as Markdown lines: the start time is the link (built from our
    data), the creator's section title is escaped plain text."""
    if not facts.chapters:
        return f"   {NO_SECTIONS_NOTE}  \n"
    return "".join(
        f"   [{_clock(chapter.start_sec)}]({chapter.link}) {_escape_markdown(chapter.title)}  \n"
        for chapter in facts.chapters
    )


def render_lessons_markdown(presented: Presented) -> str:
    """The same lessons as Markdown, for the Streamlit app (which collapses plain line breaks)."""
    blocks = []
    for number, lesson in enumerate(presented.lessons, 1):
        facts = lesson.facts
        blocks.append(
            f"{number}. **{_escape_markdown(facts.title)}**  \n"
            f"   {_escape_markdown(facts.channel)} · {facts.level} · {facts.duration_min} min  \n"
            f"   <{facts.url}>  \n"
            + _start_here_markdown(lesson)
            + _outline_markdown(facts)
            + f"   Why: {lesson.pick.reason}"
        )
    if presented.dropped:
        blocks.append(DROPPED_NOTE.format(n=len(presented.dropped)))
    return "\n\n".join(blocks)


def render_markdown(presented: Presented) -> str:
    """Answer plus lessons as Markdown."""
    extra = render_lessons_markdown(presented)
    return f"{presented.answer}\n\n{extra}" if extra else presented.answer
