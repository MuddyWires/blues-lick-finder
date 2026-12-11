""" "Start here": the one section of a recommended lesson that answers the
question. The model picks it by section number; the link and time come from our
data. Checked end to end with a scripted model (no network), on what the
learner sees."""

import pytest

from lick_finder.agent import (
    LickFinderAgentConfig,
    LickFinderTools,
    create_agent,
    present,
    render,
    render_markdown,
)
from tests.catalog import catalog_store

from .helpers import scripted

pytestmark = pytest.mark.asyncio

URL = "https://www.youtube.com/watch?v=abc"
SECTIONS = [
    {"start_time": 0, "title": "Intro"},
    {"start_time": 95, "title": "The lick slowly"},
    {"start_time": 3725, "title": "Full speed"},
]


@pytest.fixture
def ask(tmp_path):
    """Ask a scripted agent that recommends lesson abc with the given pick
    fields, then present its answer as the learner sees it."""

    async def run(pick, chapters=SECTIONS):
        store = catalog_store(
            tmp_path, [{"video_id": "abc", "title": "Hide Away", "chapters": chapters}]
        )
        (tmp_path / "topics.txt").write_text("")
        tools = LickFinderTools(
            practice_log_path=tmp_path / "log.json",
            topics_path=tmp_path / "topics.txt",
            search_fn=lambda query, level=None: [],
            store=store,
        )
        lesson = {"video_id": "abc", "reason": "R.", **pick}
        model, _ = scripted({"answer": "Try this.", "lessons": [lesson]})
        result = await create_agent(LickFinderAgentConfig(model=model), tools).run("hide away?")
        return present(result.output, store)

    return run


async def test_start_here_links_to_the_chosen_section_above_the_outline(ask):
    text = render(await ask({"start_section": 2}))

    start = text.index(f"Start here: 1:35 The lick slowly  {URL}&t=95s\n")
    assert text.index(f"{URL}\n") < start  # after the normal lesson link
    assert start < text.index(f"0:00 Intro  {URL}&t=0s")  # before the outline


@pytest.mark.parametrize(
    "pick, chapters",
    [
        ({}, SECTIONS),  # the model left it empty
        ({"start_section": 4}, SECTIONS),  # past the last section
        ({"start_section": 0}, SECTIONS),  # sections count from 1
        ({"start_section": 1}, []),  # the lesson has no sections
    ],
)
async def test_no_start_here_when_the_number_is_not_a_section_and_the_lesson_stays(
    ask, pick, chapters
):
    shown = await ask(pick, chapters)
    text = render(shown)

    assert "Start here" not in text
    assert [lesson.facts.video_id for lesson in shown.lessons] == ["abc"]
    outline = f"0:00 Intro  {URL}&t=0s" if chapters else "No sections listed for this lesson."
    assert outline in text


async def test_start_here_in_the_app_is_a_time_link_and_a_plain_title(ask):
    chapters = [{"start_time": 0, "title": "Intro"}, {"start_time": 65, "title": "[lick](x) *now*"}]

    text = render_markdown(await ask({"start_section": 2}, chapters))

    start = text.index(f"Start here: [1:05]({URL}&t=65s) \\[lick\\]\\(x\\) \\*now\\*  \n")
    assert text.index(f"<{URL}>  \n") < start < text.index(f"[0:00]({URL}&t=0s) Intro")


@pytest.mark.parametrize("title", ["Part 2", "section 2", "Chapter 2:", "PART II", "2", "Part 2."])
async def test_no_start_here_when_the_title_only_numbers_the_section(ask, title):
    chapters = [{"start_time": 0, "title": "Part 1"}, {"start_time": 95, "title": title}]

    text = render(await ask({"start_section": 2}, chapters))

    assert "Start here" not in text
    assert f"1:35 {title}  {URL}&t=95s" in text  # the outline still lists it


@pytest.mark.parametrize(
    "title", ["Part 2: the solo lick", "how to / Part 1 Intro", "2 Turnarounds"]
)
async def test_a_numbered_title_with_words_can_still_be_the_start(ask, title):
    chapters = [{"start_time": 0, "title": "Intro"}, {"start_time": 95, "title": title}]

    text = render(await ask({"start_section": 2}, chapters))

    assert f"Start here: 1:35 {title}  {URL}&t=95s" in text
