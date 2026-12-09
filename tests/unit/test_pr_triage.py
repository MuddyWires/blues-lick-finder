"""The PR triage rules, tested through decide() with the real rules file. No network."""

from pathlib import Path

import pytest

from scripts.pr_triage import (
    AUTO,
    MARKER,
    REVIEW,
    Decision,
    FileChange,
    PullRequest,
    comment_body,
    decide,
    label_changes,
    load_rules,
    lock_changes,
    matches,
    update_type,
)

RULES = load_rules(Path(__file__).parents[2] / ".github" / "pr-rules.toml")
BOT = "dependabot[bot]"


def human(*files, body="Why this change.", title="A change"):
    return PullRequest("someone", "feature", title, body, list(files))


def bot(title, branch="dependabot/uv/x", files=None, authors=None, body=""):
    files = files or [
        FileChange("pyproject.toml", additions=1, deletions=1),
        FileChange("uv.lock", additions=40, deletions=40),
    ]
    return PullRequest(BOT, branch, title, body, files, authors or [BOT])


def f(path, lines=1, status="modified", patch=None):
    return FileChange(path, status, lines, 0, patch)


# ---------- human PRs ----------


def test_small_docs_change_auto_merges():
    d = decide(human(f("docs/data.md", 5), f("README.md", 2)), RULES)
    assert d.verdict == AUTO and d.labels == [AUTO] and d.reasons == []


def test_docs_plus_code_needs_review():
    d = decide(human(f("docs/data.md"), f("lick_finder/business/lessons.py")), RULES)
    assert d.verdict == REVIEW
    assert any("allowlist" in r and "lessons.py" in r for r in d.reasons)


@pytest.mark.parametrize("path", ["CLAUDE.md", "docs/CLAUDE.md", "AGENTS.md", ".claude/x.md"])
def test_agent_instruction_files_beat_the_allowlist(path):
    d = decide(human(f(path)), RULES)
    assert d.verdict == REVIEW and any("AI agents" in r for r in d.reasons)


def test_agent_code_needs_review_and_test_llm():
    d = decide(human(f("lick_finder/agent/tools.py")), RULES)
    assert d.verdict == REVIEW and "needs:test-llm" in d.labels


def test_presentation_code_needs_review_but_not_test_llm():
    d = decide(human(f("lick_finder/agent/present.py")), RULES)
    assert d.verdict == REVIEW and "needs:test-llm" not in d.labels


def test_triage_files_themselves_need_review_and_are_infra():
    d = decide(human(f(".github/pr-rules.toml"), f("scripts/pr_triage.py")), RULES)
    assert d.verdict == REVIEW and "area:infra" in d.labels


def test_sample_data_readme_is_data_not_docs():
    d = decide(human(f("data/sample/README.md")), RULES)
    assert d.verdict == REVIEW and "area:data" in d.labels


def test_large_pr_is_labelled_and_reviewed():
    d = decide(human(f("lick_finder/business/a.py", 400)), RULES)
    assert "size:large" in d.labels and any("large" in r for r in d.reasons)


def test_many_files_count_as_large():
    d = decide(human(*[f(f"docs/p{i}.md") for i in range(11)]), RULES)
    assert "size:large" in d.labels


def test_uv_lock_is_not_counted_for_size():
    d = decide(human(f("uv.lock", 5000)), RULES)
    assert "size:large" not in d.labels


def test_docs_over_the_auto_merge_limit_need_review():
    d = decide(human(f("docs/data.md", 150)), RULES)
    assert d.verdict == REVIEW and any("auto-merge limit" in r for r in d.reasons)


def test_renames_and_deletes_need_review():
    d = decide(human(f("docs/old.md", status="renamed")), RULES)
    assert d.verdict == REVIEW and any("renames or deletes" in r for r in d.reasons)


def test_removing_a_test_needs_review():
    patch = "-def test_one():\n-    assert True\n"
    d = decide(human(f("tests/unit/test_x.py", patch=patch)), RULES)
    assert any("removes tests" in r for r in d.reasons)


def test_adding_a_suppression_needs_review():
    patch = "+import os  # noqa: F401\n"
    d = decide(human(f("lick_finder/business/a.py", patch=patch)), RULES)
    assert any("# noqa" in r for r in d.reasons)


def test_binary_files_need_review():
    d = decide(human(f("docs/images/demo.gif")), RULES)
    assert d.verdict == REVIEW and any("binary" in r for r in d.reasons)


def test_empty_description_needs_review():
    d = decide(human(f("docs/data.md"), body="  "), RULES)
    assert d.verdict == REVIEW and "the description is empty" in d.reasons


def test_openai_bump_in_pyproject_needs_test_llm():
    patch = '+    "openai>=3.60",\n'
    d = decide(human(f("pyproject.toml", patch=patch)), RULES)
    assert "needs:test-llm" in d.labels


def test_exactly_one_triage_label():
    for pr in [human(f("docs/a.md")), human(f("lick_finder/agent/a.py", 500))]:
        d = decide(pr, RULES)
        assert [x for x in d.labels if x.startswith("triage:")] == [d.verdict]


# ---------- Dependabot ----------


def test_dependabot_patch_auto_merges():
    d = decide(bot("Bump numpy from 2.5.3 to 2.5.5"), RULES)
    assert d.verdict == AUTO and d.reasons == []


def test_dependabot_minor_needs_review():
    d = decide(bot("Bump logfire from 5.1.1 to 5.6.0"), RULES)
    assert d.verdict == REVIEW and any("minor bump" in r for r in d.reasons)


def test_dependabot_agent_dependency_needs_test_llm():
    d = decide(bot("Bump pydantic-ai from 2.70.0 to 2.74.0"), RULES)
    assert d.verdict == REVIEW and "needs:test-llm" in d.labels


def test_dependabot_yt_dlp_is_always_reviewed():
    d = decide(bot("Bump yt-dlp from 2026.11.23 to 2026.11.24"), RULES)
    assert d.verdict == REVIEW and any("always reviewed" in r for r in d.reasons)


def test_dependabot_actions_bump_auto_merges_even_major():
    pr = bot(
        "Bump actions/checkout from 4 to 7",
        branch="dependabot/github_actions/x",
        files=[FileChange(".github/workflows/ci.yml", additions=3, deletions=3)],
    )
    assert decide(pr, RULES).verdict == AUTO


def test_dependabot_docker_minor_needs_review():
    pr = bot(
        "Bump python from 3.13-slim to 3.15-slim",
        branch="dependabot/docker/x",
        files=[FileChange("Dockerfile", additions=1, deletions=1)],
    )
    assert decide(pr, RULES).verdict == REVIEW


def test_dependabot_patch_group_auto_merges():
    pr = bot(
        "Bump the patch-updates group with 2 updates",
        body="Bumps the patch-updates group with 2 updates: [numpy](x) and [rich](y).",
    )
    assert decide(pr, RULES).verdict == AUTO


def test_dependabot_pr_with_a_human_commit_needs_review():
    d = decide(bot("Bump numpy from 2.5.3 to 2.5.5", authors=[BOT, "someone"]), RULES)
    assert d.verdict == REVIEW and any("not made by Dependabot" in r for r in d.reasons)


def test_dependabot_pr_touching_other_files_needs_review():
    files = [FileChange("uv.lock", additions=2), FileChange("lick_finder/agent/tools.py")]
    d = decide(bot("Bump numpy from 2.5.3 to 2.5.5", files=files), RULES)
    assert d.verdict == REVIEW and any("outside the dependency files" in r for r in d.reasons)


def test_a_human_cannot_pass_as_dependabot_by_title():
    d = decide(human(f("uv.lock"), title="Bump numpy from 2.5.3 to 2.5.5"), RULES)
    assert d.verdict == REVIEW


# ---------- helpers ----------


@pytest.mark.parametrize(
    "old,new,kind",
    [
        ("2.5.3", "2.5.5", "patch"),
        ("2.70.0", "2.74.0", "minor"),
        ("5.6.0", "6.0.1", "major"),
        ("4", "7", "major"),
        ("3.13-slim", "3.15-slim", "minor"),
        ("x", "y", "unknown"),
    ],
)
def test_update_type(old, new, kind):
    assert update_type(old, new) == kind


def test_path_patterns():
    assert matches("docs/a/b.md", "docs/**")
    assert matches("sub/CLAUDE.md", "CLAUDE.md")  # no "/" in the pattern: any folder
    assert not matches("docs.md", "docs/**")


# ---------- uv.lock ----------

LOCK_PATCH = """@@ -10,7 +10,7 @@
 [[package]]
 name = "openai"
-version = "3.57.0"
+version = "3.65.0"
 source = { registry = "https://pypi.org/simple" }
@@ -40,6 +40,6 @@
 [[package]]
 name = "rich"
-version = "14.0.0"
+version = "14.1.0"
"""


def test_lock_changes_finds_the_package_above_each_change():
    change = FileChange("uv.lock", patch=LOCK_PATCH)
    assert lock_changes(change, {"openai", "pydantic-ai"}) == {"openai"}
    assert lock_changes(change, {"pydantic-ai"}) == set()


def test_uv_lock_bump_of_an_agent_dependency_needs_test_llm():
    d = decide(human(FileChange("uv.lock", additions=1, deletions=1, patch=LOCK_PATCH)), RULES)
    assert "needs:test-llm" in d.labels
    assert any("changes openai" in r for r in d.reasons)


def test_dependency_listed_inside_another_package_is_not_a_change_of_it():
    patch = '@@ -1,4 +1,4 @@\n name = "pydantic-ai-slim"\n-    { name = "openai" },\n+    { name = "openai", marker = "x" },\n'
    assert lock_changes(FileChange("uv.lock", patch=patch), {"openai"}) == set()


# ---------- applying ----------


def test_label_changes_only_touch_the_scripts_own_labels():
    add, remove = label_changes(
        current=["triage:auto-merge-ok", "size:large", "dependencies", "my-own-label"],
        wanted=["triage:needs-review", "needs:test-llm"],
    )
    assert add == ["needs:test-llm", "triage:needs-review"]
    assert remove == ["size:large", "triage:auto-merge-ok"]


def test_label_changes_nothing_to_do():
    assert label_changes(["triage:needs-review"], ["triage:needs-review"]) == ([], [])


def test_comment_starts_with_the_marker_and_lists_reasons():
    body = comment_body(Decision(REVIEW, [REVIEW], ["touches a.py (why)"]))
    assert body.startswith(MARKER) and "needs-review" in body and "- touches a.py (why)" in body


def test_comment_neutralises_code_fences_in_file_names():
    body = comment_body(Decision(REVIEW, [REVIEW], ["touches ```evil``` @someone"]))
    inside = body.split("```text", 1)[1].rsplit("```", 1)[0]
    assert "`" not in inside  # a file name cannot close the code block


def test_comment_for_auto_merge_ok():
    assert "No review reasons" in comment_body(Decision(AUTO, [AUTO], []))
