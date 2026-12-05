"""Decide whether a pull request can merge itself or needs a review.

    uv run python -m scripts.pr_triage --pr 14          # a PR on GitHub
    uv run python -m scripts.pr_triage --pr 14 --apply  # also set its labels and comment
    uv run python -m scripts.pr_triage --commits A..B   # local commits as a stand-in PR
    uv run python -m scripts.pr_triage --ensure-labels  # create or update the labels

All decisions live in decide(), a pure function of the PR and the rules in
.github/pr-rules.toml. Everything else only fetches data or prints. The script
never runs code from the PR it judges.
"""

import argparse
import json
import os
import re
import subprocess
import tomllib
import urllib.parse
from dataclasses import asdict, dataclass, field
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

RULES_PATH = ".github/pr-rules.toml"
AUTO, REVIEW = "triage:auto-merge-ok", "triage:needs-review"


@dataclass
class FileChange:
    path: str
    status: str = "modified"  # added, modified, removed, renamed
    additions: int = 0
    deletions: int = 0
    patch: str | None = None  # unified diff of this file, if known


@dataclass
class PullRequest:
    author: str
    branch: str
    title: str
    body: str
    files: list[FileChange]
    commit_authors: list[str] = field(default_factory=list)


@dataclass
class Decision:
    verdict: str  # AUTO or REVIEW
    labels: list[str]  # the verdict first, then action labels
    reasons: list[str]


def load_rules(path=RULES_PATH):
    with open(path, "rb") as f:
        return tomllib.load(f)


def matches(path, pattern):
    """Patterns with a "/" match the full path; others match the file name anywhere."""
    if "/" in pattern:
        return fnmatchcase(path, pattern)
    return fnmatchcase(PurePosixPath(path).name, pattern)


def matches_any(path, patterns):
    return any(matches(path, p) for p in patterns)


def added_lines(change):
    return [
        line[1:]
        for line in (change.patch or "").splitlines()
        if line.startswith("+") and not line.startswith("+++")
    ]


def removed_lines(change):
    return [
        line[1:]
        for line in (change.patch or "").splitlines()
        if line.startswith("-") and not line.startswith("---")
    ]


def short_list(items, limit=3):
    items = list(items)
    more = f" (+{len(items) - limit} more)" if len(items) > limit else ""
    return ", ".join(items[:limit]) + more


# ---------- Dependabot ----------

BUMP = re.compile(r"^Bump (?P<dep>\S+) from (?P<old>\S+) to (?P<new>\S+)")
GROUP = re.compile(r"^Bump the (?P<group>\S+) group")


def version_parts(version):
    return [int(n) for n in re.findall(r"\d+", version.split("-")[0])]


def update_type(old, new):
    """ "major", "minor" or "patch" from the first version part that changed."""
    a, b = version_parts(old), version_parts(new)
    if not a or not b:
        return "unknown"
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return ("major", "minor", "patch")[min(i, 2)]
    return "patch"


def dependabot_update(pr, rules):
    """(ecosystem, dependency names, update type) from the branch and title."""
    parts = pr.branch.split("/")
    ecosystem = parts[1] if len(parts) > 1 and parts[0] == "dependabot" else "unknown"
    if m := BUMP.match(pr.title):
        return ecosystem, [m["dep"]], update_type(m["old"], m["new"])
    if m := GROUP.match(pr.title):
        kind = "patch" if m["group"] in rules["dependabot"]["patch_groups"] else "unknown"
        deps = re.findall(r"Bumps? \[?([\w.-]+)\]?", pr.body)  # names listed in the body
        return ecosystem, deps, kind
    return ecosystem, [], "unknown"


def decide_dependabot(pr, rules):
    dep_rules = rules["dependabot"]
    ecosystem, deps, kind = dependabot_update(pr, rules)
    reasons = []

    others = sorted({a for a in pr.commit_authors if a != dep_rules["login"]})
    if others:
        reasons.append(f"has commits not made by Dependabot ({short_list(others)})")
    outside = [f.path for f in pr.files if not matches_any(f.path, dep_rules["dependency_files"])]
    if outside:
        reasons.append(f"touches files outside the dependency files: {short_list(outside)}")
    never = [d for d in deps if d in dep_rules["never_auto"]]
    if never:
        reasons.append(f"{short_list(never)} is always reviewed by hand")
    if ecosystem not in dep_rules["auto_ecosystems"] and kind not in dep_rules["auto_update_types"]:
        reasons.append(f"{kind} bump of {short_list(deps) or 'unknown dependencies'}")

    labels = []
    if any(d in rules["labels"]["test_llm_dependencies"] for d in deps):
        labels.append("needs:test-llm")
        reasons.append(f"bumps {short_list(deps)}: run make test-llm")
    return reasons, labels


# ---------- human PRs ----------


def lock_changes(change, names):
    """Packages from `names` whose entry changes in a uv.lock diff.

    Relies on the diff's context lines: each changed line is attributed to the
    nearest `name = "..."` above it within the same hunk.
    """
    found, current = set(), None
    for line in (change.patch or "").splitlines():
        if line.startswith("@@"):
            current = None
            continue
        text = line[1:].strip()
        if text == "[[package]]":
            current = None
        elif m := re.match(r'name = "([^"]+)"', text):
            current = m[1]
        elif line[:1] in ("+", "-") and not line.startswith(("+++", "---")):
            if current in names:
                found.add(current)
    return found


def decide_human(pr, rules):
    size, review, label_rules = rules["size"], rules["review"], rules["labels"]
    reasons, labels = [], []
    counted = [f for f in pr.files if not matches_any(f.path, size["not_counted"])]
    lines = sum(f.additions + f.deletions for f in counted)

    by_why = {}  # one reason per rule, listing its files
    for f in pr.files:
        for rule in review["paths"]:
            if matches(f.path, rule["pattern"]):
                by_why.setdefault(rule["why"], []).append(f.path)
                break
    reasons += [f"touches {short_list(paths)} ({why})" for why, paths in by_why.items()]

    if lines > size["large_lines"] or len(counted) > size["large_files"]:
        labels.append("size:large")
        reasons.append(f"large: {lines} changed lines in {len(counted)} files; consider splitting")

    moved = [f.path for f in pr.files if f.status in ("renamed", "removed")]
    if moved:
        reasons.append(f"renames or deletes files: {short_list(moved)}")

    for f in pr.files:
        if not f.path.startswith("tests/"):
            continue
        if f.status == "removed":
            reasons.append(f"deletes a test file: {f.path}")
        elif sum("def test_" in x for x in removed_lines(f)) > sum(
            "def test_" in x for x in added_lines(f)
        ):
            reasons.append(f"removes tests in {f.path}")

    own_files = {RULES_PATH, "scripts/pr_triage.py", "tests/unit/test_pr_triage.py"}
    for f in pr.files:
        if f.path in own_files:
            continue  # these files list the markers themselves
        found = [s for s in review["suppressions"] if any(s in x for x in added_lines(f))]
        if found:
            reasons.append(f"adds {short_list(found)} in {f.path}")

    binaries = [
        f.path
        for f in pr.files
        if f.status != "removed" and PurePosixPath(f.path).suffix in review["binary_extensions"]
    ]
    if binaries:
        reasons.append(f"adds or changes binary files: {short_list(binaries)}")

    if not pr.body.strip():
        reasons.append("the description is empty")

    if not reasons:
        off_list = [
            f.path for f in pr.files if not matches_any(f.path, rules["auto_merge"]["paths"])
        ]
        if off_list:
            reasons.append(f"not on the auto-merge allowlist: {short_list(off_list)}")
        elif lines > size["auto_merge_max_lines"]:
            reasons.append(f"{lines} changed lines, over the auto-merge limit")

    paths = [f.path for f in pr.files]
    llm_deps = set(label_rules["test_llm_dependencies"])
    dep_lines = [x for f in pr.files if f.path == "pyproject.toml" for x in added_lines(f)]
    changed_deps = {d for d in llm_deps if any(d in x for x in dep_lines)}
    for f in pr.files:
        if matches(f.path, "uv.lock"):
            changed_deps |= lock_changes(f, llm_deps)
    if changed_deps:
        reasons.append(f"changes {short_list(sorted(changed_deps))}: run make test-llm")
    if changed_deps or any(matches_any(p, label_rules["test_llm_paths"]) for p in paths):
        labels.append("needs:test-llm")
    if any(matches_any(p, label_rules["infra_paths"]) for p in paths):
        labels.append("area:infra")
    if any(matches_any(p, label_rules["data_paths"]) for p in paths):
        labels.append("area:data")
    return reasons, labels


def decide(pr, rules):
    """The whole triage. Pure: no network, no files, no GitHub."""
    if pr.author == rules["dependabot"]["login"]:
        reasons, labels = decide_dependabot(pr, rules)
    else:
        reasons, labels = decide_human(pr, rules)
    verdict = REVIEW if reasons else AUTO
    return Decision(verdict, [verdict, *labels], reasons)


# ---------- applying a decision: pure parts ----------

OWNED_PREFIXES = ("triage:", "needs:", "size:", "area:")
MARKER = "<!-- pr-triage -->"


def label_changes(current, wanted):
    """(to add, to remove). Only labels with the script's own prefixes are ever removed."""
    owned = {name for name in current if name.startswith(OWNED_PREFIXES)}
    return sorted(set(wanted) - set(current)), sorted(owned - set(wanted))


def comment_body(decision):
    """The one triage comment. Reasons contain file names from the PR, so they go in a
    code block (no Markdown, no mentions) with fences neutralised."""
    verdict = decision.verdict.removeprefix("triage:")
    lines = [MARKER, f"**Triage: {verdict}**", ""]
    if decision.reasons:
        safe = [r.replace("`", "'")[:300] for r in decision.reasons[:20]]
        lines += ["```text", *[f"- {r}" for r in safe], "```"]
    else:
        lines.append("No review reasons: small, and every file is on the auto-merge allowlist.")
    lines += [
        "",
        "_Advisory only: nothing merges automatically from this yet. "
        "Rules: `.github/pr-rules.toml` on main. Updated on every push._",
    ]
    return "\n".join(lines)


# ---------- fetching (thin, not unit-tested) ----------


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def gh_json(path):
    return json.loads(run("gh", "api", path))


def fetch_pr(repo, number):
    pr = gh_json(f"repos/{repo}/pulls/{number}")
    files, page = [], 1
    while batch := gh_json(f"repos/{repo}/pulls/{number}/files?per_page=100&page={page}"):
        files += batch
        page += 1
    commits = gh_json(f"repos/{repo}/pulls/{number}/commits?per_page=100")
    return PullRequest(
        author=pr["user"]["login"],
        branch=pr["head"]["ref"],
        title=pr["title"],
        body=pr["body"] or "",
        files=[
            FileChange(f["filename"], f["status"], f["additions"], f["deletions"], f.get("patch"))
            for f in files
        ],
        commit_authors=[(c.get("author") or {}).get("login", "unknown") for c in commits],
    )


STATUS = {"A": "added", "M": "modified", "D": "removed", "R": "renamed"}


def local_pr(commit_range):
    """Local commits as a stand-in PR, for backtesting on work pushed straight to main."""
    base, head = commit_range.split("..")
    files = []
    for line in run("git", "diff", "--name-status", "-M", base, head).splitlines():
        status, *paths = line.split("\t")
        path = paths[-1]
        stat = run("git", "diff", "--numstat", "-M", base, head, "--", *paths).split()
        additions, deletions = (0, 0) if not stat or stat[0] == "-" else map(int, stat[:2])
        patch = run("git", "diff", "-M", base, head, "--", *paths)  # 3 context lines, like GitHub
        files.append(
            FileChange(path, STATUS.get(status[0], "modified"), additions, deletions, patch)
        )
    subjects = run("git", "log", "--format=%s", commit_range).splitlines()
    return PullRequest(
        "local", "local", subjects[-1] if subjects else "", "\n".join(subjects), files
    )


def ensure_labels(repo, rules):
    for name, spec in rules["label_colors"].items():
        run(
            "gh",
            "label",
            "create",
            name,
            "--repo",
            repo,
            "--force",
            "--color",
            spec["color"],
            "--description",
            spec["description"],
        )
        print(f"label ready: {name}")


def apply(repo, number, decision):
    """Sync the script's labels and its single comment on the PR."""
    current = [label["name"] for label in gh_json(f"repos/{repo}/issues/{number}/labels")]
    add, remove = label_changes(current, decision.labels)
    if add:
        run(
            "gh",
            "api",
            "-X",
            "POST",
            f"repos/{repo}/issues/{number}/labels",
            *[arg for name in add for arg in ("-f", f"labels[]={name}")],
        )
    for name in remove:
        run(
            "gh",
            "api",
            "-X",
            "DELETE",
            f"repos/{repo}/issues/{number}/labels/{urllib.parse.quote(name, safe='')}",
        )

    me = (
        "github-actions[bot]"
        if os.getenv("GITHUB_ACTIONS")
        else run("gh", "api", "user", "--jq", ".login").strip()
    )
    comments = gh_json(f"repos/{repo}/issues/{number}/comments?per_page=100")
    mine = [c for c in comments if c["user"]["login"] == me and c["body"].startswith(MARKER)]
    body = comment_body(decision)
    if not mine:
        run(
            "gh",
            "api",
            "-X",
            "POST",
            f"repos/{repo}/issues/{number}/comments",
            "-f",
            f"body={body}",
        )
        outcome = "created"
    elif mine[0]["body"] != body:
        run(
            "gh",
            "api",
            "-X",
            "PATCH",
            f"repos/{repo}/issues/comments/{mine[0]['id']}",
            "-f",
            f"body={body}",
        )
        outcome = "updated"
    else:
        outcome = "unchanged"
    print(f"applied: +{add} -{remove}, comment {outcome}")


def current_repo():
    return (
        os.getenv("GITHUB_REPOSITORY")
        or run("gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner").strip()
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--pr", type=int, help="pull request number on GitHub")
    source.add_argument("--commits", help="local range A..B judged as one PR")
    source.add_argument("--ensure-labels", action="store_true")
    parser.add_argument("--rules", default=RULES_PATH)
    parser.add_argument("--json", action="store_true", help="print the decision as JSON")
    parser.add_argument("--apply", action="store_true", help="with --pr: set labels and comment")
    args = parser.parse_args()
    if args.apply and not args.pr:
        parser.error("--apply needs --pr")

    rules = load_rules(args.rules)
    if args.ensure_labels:
        ensure_labels(current_repo(), rules)
        return
    pr = fetch_pr(current_repo(), args.pr) if args.pr else local_pr(args.commits)
    decision = decide(pr, rules)
    if args.apply:
        apply(current_repo(), args.pr, decision)
    if args.json:
        print(json.dumps(asdict(decision)))
    else:
        print("  ".join(decision.labels))
        for reason in decision.reasons:
            print(f"  - {reason}")


if __name__ == "__main__":
    main()
