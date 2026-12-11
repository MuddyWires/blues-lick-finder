"""The one-off command that copies the old practice log file into the database."""

import json

import pytest

from lick_finder.business import PracticeLog
from lick_finder.integrations.db import get_engine
from lick_finder.integrations.practice_log_import import main
from tests.catalog import catalog_db


def entry(video_id, saved_date, **changes):
    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "song": "Hide Away",
        "technique": "intro",
        "key": "E",
        "level": "beginner",
        "saved_date": saved_date,
        "liked": False,
        "view_count": 0,
        "last_viewed": None,
    } | changes


OLD_LOG = [
    entry("a", "2026-01-01", liked=True, view_count=3, last_viewed="2026-02-01"),
    entry("b", "2026-06-01", song="Pride and Joy", technique="shuffle", key="E", level="unclear"),
]


@pytest.fixture
def folder(tmp_path):
    catalog_db(tmp_path, [{"video_id": v} for v in "abc"])
    return tmp_path


def write_log(folder, entries):
    (folder / "practice_log.json").write_text(json.dumps(entries, indent=2))


def saved(folder):
    return PracticeLog(get_engine(folder / "lick_finder.db")).list(limit=100)


def test_every_entry_is_copied_with_all_its_fields(folder):
    write_log(folder, OLD_LOG)

    assert main(folder) == 2
    assert saved(folder) == [OLD_LOG[1], OLD_LOG[0]]  # newest first


def test_the_old_file_is_left_in_place(folder):
    write_log(folder, OLD_LOG)
    before = (folder / "practice_log.json").read_text()

    main(folder)

    assert (folder / "practice_log.json").read_text() == before


def test_a_second_run_refuses_and_changes_nothing(folder, capsys):
    write_log(folder, OLD_LOG)
    main(folder)
    write_log(folder, [entry("c", "2026-07-01")])

    with pytest.raises(SystemExit) as refused:
        main(folder)

    assert refused.value.code != 0
    assert "already" in capsys.readouterr().err
    assert [e["video_id"] for e in saved(folder)] == ["b", "a"]
    logged = "".join(path.read_text() for path in (folder / "logs").glob("db_import_*.log"))
    assert "2 saved lessons imported" in logged and "already" in logged


def test_a_lesson_listed_twice_fails_the_whole_import(folder, capsys):
    write_log(folder, [entry("a", "2026-01-01"), entry("a", "2026-02-01")])

    with pytest.raises(SystemExit) as failed:
        main(folder)

    assert failed.value.code != 0
    assert "more than once" in capsys.readouterr().err
    assert saved(folder) == []


def test_an_entry_for_a_lesson_not_in_the_catalog_fails_the_whole_import(folder, capsys):
    write_log(folder, [entry("a", "2026-01-01"), entry("gone", "2026-02-01")])

    with pytest.raises(SystemExit) as failed:
        main(folder)

    assert failed.value.code != 0
    assert "gone" in capsys.readouterr().err
    assert saved(folder) == []
