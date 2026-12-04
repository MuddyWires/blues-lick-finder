# Monitoring

Back to the [README](../README.md).

Every session is traced in [Logfire](https://logfire.pydantic.dev) (`instrument_pydantic_ai`, `instrument_openai`): each question is a `chat turn` span with its tool calls, token usage and cost.

1. Create a Logfire project, run `uv run logfire auth` (or set `LOGFIRE_TOKEN`), and set `LOGFIRE_PROJECT_URL` in `.env`. Monitoring is optional: without a Logfire token the app runs normally and just doesn't send traces. In Docker, set `LOGFIRE_TOKEN` in `.env`.
2. For the usage report and the all-sessions cost in the Streamlit sidebar, create a read token and set `LOGFIRE_READ_TOKEN`.
3. Chat. The CLI prints a trace link at the end. The Streamlit app shows a trace link under every answer.
4. `uv run python -m reports.report_cli` lists recent sessions, cost, tool usage, the biggest LLM calls and the thumbs up/down counts.

![A Logfire trace of one question: the chat turn, two model calls, the search_lessons tool and its embedding call, with token counts and timings](images/logfire-trace.png)

One question as a trace: the model decides to search, the tool embeds the question, then the model writes the answer. Each span shows its tokens and duration.

**User feedback:** the Streamlit app has 👍 and 👎 under every answer. Each click is logged to Logfire as a `user feedback` event with the trace id.

Cost is estimated from token usage with the prices in `lick_finder/cost.py`. It covers the chat model only, not embedding or level-labelling calls.

