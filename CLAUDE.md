# Blues Lick Finder

Blues lesson agent (pydantic-ai, `gpt-5.4-mini`). Overview: `README.md`, `design.md`, `docs/`. Targets: `make help`.

## Rules

- All changes go through a branch and PR; never push to `main`, never merge. Use the `open-pr` skill.
- Show the diff before editing code, and wait for approval. Commit only when asked; ask before pushing or opening a PR.
- Never commit `.env`, gitignored files, personal paths, keys or third-party text (transcripts, comments).
- `make test-llm`, `make eval`, `make retrieval` and `make judge` call real models and cost money: run them only when a change can alter agent behaviour or search, and report the cost.

## Code

- Layers: `agent` → `business` → `integrations` (enforced by `tests/unit/test_architecture.py`).
- The tool layer turns errors into fixed messages; never put untrusted text (search results, lesson data) into replies.
- The app only reads what `make index` built; it never fetches or embeds during a question.
