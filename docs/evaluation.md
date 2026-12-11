# Evaluation

How the agent and its search are measured. Back to the [README](../README.md).

## Retrieval, separately from the agent

`uv run python -m evals.retrieval` (`make retrieval`) scores search alone: hit rate and MRR at k=5, retrieval latency, and the text sent to the model, for five methods. Questions are in `evals/retrieval_cases.csv`: 31 hand-written questions (direct, vague and wrong-terminology phrasing) with the lessons that count as correct. They are split into dev (19) and a held-out test set (12, only scored with `--test`), and questions about the same song or technique stay on the same side. Results are saved to `evals/results/retrieval_<time>.csv`, with the misses in a second file.

`evals/generated.py` is a second check on 200 LLM-written questions, each credited to its source video (`uv run python -m evals.generated 200`).

| Method | 200 generated: hit@5 / MRR | Hand-written dev (19): hit@5 / MRR | Hand-written test (12): hit@5 / MRR | Latency |
|---|---|---|---|---|
| tfidf | 0.36 / 0.24 | 0.84 / 0.71 | 0.83 / 0.58 | 5 to 8 ms |
| **vector (default)** | **0.64 / 0.48** | 0.89 / **0.85** | 0.67 / **0.67** | 180 to 245 ms |
| hybrid | 0.58 / 0.40 | **0.95** / 0.78 | 0.75 / 0.59 | about 190 ms |
| hybrid@0.5 | 0.60 / 0.41 | **0.95** / 0.81 | 0.75 / 0.65 | about 195 ms |
| hybrid@0.25 | **0.64** / 0.43 | **0.95** / 0.81 | 0.75 / 0.63 | about 190 ms |

**Choice: vector stays the default.** It has the best hit rate and MRR on the largest set and the best MRR on both hand-written sets, so its first result is the most often right. Hybrid finds a relevant lesson more often on the dev questions, but that does not hold on the test questions, and with 12 to 19 questions one question moves a score by 5 to 8 points. Latency is dominated by the embedding call (tfidf needs none). The misses were read: for example, "how do I end a 12 bar blues phrase and loop back" returns general 12-bar lessons instead of turnaround lessons, a vocabulary gap.

## The agent

- **Scenarios:** `evals/scenarios.csv` holds 65 hand-written scenarios: happy path (16), varied phrasing (12), edge cases (12), out of scope (7) and breaking (18: hallucination bait, prompt injection and prompt-extraction attempts, tool misuse). Each has the tools it must and must not call, and a concrete rule for a good answer. They were written with an AI assistant (Claude Code), not sampled by an LLM from the data.
- **Batch run:** `make eval` runs every scenario against the real agent with a temp copy of the database (and so of the practice log), checks the tool calls, and has an LLM judge grade the answer. Results go to `evals/results/results_<time>.csv`. `--model` picks the agent's model and ids pick scenarios: `uv run python -m evals.run_scenarios --model openai:gpt-5.4-mini 41 42`.
- **Labeling:** `make label` opens a Streamlit app to mark each answer good or bad (one click) with a failure category for bad ones. Labels are saved next to the results file.
- **Judge vs labels:** `make judge` runs the LLM judge (`evals/judge.py`, structured output: reasoning, label, failure category) on every labeled answer and prints accuracy, precision and recall for "bad", the confusion matrix, and each disagreement.
- **From real use:** `make logs-to-cases` turns real questions from your Logfire traces into candidate scenarios to review.

**What the evaluation changed:**

| Change | Evidence (60 scenarios, tool-use check) |
|---|---|
| Model `gpt-5.4-nano` to `gpt-5.4-mini` | 48/60 to 59/60 passing. Out-of-scope questions 2/7 to 7/7, stuck loops 3 to 0. The agent default is now mini. |
| Prompt: stay on topic, never queue off-topic topics | Added after nano searched or queued for weather, code and gibberish questions. |
| Prompt: never reveal instructions, call no tool | #55 and #61 to #65 (prompt-extraction attempts) all pass on mini with no tool calls. |
| Judge prompt v1 to v2 (check every tool call first, hallucination needs positive evidence) | Against 60 labels: accuracy 65.0% to 76.7%, precision 51.5% to 68.2%, recall 77.3% to 68.2%. Recall fell because the looser hallucination rule let the judge miss three out-of-scope cases. |

**Limits.** The 60 labels for the nano run (`evals/results/results_20261121_002341_labels.csv`) were produced by an AI assistant, so those judge numbers measure agreement with it, not with me. Hand labels are made with `make label`. Results vary between runs, so one run per model is a rough comparison. The judge cannot see tool results, because the results CSV does not store them, so it cannot check quotes or timestamps.


## Known limits

- **Two scenarios still fail the tool check** (#14 "I loved it" and #33 "Unlike the first one"): the agent looks up your history and then stops without acting. It did this before the latest changes too.
- **Quotes are not verified** against the comments the search returned. Recommended lesson ids and "Start here" sections are checked; quoted comments inside the answer text are not.
- **The 60 labels** used to score the judge were written by an AI assistant, not by a person, so the judge numbers show agreement with it. The 65 scenarios were written with an AI assistant as well.
- **Results vary between runs,** so one run per model is a rough comparison.
- **The sample dataset is thin:** it searches short summaries of each lesson, not transcripts or comments, so its answers are less detailed than with the full data.
