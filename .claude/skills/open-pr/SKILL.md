---
name: open-pr
description: How to take a change in this repo from branch to pull request — branch, checks, commit, local triage, push, PR description, and what to verify after opening. Use whenever making a change that will become a PR, or when asked to commit, push, open a PR or "ship" work here.
---

# Opening a pull request in blues-lick-finder

Follow these steps in order. Ask before every step marked **(ask)**.

## 1. Branch

- Start from an up-to-date `main`: `git switch main && git pull --ff-only`.
- Create a short, descriptive branch: `git switch -c <what-it-does>` (for example `triage-fixes`, `deps-december`).
- One concern per branch. If the work mixes a refactor, a feature, a dependency change or docs, split it (see `docs/contributing.md`).

## 2. Make and check the change

- Show the diff before editing code, and wait for approval.
- Run `uv run ruff check .`, `uv run ruff format --check .` and `uv run pytest -q`. All must pass.
- If the change touches `lick_finder/agent/`, the prompt, or `pydantic-ai` / `openai` (in `pyproject.toml` or `uv.lock`), run `make test-llm` and note the result and cost.
- If it can change agent behaviour or search results, run the matching eval (`make eval`, `make retrieval`, `make judge`) and keep the key numbers.

## 3. Commit (ask)

- Plain subject line saying what changed; a body only if the why isn't obvious.
- End with the `Co-Authored-By:` line for Claude.
- Stage files by name; never commit `.env`, gitignored files, or unrelated untracked files.

## 4. Triage locally

- Run `uv run python -m scripts.pr_triage --commits main..HEAD`.
- Read the verdict and reasons. If it says `size:large`, consider splitting before pushing.

## 5. Push and open the PR (ask)

- `git push -u origin <branch>`. The local pre-push hook may block private content: fix the content, don't bypass the hook.
- `gh pr create --base main --head <branch>` with a description that has:
  - **What and why**: a few sentences.
  - **Tests**: what ran and the results (including `make test-llm` cost if run).
  - **Not verified**: anything that couldn't be checked yet. Say so plainly.
  - **Triage**: the local verdict from step 4.
  - **Checklist**: the template's items, ticked honestly (leave unticked what isn't true, with a note).
  - End with the Claude Code line.

## 6. After opening

- Wait for CI: `gh pr checks <n> --watch`. `lint`, `test` and `docker` must pass.
- Check the bot's triage labels and comment match the local verdict. If they differ, report it.
- Report the PR link, the checks and the triage verdict to the maintainer.
- **Never merge.** The maintainer reviews and clicks "Squash and merge".

## After the merge

- `git switch main && git pull --ff-only`, then delete the local branch (`git branch -d <branch>`). GitHub deletes the remote branch automatically.
