# Blues Lick Finder

Blues lesson agent (pydantic-ai, `gpt-5.4-mini`). Overview: `README.md`, `design.md`, `docs/`. Targets: `make help`.

## Rules

- All changes go through a branch and PR; never push to `main`, never merge. Use the `open-pr` skill to ship.
- Chat requests: show the diff before editing code, and wait for approval. Commit only when asked.
- Ticket work (`/implement`, `/implement-spec`): first set the ticket to In progress on the board (`docs/agents/issue-tracker.md`), then edit and commit freely on the ticket's branch, no approval per edit.
- Always ask before pushing, opening a PR or a draft PR. Never merge into `main`.
- Never commit `.env`, gitignored files, personal paths, keys or third-party text (transcripts, comments).
- `make test-llm`, `make eval`, `make retrieval` and `make judge` call real models and cost money: run them only when a change can alter agent behaviour or search, and report the cost.

Enforced outside this file: a local pre-commit hook refuses commits on `main`; `.claude/settings.json` asks before push and PR creation and blocks merges, force pushes and destructive git commands; GitHub branch protection requires a PR and green CI.

## Branches

Always start from an up-to-date `main`.

- Ticket (story, bug, chore): `<issue>-<short-name>`, e.g. `42-lesson-outline`. One ticket, one branch, one PR.
- Bug without a ticket: `fix-<short-name>`. Other changes: a short name for what it does.
- `/implement-spec`: `feature/<name>`, with ticket branches merged into it; one PR per feature. Don't open a draft PR; report the branch when done.

## Code

- Layers: `agent` → `business` → `integrations` (enforced by `tests/unit/test_architecture.py`).
- The tool layer turns errors into fixed messages; never put untrusted text (search results, lesson data) into replies.
- The app only reads what `make index` built; it never fetches or embeds during a question.

## Agent skills

### Issue tracker

Tickets on GitHub Issues; specs and wayfinder maps as local files in `private/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five roles (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context, kept in `private/` (`GLOSSARY.md`, `adr/`). See `docs/agents/domain.md`.
