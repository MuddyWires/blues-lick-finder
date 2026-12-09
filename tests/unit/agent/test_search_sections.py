"""What the model sees of a lesson's sections in search results: numbered titles
only. No start times, so it cannot copy a time into its answer; it names a
section by its number instead."""

from lick_finder.agent import LickFinderTools
from lick_finder.business.lessons import LessonStore

from .helpers import fake_ctx

CHAPTERS = [
    {"start_time": 0, "title": "Intro", "end_time": 60},
    {"start_time": 95, "title": "The lick slowly", "end_time": 300},
]
# Search results carry the raw chapters as text, the way the index stores them.
RESULTS = [
    {
        "video_id": "abc",
        "title": "Hide Away",
        "description": "Tab below. 0:00 Intro 1:35 The lick slowly 1:02:05 Outro",
        "chapters": str(CHAPTERS),
    },
    {"video_id": "bare", "title": "No sections", "chapters": "[]"},
]


def search_results(tmp_path):
    (tmp_path / "topics.txt").write_text("")
    tools = LickFinderTools(
        practice_log_path=tmp_path / "log.json",
        topics_path=tmp_path / "topics.txt",
        search_fn=lambda query, level=None: RESULTS,
        store=LessonStore(
            [
                {"video_id": "abc", "chapters": CHAPTERS},
                {"video_id": "bare", "chapters": []},
            ],
            {},
        ),
    )
    return tools.search_lessons(fake_ctx(), "hide away")


def test_each_result_lists_its_sections_as_numbered_titles(tmp_path):
    abc, bare = search_results(tmp_path)

    assert abc["sections"] == [
        {"number": 1, "title": "Intro"},
        {"number": 2, "title": "The lick slowly"},
    ]
    assert bare["sections"] == []
    assert abc["title"] == "Hide Away"  # the rest of the result is unchanged


def test_results_show_no_section_start_times(tmp_path):
    shown = str(search_results(tmp_path))

    assert "chapters" not in shown
    assert "start_time" not in shown and "95" not in shown


def test_times_in_a_description_are_taken_out_and_the_rest_kept(tmp_path):
    abc, _ = search_results(tmp_path)

    assert abc["description"] == "Tab below. Intro The lick slowly Outro"
