"""The bundled demo data in data/sample/ must work with no API key and no index step."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from lick_finder.integrations import catalog_import
from lick_finder.integrations.catalog import read_documents
from lick_finder.integrations.db import db_path, get_engine
from lick_finder.integrations.embeddings import chunk_vectors
from lick_finder.integrations.search import make_chunks

SAMPLE = Path(__file__).parents[3] / "data" / "sample"


def lessons():
    return json.loads((SAMPLE / "lessons.json").read_text())


def test_the_sample_holds_summaries_and_no_text_from_the_videos():
    docs = lessons()

    assert 20 <= len(docs) <= 60
    assert all(d["comments"] == [] and d["chapters"] == [] for d in docs)
    assert all(d["description"] == "" for d in docs)
    # The `transcript` field holds a short summary written for the demo, not transcript text.
    assert all(0 < len(d["transcript"]) <= 1200 for d in docs)


def test_every_sample_lesson_has_a_level():
    levels = json.loads((SAMPLE / "levels.json").read_text())

    assert {d["video_id"] for d in lessons()} <= set(levels)


def sample_database(folder):
    """The sample folder's database, built the way `make db` builds it."""
    for name in ("lessons.json", "levels.json"):
        shutil.copy(SAMPLE / name, folder / name)
    catalog_import.main(folder)
    return get_engine(db_path(folder))


def test_the_sample_engine_builds_from_the_database_with_no_api_call(tmp_path):
    chunks = make_chunks(read_documents(sample_database(tmp_path)))

    vectors = chunk_vectors(
        chunks, SAMPLE / "chunk_embeddings.npz"
    )  # raises IndexNotBuilt if any is missing: the chunks must match the ones embedded

    assert len(vectors) == len(chunks) > 0


def test_search_documents_carry_each_lessons_level_and_link(tmp_path):
    levels = json.loads((SAMPLE / "levels.json").read_text())

    docs = read_documents(sample_database(tmp_path))

    assert [d["video_id"] for d in docs] == [d["video_id"] for d in lessons()]
    for doc in docs:
        assert doc["level"] == levels[doc["video_id"]]["level"]
        assert doc["url"] == f"https://www.youtube.com/watch?v={doc['video_id']}"


def test_search_documents_carry_each_lessons_comments_in_order(tmp_path):
    (tmp_path / "lessons.json").write_text(
        json.dumps(
            [
                {
                    "video_id": "a",
                    "title": "Hide Away",
                    "transcript": "slow bends",
                    "comments": [
                        {"text": "Great tone", "likes": 12},
                        {"text": "Thanks!", "likes": 3},
                    ],
                },
                {"video_id": "b", "title": "Box licks", "transcript": "the box", "comments": []},
            ]
        )
    )
    (tmp_path / "levels.json").write_text("{}")
    catalog_import.main(tmp_path)

    docs = read_documents(get_engine(db_path(tmp_path)))

    assert [d["comments"] for d in docs] == [
        [{"text": "Great tone", "likes": 12}, {"text": "Thanks!", "likes": 3}],
        [],
    ]


# Every field a search result carries. The agent reads all of them (it quotes
# comments, for one), so a new search method must return exactly these.
SEARCH_RESULT_FIELDS = {
    "video_id", "title", "channel", "description", "tags", "duration_sec",
    "view_count", "topic", "url", "level", "comments", "content", "start",
}  # fmt: skip


def test_search_results_carry_every_field_the_agent_reads(tmp_path):
    sample_database(tmp_path)
    shutil.copy(SAMPLE / "chunk_embeddings.npz", tmp_path / "chunk_embeddings.npz")
    code = (
        "import json; from lick_finder.integrations.search import search; "
        "print(json.dumps([sorted(r) for r in search('blues shuffle', method='tfidf')]))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code],
        env={"LICK_DATA_DIR": str(tmp_path), "PATH": "", "PYTHONPATH": str(Path(__file__).parents[3])},
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip

    results = json.loads(out)
    assert results
    assert all(set(fields) == SEARCH_RESULT_FIELDS for fields in results)


def test_lick_data_dir_points_the_app_at_another_folder(tmp_path):
    code = (
        "from lick_finder.paths import DATA_DIR, LEVELS_PATH; print(DATA_DIR); print(LEVELS_PATH)"
    )
    out = subprocess.run(
        [sys.executable, "-c", code],
        env={"LICK_DATA_DIR": str(tmp_path), "PATH": "", "PYTHONPATH": str(Path(__file__).parents[3])},
        capture_output=True, text=True, check=True,
    ).stdout.split()  # fmt: skip

    assert out == [str(tmp_path.resolve()), str(tmp_path.resolve() / "levels.json")]
