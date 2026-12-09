"""The lesson outline: every section of a recommended lesson, in order, with its
start time and a link that starts the lesson there. Checked on what the learner
sees (the rendered answer), in the terminal and in the app."""

from lick_finder.agent import present, render, render_markdown
from lick_finder.business.lessons import LessonStore
from lick_finder.models import AgentResponse, LessonPick

URL = "https://www.youtube.com/watch?v=abc"


def shown(chapters):
    store = LessonStore([{"video_id": "abc", "title": "Hide Away", "chapters": chapters}], {})
    response = AgentResponse(answer="Try this.", lessons=[LessonPick(video_id="abc", reason="R.")])
    return present(response, store)


SECTIONS = [
    {"start_time": 0, "title": "Intro"},
    {"start_time": 95, "title": "The lick slowly"},
    {"start_time": 3725, "title": "Full speed"},
]


def test_the_terminal_lists_every_section_in_order_with_its_time_and_link():
    text = render(shown(SECTIONS))

    lines = [
        f"0:00 Intro  {URL}&t=0s",
        f"1:35 The lick slowly  {URL}&t=95s",
        f"1:02:05 Full speed  {URL}&t=3725s",
    ]
    positions = [text.index(line) for line in lines]
    assert positions == sorted(positions)
    assert text.index(f"{URL}\n") < positions[0]  # the normal lesson link stays, before the outline
    assert positions[-1] < text.index("Why: R.")


def test_a_lesson_without_sections_says_so_in_the_terminal():
    text = render(shown([]))

    assert f"{URL}\n   No sections listed for this lesson.\n   Why: R." in text


def test_the_app_lists_every_section_in_order_as_a_time_link_and_a_plain_title():
    text = render_markdown(shown(SECTIONS))

    lines = [
        f"[0:00]({URL}&t=0s) Intro  \n",
        f"[1:35]({URL}&t=95s) The lick slowly  \n",
        f"[1:02:05]({URL}&t=3725s) Full speed  \n",
    ]
    positions = [text.index(line) for line in lines]
    assert positions == sorted(positions)
    assert text.index(f"<{URL}>  \n") < positions[0]  # the normal lesson link stays
    assert positions[-1] < text.index("Why: R.")


def test_section_titles_in_the_app_are_plain_text_not_links_or_formatting():
    text = render_markdown(shown([{"start_time": 5, "title": "[lick](http://evil.example) *now*"}]))

    assert f"[0:05]({URL}&t=5s) \\[lick\\]\\(http://evil.example\\) \\*now\\*  \n" in text
    assert "[lick](http://evil.example)" not in text


def test_a_lesson_without_sections_says_so_in_the_app():
    text = render_markdown(shown([]))

    assert f"<{URL}>  \n   No sections listed for this lesson.  \n   Why: R." in text
