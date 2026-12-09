""" "Start here" with a real model over made-up lessons, so each case is known:
a specific lick, a general question, a lesson with no sections and one with
only vague section titles. Run with `uv run pytest --llm` (costs money)."""

import re

import pytest

from lick_finder.agent import LickFinderTools, present, render
from lick_finder.business.lessons import LessonStore
from tests.llm.utils import run_agent_test

pytestmark = pytest.mark.llm

REPEATS = 3


def lesson(video_id, title, content, chapters):
    return {
        "video_id": video_id,
        "title": title,
        "channel": "Test Teacher",
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "level": "intermediate",
        "content": content,
        "comments": [],
        "chapters": [{"start_time": at, "title": name} for at, name in chapters],
    }


PRIDE_AND_JOY = [
    lesson(
        "pjclear0001",
        "Pride and Joy - Full Guitar Lesson",
        "We break down the main riff slowly, then the first lick of the solo note by note, "
        "with tab on screen.",
        [
            (0, "Intro"),
            (40, "Tuning to E flat"),
            (95, "Main riff"),
            (310, "Solo: the opening lick"),
            (520, "Turnaround"),
            (640, "Outro"),
        ],
    ),
    lesson(
        "pjvague0001",
        "Pride and Joy Guitar Lesson",
        "We cover the main riff, the verse rhythm, the turnaround and the opening "
        "lick of the solo, each slowly and then up to speed.",
        [(0, "Part 1"), (200, "Part 2"), (400, "Part 3")],
    ),
    lesson(
        "pjbare00001",
        "Pride and Joy Solo Lesson",
        "Here is the first lick of the solo: bend on the G string, then the slide.",
        [],
    ),
]
SHUFFLE = [
    lesson(
        "shuffle0001",
        "Texas Shuffle Rhythm Lesson",
        "A slow blues shuffle rhythm, explained one beat at a time, with the left-hand "
        "muting that makes it swing.",
        [
            (0, "Welcome"),
            (30, "My amp settings"),
            (120, "The shuffle rhythm"),
            (400, "Adding fills"),
            (600, "Final thoughts"),
        ],
    ),
]

A_TIME = re.compile(r"\b\d{1,2}:\d{2}\b")


def tools_over(tmp_path, results):
    (tmp_path / "topics.txt").write_text("")
    return LickFinderTools(
        practice_log_path=tmp_path / "log.json",
        topics_path=tmp_path / "topics.txt",
        search_fn=lambda query, level=None: results,
        store=LessonStore(results, {}),
    )


async def ask(agent_for, tmp_path, results, question):
    tools = tools_over(tmp_path, results)
    result = await run_agent_test(agent_for(tools), question)
    shown = present(result.output, tools.lesson_store())
    starts = {lesson.facts.video_id: lesson.start for lesson in shown.lessons}
    return shown, starts


def assert_no_time_in_the_answer_text(shown):
    assert not A_TIME.search(shown.answer)
    for lesson in shown.lessons:
        assert not A_TIME.search(lesson.pick.reason)


@pytest.mark.asyncio
@pytest.mark.parametrize("attempt", range(REPEATS))
async def test_a_specific_lick_starts_at_the_section_that_teaches_it(agent_for, tmp_path, attempt):
    shown, starts = await ask(
        agent_for,
        tmp_path,
        PRIDE_AND_JOY[:1],
        "Show me the lick at the start of the Pride and Joy solo",
    )

    assert starts["pjclear0001"].title == "Solo: the opening lick"
    assert_no_time_in_the_answer_text(shown)


@pytest.mark.asyncio
@pytest.mark.parametrize("attempt", range(REPEATS))
async def test_a_general_question_starts_past_the_intro(agent_for, tmp_path, attempt):
    shown, starts = await ask(agent_for, tmp_path, SHUFFLE, "I want a slow blues shuffle lesson")

    assert starts["shuffle0001"].title == "The shuffle rhythm"
    assert_no_time_in_the_answer_text(shown)


@pytest.mark.asyncio
@pytest.mark.parametrize("attempt", range(REPEATS))
async def test_only_vague_section_titles_give_no_start_but_the_outline_stays(
    agent_for, tmp_path, attempt
):
    shown, starts = await ask(
        agent_for,
        tmp_path,
        PRIDE_AND_JOY[1:2],
        "Show me the lick at the start of the Pride and Joy solo",
    )

    assert starts == {"pjvague0001": None}
    assert "Part 2" in render(shown)
    assert_no_time_in_the_answer_text(shown)


@pytest.mark.asyncio
@pytest.mark.parametrize("attempt", range(REPEATS))
async def test_a_lesson_with_no_sections_gets_the_note_and_no_start(agent_for, tmp_path, attempt):
    shown, starts = await ask(
        agent_for,
        tmp_path,
        PRIDE_AND_JOY[2:],
        "Show me the lick at the start of the Pride and Joy solo",
    )

    assert starts == {"pjbare00001": None}
    assert "No sections listed for this lesson." in render(shown)
    assert_no_time_in_the_answer_text(shown)
