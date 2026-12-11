# Issue tracker: GitHub, with specs and wayfinder maps kept private

Tickets for this repo live as GitHub issues. Use the `gh` CLI for all issue operations. Specs and wayfinder maps are local markdown files in `private/` (not tracked by git) and are never posted as issues.

Issues are public. Tickets describe learner-visible behaviour only: no data sourcing, keys, local paths or third-party text, and no text copied from `private/`. Every ticket is a story (`As a … I want … so that …` plus 2–4 "Done when" checks), labelled `story`, `bug` or `chore`, a sub-issue of its `epic`, with Size (S/M/L) and Priority (P0/P1/P2) set on the GitHub project board #1.

## Conventions

- **Create an issue**: `gh issue create --title "..." --body "..."`. Use a heredoc for multi-line bodies.
- **Read an issue**: `gh issue view <number> --json number,title,body,labels,comments`.
- **List issues**: `gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'` with appropriate `--label` and `--state` filters.
- **Make an issue a sub-issue of a parent**: `gh issue create --parent <parent> ...`, or `gh issue edit <parent> --add-sub-issue <child>` afterwards (`gh` 2.94+). Older `gh`: `gh api --method POST repos/<owner>/<repo>/issues/<parent>/sub_issues -F sub_issue_id=<child-db-id>` (database id, as in **Blocking** below).
- **Blocking**: GitHub's native issue dependencies: `gh api --method POST repos/<owner>/<repo>/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`, where `<blocker-db-id>` is `gh api repos/<owner>/<repo>/issues/<n> --jq .id`. Fallback: a `Blocked by: #<n>` line at the top of the body.
- **Comment on an issue**: `gh issue comment <number> --body "..."`
- **Apply / remove labels**: `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **Board status** (project #1, Status field): move the ticket to `In progress` when work on it starts (`/implement`, `/implement-spec`), and to `In review` when its PR opens. Use `gh project item-list 1 --owner <owner>` to find the item and `gh project item-edit` to set the field.
- **Close**: `gh issue close <number> --comment "..."`

Infer the repo from `git remote -v`; `gh` does this automatically when run inside a clone.

## Pull requests as a triage surface

**PRs as a request surface: no.** _(Set to `yes` if this repo treats external PRs as feature requests; `/triage` reads this flag.)_

## When a skill says "publish to the issue tracker"

- **A spec** (`/to-spec`): write it to `private/specs/<feature-slug>.md`. Never post it as an issue; apply no label.
- **Tickets** (`/to-tickets`, `/triage`): draft them in chat first and wait for the user's approval, then create GitHub issues as above.
- **Blocking edges for tickets that move data**: before setting blockers, search the code for every reader of the data a ticket moves. A ticket that changes one of those readers is blocked by the ticket that moves its data.

## When a skill says "fetch the relevant ticket"

Read it as in **Read an issue** above. A spec is read from `private/specs/`. `private/` is untracked, so a worktree has none: read it from the main checkout at `$(git rev-parse --path-format=absolute --git-common-dir)/../private/`.

## Wayfinding operations

Used by `/wayfinder`. Maps hold open decisions, which may touch data sourcing, so they stay local in `private/wayfinder/<effort>/`, never as issues.

- **Map**: `private/wayfinder/<effort>/map.md` (the Notes / Decisions-so-far / Fog body).
- **Child ticket**: `private/wayfinder/<effort>/issues/NN-<slug>.md`, numbered from `01`, with the question in the body. A `Type:` line records the ticket type (`research`/`prototype`/`grilling`/`task`); a `Status:` line records `claimed`/`resolved`.
- **Blocking**: a `Blocked by: NN, NN` line near the top. A ticket is unblocked when every file it lists is `resolved`.
- **Frontier**: scan `private/wayfinder/<effort>/issues/` for files that are open, unblocked, and unclaimed; first by number wins.
- **Claim**: set `Status: claimed` and save before any work.
- **Resolve**: append the answer under an `## Answer` heading, set `Status: resolved`, then append a context pointer (gist + link) to the map's Decisions-so-far in `map.md`.
