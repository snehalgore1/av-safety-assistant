# AV Safety Assistant

[![CI](https://github.com/snehalgore1/av-safety-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/snehalgore1/av-safety-assistant/actions/workflows/ci.yml)

**[Try the live demo](https://av-safety-assistant.onrender.com)**. It sleeps when nobody is using it, so the first visit can take a minute or two.

Ask a question about self-driving and driver-assistance safety. Get an answer from official reports, with the report IDs, the SQL and
the limits of the data shown under it. If the data can't answer, it says so.

![Demo: asking how many Waymo crashes were reported in Phoenix in 2025, opening a cited report, seeing the SQL, then asking which company is safest and being told the data cannot say](docs/demo.gif)

*The real app, recorded with saved answers, so replies appear at once. A new question usually takes 2 to 8 seconds. [Download a sharper video (MP4)](https://github.com/snehalgore1/av-safety-assistant/raw/main/docs/demo.mp4)*

## What to look for

| An answer with sources | A question it refuses |
|---|---|
| <img src="docs/sourced-answer.png" width="560" alt="An answer about 107 Waymo crashes in Phoenix, with numbered sources and a box of data limits"> | <img src="docs/phone.png" width="260" alt="On a phone: Which company is the safest? is marked Not answered, because crash miles are not published"> |

- **Numbered sources** open the report behind each claim.
- **"Keep in mind"** states the limits of the data next to the answer, not in small print.
- **The SQL and the rows** are shown whenever a number comes from the database.
- **"Not answered"** is a real result. The app says why, instead of guessing.

Good questions to try:

- How many Zoox crashes were reported in San Francisco?
- What do Tesla Model Y owners say about phantom braking?
- Which Waymo recalls involve flooded roads?
- Which company is the safest?

## Results

80 questions with answers worked out separately from the app. 54 were used for development. The other 26 were run once, at the end.

| Held-out questions | Agent | Plain search, no agent |
|---|---|---|
| Final answer correct | **20/26 (77%)** | 9/26 (35%) |
| Right SQL result | 11/15 (73%) | 0/15, it has no SQL |
| Right report found | 12/14 (86%) | 12/14 (86%) |
| Knows when it can't answer | 23/26 (88%) | 20/26 (77%) |
| Middle time per question | 2.2 s | 0.9 s |
| List price per question (actual cost $0) | $0.0022 | $0.0009 |

26 questions is a small set, so each one moves a score by about 4 points. [EVALS.md](EVALS.md) has every score, the failures by cause,
the judge's own mistakes and what was not fixed.

## How it works

```mermaid
flowchart LR
    Q[Question] --> P{Plan}
    P -->|numbers| S[Read-only SQL]
    P -->|descriptions| H[Keyword + vector search]
    P -->|both| S & H
    P -->|a named limit of the data| N[Say why it can't answer]
    S & H --> W[Write from the evidence]
    W --> C{Do the cited IDs exist in the evidence?}
    C -->|yes| A[Answer + sources + SQL + warnings]
    C -->|no, retry once| P
    C -->|still no| N
    DB[(Postgres + pgvector)] --- S
    DB --- H
```

- **Python, FastAPI, LangGraph, Postgres with pgvector.** Gemini Flash-Lite plans and writes. EmbeddingGemma on Cloudflare makes the vectors.
- **Safe SQL:** the app's database login can only read. There is also a 5-second limit and a 200-row limit.
- **Citations are checked by code,** not by the model.
- **CI** runs the tests and a 14-question eval on saved replies, so it needs no key. A lower score fails the build.

[DECISIONS.md](DECISIONS.md) gives the reason, the weak spot and the likely objection for each choice.

## Data

| Source | Records | Covers |
|---|---|---|
| NHTSA crash reports | 9,215 crashes | To November 2026 |
| California DMV disengagements | 53,086, plus test miles | Report years 2020 to 2024 |
| NHTSA owner complaints | 10,746 | Unverified statements by owners |
| NHTSA recalls | 39 | Driver-assistance and self-driving defects |

All from the official sites. [DATA_PROFILE.md](DATA_PROFILE.md) lists what was removed, fixed and left alone.

## Limitations

- **It can't say who is safer.** NHTSA publishes no miles driven, so crash counts are not rates.
- **5,100 of 9,215 crash descriptions are fully hidden,** almost all by Tesla. Search cannot see them.
- **California data stops at report year 2024.** The 2025 files were not available from the DMV.
- **It gives up too easily.** On some questions it says "I don't know" although the data has the answer.
- **It was once caught giving a wrong count** (8 instead of 58) after its SQL failed. That path now says "I don't know". See decision 46.
- **It sometimes lists records instead of counting them,** then stops at the 200-row limit.
- **A cited report was really read, but one detail may come from another.** The eval found one such answer. Number answers always show their
  SQL, but may not cite an example report.
- **Hidden instructions in reports:** 4 kinds were planted in search results, and none was obeyed in 8 answers. That is a small check, not proof.

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/) and free keys for Gemini and Cloudflare Workers AI.

```bash
cp .env.example .env        # then choose two passwords and add your keys
docker compose up -d --wait db
uv sync
uv run --env-file .env python load.py
uv run --env-file .env python embeddings.py
docker compose up -d --build --wait
```

Open http://localhost:8000. `embeddings.py` can be stopped and started again. It continues where it left off.

Tests and the small eval need no keys. After `load.py`, run these. `evals.ci load` adds the few vectors they use:

```bash
export CACHE_ONLY=1
uv run --env-file .env python -m evals.ci load
uv run --env-file .env pytest -q
uv run --env-file .env python -m evals.ci check
```

## Deploy

`render.yaml` describes the app for Render's free plan. The database goes on Neon's free plan. Create it like this, so that text sorts
the same way as in the evaluated setup, then run `load.py` and `embeddings.py` against it:

```sql
CREATE DATABASE av_safety TEMPLATE template0 LOCALE_PROVIDER libc LC_COLLATE 'en_US.utf8' LC_CTYPE 'en_US.utf8';
```

The free app sleeps after 15 quiet minutes, so
the first visit after that can take a minute or two.

The demo allows 5 questions a minute per visitor and 150 a day in total. Langfuse records each step, its time, tokens and cost, but
never the question or the answer. Without Langfuse keys, tracing is off.

## How AI was used

I built this project with AI coding tools, and they wrote most of the code. My part was deciding what to build and checking whether it worked:

- I set the goals, the data rules and the limits on what the app may answer.
- I approved the test questions.
- I graded 30 answers by hand.
- I set up the cloud accounts it runs on.

The reasons behind each main choice are in [DECISIONS.md](DECISIONS.md), and the test results, including what still fails, are in [EVALS.md](EVALS.md).
