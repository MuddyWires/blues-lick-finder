# Data and setup details

Back to the [README](../README.md).



## Sample data

**Just want to try it?** `make demo` (terminal) or `make demo-app` (Streamlit) uses a small bundled dataset in `data/sample/` (36 lessons, each with a short summary of what it teaches instead of transcript text, already indexed), so there is nothing to fetch. It still needs `OPENAI_API_KEY`. In Docker: `LICK_DATA_DIR=/app/data/sample docker compose up --build`. See `data/sample/README.md`.

## Full dataset


The full data files are large and gitignored, so a fresh clone has none. Only `data/topics.txt` (the list of YouTube searches and channels) and the small `data/sample/` set are in the repo.

```
make fetch                  # fetches every topic in data/topics.txt into data/lessons.json
make index                  # labels each lesson's level and embeds the transcript chunks
make db                     # imports the lessons, sections, comments and levels into data/lick_finder.db
```

- Fetching takes 1 to 3 minutes per topic. It uses unofficial tools, so it can be rate-limited or break.
- `make index` is the only step that calls OpenAI to prepare the data. It labels levels 10 lessons per call and embeds chunks in batches of 100, saves as it goes, and skips anything already cached, so a second run costs nothing. For the full catalog it takes a few minutes and costs about $0.40 for levels (see design.md), plus a small amount for embeddings.
- The app and the agent only read what `make index` and `make db` produced: lessons come from the database, never from `lessons.json`. If the index is missing, search answers that it isn't ready and tells you to run `make index`, instead of labelling hundreds of lessons in the middle of a question.
- `make db` is free and safe to re-run: it upgrades the database schema (Alembic migrations), adds new lessons, updates changed ones (replacing their sections and comments) and never deletes one. It runs as one transaction and prints how many lessons are new and updated. Each run of `make db` or `make import-practice-log` is logged to `logs/db_import_<date>_<time>.log` in the data folder; old logs are kept. Lesson lookups read the database on every question, so new lessons show up without restarting the app. Search builds its indexes from the database once, when the app starts, so new lessons show up in search after a restart. Each data folder gets its own database; `make demo` builds the sample one.
- Saved lessons (the practice log) live in the same database, and each one must point at a lesson in the catalog. If you have a practice log from before the database (`practice_log.json`), copy it in once with `make import-practice-log` after `make db`. It refuses to run when lessons are already saved, copies every entry or none, and leaves the file in place as a backup; the app no longer reads it.
- Add your own topics by editing `data/topics.txt`, then run `make fetch`, `make index` and `make db` again. The agent also appends topics there when it queues one.


## Docker

`docker-compose.yml` runs the Streamlit app on http://localhost:8501 (bound to localhost; the app has no login). It reads your `.env` and mounts `./data`, so fetch the data first (`make fetch`, `make index` and `make db`, or `make docker-fetch`, `make docker-index` and `make docker-db` inside Docker). The app upgrades the database schema when it starts. `docker compose up --build` is the same as `make docker-up`. To look at the tables, `make docker-db-browser` serves a read-only database browser on http://localhost:8080 (also localhost only; it starts only with the `tools` profile).


## Notebooks

`notebooks/01-setup.ipynb` is a smoke test that confirms your environment works. Jupyter is its own dependency group: `uv run --group notebooks jupyter notebook`. The earlier RAG and search-evaluation notebooks are kept locally and are not in the repo; their work now lives in `lick_finder/integrations/` and `evals/`.

