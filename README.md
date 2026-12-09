# Blues Lick Finder

An agent that finds well-taught blues guitar lessons for a song or technique, ranks them by teaching quality, and keeps a practice log of the lessons you pick.

[![Demo: ask for beginner BB King lessons, save one, get a practice suggestion, off-topic question declined](docs/images/demo.gif)](docs/media/demo.mp4)

*35-second demo on the bundled sample data. [Watch the MP4](docs/media/demo.mp4).*

## Why

Searching for a blues lesson usually means sifting through popular results to find one that actually teaches well, and nothing remembers which you chose or what to practice next. Blues Lick Finder searches transcripts of 750 lessons, ranks results on teaching quality (clear breakdown, slow demonstration, tab detail, the "why" behind the lick), and tracks your practice.

## Features

- **Ask in plain language:** "best lesson for the Hide Away intro", "easy BB King licks, I'm a beginner".
- **Practice log:** save, replay and like lessons; ask "what should I practice today?".
- **Grounded answers:** every recommended lesson is checked against the lesson data; titles, channels and links come from the data, never from the model.
- **Stays on topic:** off-topic questions are declined without calling any tool.
- **Observable:** Logfire traces, cost per question, thumbs up/down feedback.

## Quickstart

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/) and an OpenAI API key.

```
git clone https://github.com/MuddyWires/blues-lick-finder.git
cd blues-lick-finder
cp .env.example .env        # add your OPENAI_API_KEY
make install
make demo-app               # Streamlit at http://localhost:8501, bundled sample data
```

`make demo` is the terminal version. For the full 750-lesson dataset see [docs/data.md](docs/data.md).

| | Command |
|---|---|
| Terminal chat | `make run` |
| Web chat | `make app` |
| Docker | `make docker-up` |
| All targets | `make help` |

## How it works

```mermaid
flowchart LR
    you["You<br/>CLI or Streamlit"] --> agent["Agent<br/>gpt-5.4-mini"]
    agent <--> tools["7 tools<br/>search, save, history,<br/>open, like, queue"]
    tools <--> data["Lesson data<br/>embeddings + practice log"]
    agent --> check["Output check<br/>ids verified against data"]
    check --> you
```

The model picks tools and returns lesson ids with reasons. Code verifies each id, fills in the title, channel, level and link from the data, and drops anything unknown. More diagrams are in [docs/flow.md](docs/flow.md); design decisions are in [design.md](design.md).

```
lick_finder/
  agent/          prompt, tools, tool messages
  business/       practice log, lesson catalog, topic queue
  integrations/   lesson fetching, embeddings, level labelling, search
streamlit_app/    web chat with feedback buttons
evals/            scenarios, judge, retrieval evaluation
reports/          usage report over Logfire traces
tests/            unit (free) and llm (real model)
```

Dependencies point one way (`agent` → `business` → `integrations`); a test enforces it.

## Development

```
make test        # 140 free tests, no network
make lint        # ruff, as in CI
make test-llm    # also the real-model tests (a few cents)
```

CI runs lint, tests and a Docker build on every push.

## Evaluation and monitoring

The agent passes its tool-use check on 63 of 65 scenarios, and search is scored separately on held-out questions. Details, results and caveats: [docs/evaluation.md](docs/evaluation.md). Tracing and cost reporting: [docs/monitoring.md](docs/monitoring.md).

## More docs

[design.md](design.md) · [docs/flow.md](docs/flow.md) · [docs/data.md](docs/data.md) · [docs/evaluation.md](docs/evaluation.md) · [docs/monitoring.md](docs/monitoring.md) · [docs/self-evaluation.md](docs/self-evaluation.md) · [docs/contributing.md](docs/contributing.md)

## Limitations

- Quoted comments in answers are not verified; lesson ids and "Start here" sections are.
- The bundled sample data uses short summaries instead of transcripts, so answers are less detailed than with the full dataset. It has no lesson sections, so each lesson shows "No sections listed for this lesson." instead of an outline.
- Two scenarios (un-liking and "I loved it") still fail: the agent looks up history and stops without acting.
