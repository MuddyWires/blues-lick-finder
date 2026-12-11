# RFC: Agent tools for the Blues Lick Finder

- **Status:** Implemented (all seven tools), updated 2026-11-21
- **Date:** 2026-10-07
- **Scope:** Tool design for turning the week 1 RAG pipeline into a tool-calling agent. Code is in `lick_finder/`.

## Summary

Replace the fixed `rag()` pipeline with an agent loop that calls tools. The agent gets six small tools: one to search stored lessons, four to manage a personal practice history, and one to queue new topics for fetching. A seventh, `change_saved_lesson`, is a stub that tells the user delete, edit and un-like aren't supported. The smallest useful version uses three of them: `search_lessons`, `save_lesson`, and `get_history`.

## Motivation

The week 1 notebook (`notebooks/02-rag.ipynb`) always runs the same steps: `search` → `build_prompt` → `llm`. That answers "find me lessons for X", but not the tracker half of the project: remembering which lessons I chose, which ones I liked, and what to practice next. An agent can decide which of these actions a message needs.

In the agent, `rag()` goes away. `search` becomes a tool, and `build_prompt` / `llm` become the agent loop. Ranking lessons by teaching quality stays the LLM's job, guided by the rubric in the system prompt.

## Example requests

These are the messages the agent must handle, chosen by the user:

| | Request | Needs |
|---|---|---|
| a | "Find me the best lesson for the Hide Away intro." | search |
| b | "Easy BB King licks, I'm a beginner." | search filtered by level |
| c | "Show me the lick at the start of the Pride and Joy solo." | search; "Start here" points to the section that teaches the solo |
| f | "What have I saved for string bending?" | history |
| g | "What should I practice today?" | history with views and likes |
| h | "Find more lessons like the one I liked last week." | history (liked) + search |
| — | "Easy mixolydian blues lick." | search; the LLM can explain the theory itself |
| — | "Magic Sam beginner licks." | search; likely not in the data yet, so queue the topic |

Users: only me for now, other people later.

## Proposal: tools

| # | Tool | Description | Inputs → Returns | Priority |
|---|---|---|---|---|
| 1 | `search_lessons` | Searches the stored lessons. The first step for any "find me…" request. | `query`, optional `level` → 5 videos, each with its best transcript chunk, metadata, and comments | Essential |
| 2 | `save_lesson` | Saves a lesson to the practice history, only when the user chooses it ("I'll practice this one"). Rejects duplicates. | `video_id`, `song`, `technique`, `key`, `level` → the saved entry with today's date, or "already saved" | Essential |
| 3 | `get_history` | Lists saved lessons, optionally filtered. Used for f, g, h, and for finding a lesson to replay. | optional `filter` (text or tag), `liked_only`, `limit` → entries with URL, saved date, liked, view count, last viewed; newest first | Essential |
| 4 | `open_lesson` | Replays (revisits) a saved lesson and records the view. | `video_id` → URL and updated view count | Small; needed for g |
| 5 | `like_lesson` | Marks a saved lesson as liked, usually after practicing it. | `video_id` → updated entry | Small; needed for h |
| 6 | `queue_topic` | Adds a search topic to `data/topics.txt` when `search_lessons` finds nothing relevant. | `topic` → "queued" or "already queued" | Nice to have |
| 7 | `change_saved_lesson` | A stub for requests we don't support: delete, edit or un-like a saved lesson. Changes nothing and returns a "not supported yet" message, so the agent can say so plainly instead of guessing. | `video_id`, `action` (delete / edit / unlike) → message | Small |

### How the agent handles "what should I practice today?" (g)

No extra tool. The agent calls `get_history` and infers a suggestion from the saved date, views, and likes:

- saved, never viewed → "you haven't started this one"
- viewed recently, not liked yet → "still learning, keep going"
- liked, not viewed in 2+ weeks → "worth a refresh"

## Design decisions

- **Search and YouTube fetching are separate.** Searching stored data takes milliseconds and always works. Fetching from YouTube takes 1–3 minutes per topic and can be blocked. One combined tool would make every search slow and fragile.
- **New topics are queued, not fetched live.** Waiting minutes in a chat is a bad experience. `queue_topic` appends to `data/topics.txt`, which `youtube_data.py` already reads. Trade-off: a new topic gets no answer in the same conversation, so the agent must say so ("Nothing on Magic Sam yet. I've queued it, try again after the next fetch").
- **Only chosen lessons are saved.** The agent doesn't log every recommendation, so the history reflects what I actually practice.
- **Saving and liking are separate tools.** You save a lesson when you pick it, but only know if you like it after practicing.
- **Replay goes through a tool.** Opening a URL directly would work, but the agent could not record the view, and (g) depends on views.
- **No `user_id` yet.** History lives in one table of the data folder's database (`saved_lesson` in `lick_finder.db`). When other users arrive, `user_id` becomes one extra input on tools 2–5.
- **Search is vector-based by default.** Chunks are embedded with `text-embedding-3-small` (cached in `data/chunk_embeddings.npz`). See "Retrieval" below for the eval.
- **Starting the agent never fetches from YouTube.** It reads the cache only. Fetching is the separate command `python -m lick_finder.integrations.youtube_data`, so the "queue, don't fetch live" decision also holds at startup. It never labels or embeds either: that is `make index` (`lick_finder.integrations.index`), so a question cannot trigger hundreds of OpenAI calls. If the index is missing, `search_lessons` answers with a fixed message instead.

## Alternatives rejected

- **`rank_lessons` tool:** a second LLM call to rank would duplicate what the agent's own LLM already does with the rubric.
- **Separate history tools per filter** (`get_by_song`, `get_by_tag`, …): one `get_history` with an optional filter is enough.
- **`search_lessons` fetching from YouTube on its own:** hides slow, failure-prone work inside what looks like a fast search.
- **`replay_lesson` that only returns a URL:** replaced by `open_lesson`, which also records the view.
- **A "theory" tool for questions like mixolydian:** the LLM can explain theory without a tool.
- **TF-IDF + vector hybrid as the default:** equal-weight fusion scored below vector alone (hit@5 0.58 against 0.64), and down-weighting TF-IDF only matched vector's hit rate (0.64) with a lower MRR (0.43 against 0.48). `tfidf` and `hybrid` stay available as `method=` options.

## Data prerequisites

`level` was the one feature that needed data the fetch code (`lick_finder/integrations/youtube_data.py`) didn't store. It is now done:

| Data | Needed for | Result |
|---|---|---|
| `level` per video (beginner / intermediate / advanced / unclear) | `search_lessons(level=...)`, requests b and "Magic Sam beginner licks" | Labelled offline by `make index`, 10 videos per `gpt-5.4-mini` call (title, tags, start of transcript and comments), cached in `data/levels.json`. 750 lessons: 342 intermediate, 194 beginner, 180 unclear, 34 advanced (about $0.40 for the whole catalog). Unclear lessons stay eligible when a level is requested. |

Times come only from each lesson's sections (the chapters its creator published). Search results show the model each lesson's sections as numbered titles without times; it picks the "Start here" section by number, and code builds the link from the stored start time, so the link always lands on a real section. A number that is not one of the lesson's sections, or names a section whose title only numbers it ("Part 2"), is dropped and the outline is still shown: the model guesses on such titles, so code refuses them. The answer text never states a time.

## Retrieval

Measured on 200 questions an LLM wrote from sampled chunks (`python -m evals.generated`; did the source video land in the top 5?):

| Method | hit@5 | MRR |
|---|---|---|
| tfidf | 0.36 | 0.24 |
| vector (default) | 0.64 | 0.48 |
| hybrid (equal weights) | 0.58 | 0.40 |
| hybrid@0.5 (TF-IDF weighted 0.5) | 0.60 | 0.41 |
| hybrid@0.25 (TF-IDF weighted 0.25) | 0.64 | 0.43 |

A second, hand-written set (`python -m evals.retrieval`: 31 questions, split into dev and a held-out test set) gives a mixed picture: hybrid finds a relevant lesson more often on dev, tfidf on test, and vector has the best MRR on both. The README's Evaluation section has the full table and the reasoning for keeping vector as the default.

A 14-query song-name check (`python -m evals.named`) found no case where TF-IDF helps (hit@5 1.00 for every method). Caveat: the questions are machine-written, so the numbers compare methods and are not absolute accuracy.

## Rollout

1. **Day 1:** `search_lessons`, `save_lesson`, `get_history` (covers a, b once levels exist, c roughly, f, g in a basic form). *Done.*
2. **Next:** `open_lesson` and `like_lesson` (full g and h). *Done.*
3. **Then:** `queue_topic`. *Done.*
4. **In parallel:** compute a level for each video. *Done.*
5. **Also done:** vector search, the `lick_finder/` package, the `python -m lick_finder` chat, and 129 free tests (plus 12 real-model tests).
6. **Later:** the Streamlit app, the evals (scenarios, LLM judge, labeling app, retrieval), Logfire monitoring, Docker and CI. The README covers them.

## Implementation

```
lick_finder/
  agent/          prompt, tools, tool messages (what the model sees)
  business/       practice log, lesson catalog, topic queue (no LLM knowledge)
  integrations/   YouTube fetching, embeddings, level labelling, search, offline index
streamlit_app/    web chat with thumbs up/down feedback
reports/          usage report over the Logfire traces
evals/            scenarios, batch runner, LLM judge, labeling app, retrieval eval
tests/            unit/ (free) and llm/ (real model)
```

- Chat with the agent: `uv run python -m lick_finder`
- Fetch new topics from `data/topics.txt`: `make fetch`, then label and embed them with `make index`
- Run the evals: `make retrieval` (search alone), `make eval` (the agent), `uv run python -m evals.generated 200`, `uv run python -m evals.named`
- Tests: `make test`

After a fetch, run `make index` to label new lessons and embed new chunks (cached on disk). The app never does it.

## Open questions

- How should the agent choose between several valid suggestions for (g)? Start with the three rules above and adjust after real use.
- Should `get_history` also return a lesson's transcript chunk or comments, or only the saved entry? Start with the saved entry only.
- When a FastAPI service arrives: add `user_id` to tools 2–5 and move the JSON log to a small database (today's lock is per process).
- Deep links: revisit only if wanted, and try the chapter-list option first.
- Exact song-name queries are only lightly tested (14 queries). Revisit hybrid search if a real miss shows up.
