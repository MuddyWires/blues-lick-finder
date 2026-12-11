"""`make db`: migrate the data folder's database and import the catalog from the
lesson and levels files, through the same entry point `make db` runs."""

import json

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

    assert "2 lessons (2 new), 2 sections" in capsys.readouterr().out
    facts = store(tmp_path).facts("a")
    assert facts.level == "beginner"
    assert [c.title for c in facts.chapters] == ["Intro", "The lick"]


def test_running_it_again_adds_nothing(tmp_path, capsys):
    write_data(tmp_path, LESSONS)
    main(tmp_path)

    main(tmp_path)

    assert "2 lessons (0 new), 2 sections" in capsys.readouterr().out.splitlines()[-1]


def test_a_new_lesson_shows_up_in_an_open_store_without_a_restart(tmp_path):
    write_data(tmp_path, LESSONS[:1])
    main(tmp_path)
    lessons = store(tmp_path)
    assert "b" not in lessons

    write_data(tmp_path, LESSONS)
    main(tmp_path)

    assert "b" in lessons
    assert lessons.facts("b").title == "Box licks"
