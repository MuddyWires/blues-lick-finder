## What and why

<!-- One or two sentences: what changes, and why. -->

Closes #

## Checklist

- [ ] One concern per PR (a refactor, a feature and a docs change are separate PRs)
- [ ] Small: under about 300 changed lines and 10 files, not counting `uv.lock` (otherwise split it)
- [ ] Dependencies: none added or bumped, or the reason is given above
- [ ] Refactor: no behaviour change, or the change is described above
- [ ] Agent, prompt or model changes (`lick_finder/agent/`, `pydantic-ai`, `openai`): ran `make test-llm`
- [ ] README or `docs/` updated if behaviour or setup changed
- [ ] Nothing personal or private added (keys, local paths, transcript text)
