# Contributing

Back to the [README](../README.md).

Every change goes through a pull request. `main` only moves forward by squash merges.

## Workflow

1. Branch from `main`: `git switch -c short-description`.
2. Keep the PR to one concern. Split refactors, features, dependency changes and docs into separate PRs.
3. Push and open a PR (`gh pr create`). The template's checklist covers size, dependencies, refactors and agent changes.
4. CI runs `lint`, `test` and `docker`. All three must pass before anything merges.
5. Review the diff on the PR's "Files changed" tab. For a second opinion, run `/code-review` in Claude Code.
6. For changes to `lick_finder/agent/`, a prompt, or `pydantic-ai` / `openai`, run `make test-llm` locally first. CI runs only the free tests.
7. Merge with "Squash and merge". The branch is deleted automatically.

## Dependabot

Dependabot opens weekly PRs (`.github/dependabot.yml`). Patch bumps of Python packages are grouped into one PR.

`.github/workflows/dependabot-auto-merge.yml` turns on auto-merge for:

- patch bumps of Python packages and the Docker image
- GitHub Actions bumps

They merge only once the required checks pass. Minor and major bumps of Python packages, and every `yt-dlp` bump, wait for a manual review: they can change behaviour the free tests do not cover.

## GitHub settings

These live in the repository settings, not in the code:

- `main` is protected: changes need a pull request, the checks `lint`, `test` and `docker` must pass, and the rules apply to admins too.
- No approvals are required: a single maintainer cannot approve their own PR.
- Squash merging only. Auto-merge is allowed. Branches are deleted after merge.
- Secret scanning with push protection is on.

The required checks are matched by job name. Renaming a job in `ci.yml` blocks every PR until the branch protection is updated to the new name.

## Local pre-push hook

A pre-push hook checks outgoing commits for private content before they reach GitHub. It lives outside the repository and is enabled for this repository only:

```
git config core.hooksPath ~/.config/git/hooks
```

Run this again after a fresh clone. It is set per repository, not with `--global`, because a global hooks path makes git ignore `.git/hooks/` in every other repository.

## PR triage (advisory)

`.github/workflows/pr-triage.yml` labels every PR and keeps one comment with the reasons. It does not merge anything.

| Label | Meaning |
|---|---|
| `triage:auto-merge-ok` | On the allowlist: small, docs only (or a Dependabot patch or Actions bump). Only Dependabot patch and Actions bumps merge themselves for now. |
| `triage:needs-review` | Anything else; the comment says why |
| `needs:test-llm` | Touches the agent, or changes `pydantic-ai` / `openai`: run `make test-llm` |
| `size:large` | Over 300 changed lines or 10 files (not counting `uv.lock`) |
| `area:infra` | Changes how the repo builds, checks or merges |
| `area:data` | Touches `data/`: check for third-party text |

- The rules are in `.github/pr-rules.toml`. The workflow always reads them, and the script, from `main`, so a PR cannot change what judges it. A change to the rules takes effect after it is merged.
- The script owns only labels with these prefixes, recalculates them on every push, and leaves other labels alone. Adding a triage label by hand changes nothing: labels are never read as input.
- Try it locally: `uv run python -m scripts.pr_triage --pr N`, or `--commits A..B` for local commits. Create the labels once with `--ensure-labels`, and run it again after changing a label's colour or description in the rules.

### The Actions policy it needs

GitHub blocks `pull_request_target` on public repositories by default, because workflows that run a PR's code with write access are a common attack route. This workflow never checks out or runs the PR's code, so the repository allows the event for this one workflow:

- Settings → Actions → Policies → "Allow pr-triage on pull_request_target"
- Enforcement: Active. Target: path `.github/workflows/pr-triage.yml`. Restrict events: `pull_request_target` only. Actors: not restricted.

Without the policy, the run ends in `startup_failure` and the PR gets no labels. If actors are ever restricted, add `dependabot[bot]`, or Dependabot PRs stop being triaged.

### Pausing or removing it

To pause it, disable the workflow in the Actions tab (`gh workflow disable pr-triage`). To remove it, delete the workflow, `scripts/pr_triage.py`, `.github/pr-rules.toml` and the tests in one PR, then delete the Actions policy above. If `triage` ever becomes a required check, remove it from the branch protection first, or every PR will wait for a check that never runs.
