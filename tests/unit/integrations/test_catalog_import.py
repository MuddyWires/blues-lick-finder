"""`make db`: migrate the data folder's database and import the catalog from the
lesson and levels files, through the same entry point `make db` runs."""

import json

import pytest

from lick_finder.business import PracticeLog
from lick_finder.business.lessons import LessonStore
from lick_finder.integrations.catalog_import import main
from lick_finder.integrations.db import db_path, get_engine

LESSONS = [
    {
        "video_id": "a",
        "title": "Hide Away",
        "chapters": [
            {"start_time": 0, "title": "Intro", "end_time": 30},
            {"start_time": 30, "title": "The lick", "end_time": 90},
        ],
        "comments": [{"text": "Clear and slow", "likes": 12}, {"text": "Tabs?", "likes": 3}],
    },
    {"video_id": "b", "title": "Box licks", "chapters": []},
]
LEVELS = {"a": {"level": "beginner", "reason": "slow"}}


def write_data(folder, lessons, levels=LEVELS):
    (folder / "lessons.json").write_text(json.dumps(lessons))
    (folder / "levels.json").write_text(json.dumps(levels))


def store(folder):
    return LessonStore(get_engine(db_path(folder)))


def test_the_first_import_prints_the_counts_and_the_lessons_can_be_looked_up(tmp_path, capsys):
    write_data(tmp_path, LESSONS)

    main(tmp_path)

    assert "2 lessons (2 new, 0 updated), 2 sections, 2 comments" in capsys.readouterr().out
    facts = store(tmp_path).facts("a")
    assert facts.level == "beginner"
    assert [c.title for c in facts.chapters] == ["Intro", "The lick"]


def test_running_it_again_adds_nothing(tmp_path, capsys):
    write_data(tmp_path, LESSONS)
    main(tmp_path)
    capsys.readouterr()

    main(tmp_path)

    assert "2 lessons (0 new, 0 updated), 2 sections, 2 comments" in capsys.readouterr().out


def test_a_new_lesson_shows_up_in_an_open_store_without_a_restart(tmp_path):
    write_data(tmp_path, LESSONS[:1])
    main(tmp_path)
    lessons = store(tmp_path)
    assert "b" not in lessons

    write_data(tmp_path, LESSONS)
    main(tmp_path)

    assert "b" in lessons
    assert lessons.facts("b").title == "Box licks"


def test_a_changed_lesson_is_updated_and_its_sections_and_comments_replaced(tmp_path, capsys):
    write_data(tmp_path, LESSONS)
    main(tmp_path)
    changed = {
        "video_id": "a",
        "title": "Hide Away, slowly",
        "chapters": [{"start_time": 0, "title": "Whole tune", "end_time": 120}],
        "comments": [{"text": "Much better", "likes": 5}],
    }
    write_data(tmp_path, [changed, LESSONS[1]], {"a": {"level": "intermediate", "reason": "fast"}})
    capsys.readouterr()

    main(tmp_path)

    assert "2 lessons (0 new, 1 updated), 1 sections, 1 comments" in capsys.readouterr().out
    facts = store(tmp_path).facts("a")
    assert facts.title == "Hide Away, slowly"
    assert facts.level == "intermediate"
    assert [c.title for c in facts.chapters] == ["Whole tune"]


def test_a_lesson_missing_from_the_new_input_stays_and_so_does_its_saved_lesson(tmp_path, capsys):
    write_data(tmp_path, LESSONS)
    main(tmp_path)
    log = PracticeLog(get_engine(db_path(tmp_path)))
    log.add("b", "Box licks", "box", "A", "beginner")
    write_data(tmp_path, LESSONS[:1])
    capsys.readouterr()

    main(tmp_path)

    assert "2 lessons (0 new, 0 updated)" in capsys.readouterr().out
    assert store(tmp_path).facts("b").title == "Box licks"
    assert [entry["video_id"] for entry in log.list()] == ["b"]


def test_a_failing_import_changes_nothing(tmp_path):
    write_data(tmp_path, LESSONS)
    main(tmp_path)
    changed = {**LESSONS[0], "title": "Hide Away, slowly", "chapters": []}
    broken = {"video_id": "c", "comments": [{"text": "Great", "likes": "lots"}]}
    write_data(tmp_path, [changed, broken])

    with pytest.raises(ValueError):
        main(tmp_path)

    facts = store(tmp_path).facts("a")
    assert facts.title == "Hide Away"
    assert [c.title for c in facts.chapters] == ["Intro", "The lick"]


def log_texts(folder):
    return [path.read_text() for path in sorted((folder / "logs").glob("db_import_*.log"))]


def test_each_run_writes_its_counts_to_a_log_file(tmp_path):
    write_data(tmp_path, LESSONS)

    main(tmp_path)

    [log] = log_texts(tmp_path)
    assert "2 lessons (2 new, 0 updated), 2 sections, 2 comments" in log


def test_a_failing_import_logs_the_error_in_full(tmp_path):
    write_data(tmp_path, [{"video_id": "c", "comments": [{"text": "Great", "likes": "lots"}]}])

    with pytest.raises(ValueError):
        main(tmp_path)

    [log] = log_texts(tmp_path)
    assert "Traceback" in log and "ValueError" in log


def test_a_lesson_not_yet_levelled_keeps_the_level_it_has(tmp_path, capsys):
    write_data(tmp_path, LESSONS)
    main(tmp_path)
    write_data(tmp_path, LESSONS, levels={})
    capsys.readouterr()

    main(tmp_path)

    assert "(0 new, 0 updated)" in capsys.readouterr().out
    assert store(tmp_path).facts("a").level == "beginner"


def test_two_runs_in_the_same_second_write_two_log_files(tmp_path):
    write_data(tmp_path, LESSONS)

    main(tmp_path)
    main(tmp_path)

    assert len(log_texts(tmp_path)) == 2
