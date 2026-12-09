---
name: open-pr
description: How to ship a change in this repo once the work is on a branch — checks, commit, local triage, push, PR description, and what to verify after opening. Use after /implement or /implement-spec, or when asked to commit, push, open a PR or "ship" work here.
---

# Shipping a pull request in blues-lick-finder

Branch naming and when to show diffs or commit are in `CLAUDE.md`. This skill starts once the work is on a branch. Ask before every step marked **(ask)**.

## 1. Check the change

- Run `uv run ruff check .`, `uv run ruff format --check .` and `uv run pytest -q`. All must pass.
- If the change touches `lick_finder/agent/`, the prompt, or `pydantic-ai` / `openai` (in `pyproject.toml` or `uv.lock`), run `make test-llm` and note the result and cost.
- If it can change agent behaviour or search results, run the matching eval (`make eval`, `make retrieval`, `make judge`) and keep the key numbers.
- One concern per branch. If the work mixes a refactor, a feature, a dependency change or docs, split it (see `docs/contributing.md`).

## 2. Commit

- Ask first for chat requests; in ticket work the commits may already exist (see `CLAUDE.md`).
- Plain subject line saying what changed; a body only if the why isn't obvious.
- No `Co-Authored-By:` trailer or other Claude attribution.
- Stage files by name; never commit `.env`, gitignored files, or unrelated untracked files.

## 3. Triage locally

- Run `uv run python -m scripts.pr_triage --commits main..HEAD`.
- Read the verdict and reasons. If it says `size:large`, consider splitting before pushing.

## 4. Push and open the PR (ask)

- `git push -u origin <branch>`. The local pre-push hook may block private content: fix the content, don't bypass the hook.
- `gh pr create --base main --head <branch>` with a description that has:
  - **What and why**: a few sentences. `Closes #N` (or `Part of #N`) when there is a ticket.
  - **Tests**: what ran and the results (including `make test-llm` cost if run).
  - **Review**: if a code review ran (e.g. at the end of `/implement`), what it found and what was fixed or left; otherwise "none".
  - **Not verified**: anything that couldn't be checked yet. Say so plainly.
  - **Triage**: the local verdict from step 3.
  - **Checklist**: the template's items, ticked honestly (leave unticked what isn't true, with a note).
  - No "Generated with Claude Code" line or other Claude attribution.

## 5. After opening

- Wait for CI: `gh pr checks <n> --watch`. `lint`, `test` and `docker` must pass.
- Check the bot's triage labels and comment match the local verdict. If they differ, report it.
- If the PR closes a ticket, move the ticket to `In review` on the board (see **Board status** in `docs/agents/issue-tracker.md`).
- Report the PR link, the checks and the triage verdict to the maintainer.
- **Never merge.** The maintainer reviews and clicks "Squash and merge".

## After the merge

- `git switch main && git pull --ff-only`, then `git branch -d <branch>`. A squash merge makes git call the branch unmerged: check the PR is merged, then ask the maintainer to run `git branch -D <branch>` (the guardrail hook blocks it for Claude). GitHub deletes the remote branch automatically.
