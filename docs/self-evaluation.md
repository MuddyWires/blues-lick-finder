# Self-evaluation

Back to the [README](../README.md).

| Criterion | Claimed | Evidence | Gap |
|---|---|---|---|
| Problem description | 2 | [The problem](../README.md#why) | none |
| Knowledge base and retrieval | 2 | [Retrieval](evaluation.md#retrieval-separately-from-the-agent): 200 generated and 31 hand-written questions, dev/test split, five methods, the default chosen with reasons | the question sets disagree on the best method, so the choice is argued, not proven |
| Agents and LLM | 3 | [Seven tools](../README.md#features), documented here and in `design.md` | none |
| Code organization | 2 | [Code layout](../README.md#how-it-works), enforced by an architecture test | none |
| Testing | 2 | [Tests](../README.md#development): free tests, real-model tests, judge tests, and CI | none |
| Evaluation | 3 | [The agent](evaluation.md#the-agent): 65 scenarios, an LLM judge, and a table of what the evaluation changed | labels are AI-written |
| Monitoring | 2 | [Monitoring](monitoring.md): Logfire traces, cost per question, a report CLI | none; a trace screenshot is above |
| Reproducibility | 2 | [Setup](../README.md#quickstart), `make demo` with bundled data, Docker | needs an OpenAI key; the full fetch is slow |
| Best practices | 7 | Docker 1, compose 2, Makefile 1, uv 1, CI 2 | none |
| Monitoring bonus | 1 | thumbs up/down feedback, logged with the trace id | |
| UI | 1 | terminal chat and Streamlit | |

**Claimed: 27.** Not claimed: hand-written ground truth (written with an AI assistant), manual evaluation (labels are AI-written), turning logs into ground truth automatically (`make logs-to-cases` gives candidates that need review by hand), and cloud deployment.
