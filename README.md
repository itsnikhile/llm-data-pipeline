# 🤖 LLM-Assisted Data Pipeline

[![CI](https://github.com/itsnikhile/llm-data-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/itsnikhile/llm-data-pipeline/actions/workflows/ci.yml)
[![Python 3.11 | 3.12](https://img.shields.io/badge/Python-3.11%20%7C%203.12-blue.svg)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Pandas](https://img.shields.io/badge/Pandas-150458?logo=pandas&logoColor=white)](#-tech-stack)
[![Claude](https://img.shields.io/badge/Claude-Sonnet%204-D97757)](#-how-the-claude-calls-work)

> LLM-assisted ETL in Python: Claude detects dataset schema and explains data-quality anomalies in plain English, with a deterministic no-key fallback at every AI step.

Built by [Nikhil E](https://github.com/itsnikhile) — AI & Data Engineer.

<p align="center">
  <img src="docs/assets/how-it-works.gif" width="900"
       alt="Animated pipeline flow. Load CSV, JSON, Parquet, or API data; detect schema with Claude or heuristics; transform timestamps, trim strings, and add a stable row hash; detect anomalies with IQR outliers and null checks; explain with Claude or a count summary. Demo numbers: 10,000 seeded transactions, primary_key user_id, timestamp column created_at, 357 outlier values flagged in amount.">
</p>

## 🎯 What This Project Does

Most ETL code assumes you already know the schema. This pipeline takes the other path: it looks at an unfamiliar dataset, works out what the columns mean, cleans it up, checks it for anomalies, and tells you what it found in plain English.

- **Schema detection** — Claude reads a sample plus column stats and returns column types, the primary key, timestamp columns, and the likely business domain as JSON
- **Transformation** — timestamps parsed, strings trimmed, a stable `_row_hash` for dedup, and a `_processed_at` stamp
- **Anomaly detection** — IQR outliers per numeric column and high-null checks, run in Pandas
- **Explanation** — Claude turns the anomaly list into a short business-readable summary
- **Loading** — CSV, JSON, JSONL, Parquet, and JSON APIs (including wrapped `data`/`results`/`items`/`records` payloads)

The part I care about most: none of the AI steps are load-bearing. No API key, an API error, or a malformed reply all degrade to deterministic fallbacks instead of crashing the run.

## ✨ Highlights

- **Fallback first, LLM second** — heuristic schema detection and a count-based anomaly summary produce the same output shape as the Claude path
- **API failures are handled, not hoped away** — 30-second timeout, HTTP status checks, and response parsing that returns `None` on any failure so callers fall back cleanly
- **A row hash you can dedup on** — `_row_hash` is computed from the data columns only, so the same row hashes identically on every run
- **Honest demo** — 10,000 seeded synthetic transactions with inflated amounts planted in the first 51 rows, so you can see detection work and reproduce the exact numbers
- **Tests that need nothing** — 21 tests, Claude mocked, no network and no API key required

## 🔀 The LLM is optional, on purpose

<p align="center">
  <img src="docs/assets/fallback.gif" width="900"
       alt="Animated comparison. With ANTHROPIC_API_KEY, Claude detects the schema, names the business domain, and explains anomalies in plain English. With no key or an API error, heuristics detect the schema and anomalies get a summary built from the counts. Same output shape, no crash.">
</p>

This is the design decision the whole repo hangs on. An LLM is good at reading an unfamiliar dataset and explaining what looks wrong. It is not something I want a pipeline to depend on at 2 a.m. So Claude improves the output when it is available, and the deterministic path carries the run when it is not.

## ▶️ Demo

```bash
python main.py demo
```

No API key needed. Actual output from the seeded demo:

```text
[WARNING] No API key, returning heuristic schema
[INFO] Schema: domain=unknown primary_key=user_id timestamp_columns=['created_at']
[INFO] Rows: 10,000 | Anomalies: [{'type': 'outlier', 'column': 'amount', 'count': 357}]
[INFO] Explanation: Found 357 outlier values in 'amount' in transactions dataset. Set ANTHROPIC_API_KEY for a Claude-written explanation.
```

The 51 planted inflated amounts sit inside a wider lognormal tail, so the 3×IQR rule flags 357 values in total. With `ANTHROPIC_API_KEY` set, the domain comes back as a named business domain and the explanation is written by Claude.

## 🏗️ Architecture

```mermaid
flowchart LR
    A[CSV / JSON / Parquet / API] --> B[MultiSourceLoader]
    B --> C[AISchemaDetector]
    C -->|Claude or heuristics| D[Schema JSON]
    D --> E[SmartTransformer]
    E --> F[Anomaly detection<br/>IQR + null checks]
    F --> G[AnomalyExplainer]
    G -->|Claude or count summary| H[Plain-English report]
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11 or 3.12
- Optional: an Anthropic API key for the Claude paths

### 1. Clone and install

```bash
git clone https://github.com/itsnikhile/llm-data-pipeline
cd llm-data-pipeline
pip install -r requirements.txt
```

### 2. Configure (optional)

```bash
cp .env.example .env
# Fill in ANTHROPIC_API_KEY, or export it in your shell.
# Skip this entirely and the demo runs on the fallback paths.
```

### 3. Run the demo

```bash
python main.py demo
# or: make demo
```

### Use it on your own data

```python
from src.ingestion.multi_source_loader import MultiSourceLoader
from src.ai.schema_detector import AISchemaDetector
from src.transformation.smart_transformer import SmartTransformer
from src.ai.anomaly_explainer import AnomalyExplainer

df = MultiSourceLoader().load("data/transactions.csv")
schema = AISchemaDetector().detect(df)
transformer = SmartTransformer()
clean = transformer.transform(df, schema)
anomalies = transformer.detect_anomalies(clean)
print(AnomalyExplainer().explain(anomalies, "transactions dataset"))
```

## 🧠 How the Claude calls work

Both AI modules go through one small client (`src/ai/claude_client.py`) calling `claude-sonnet-4-20250514` on the Anthropic Messages API. The schema prompt lives in `prompts/schema_detection.txt` and is loaded at runtime, with the sample rows and column stats appended. Replies are validated before use: a schema reply missing required keys is discarded in favor of the heuristic schema. Any network error, HTTP error, or unparseable response returns `None` and the caller falls back.

## 📊 Evaluation

There is no accuracy benchmark here, and I am not going to invent one. What is verifiable:

- The seeded demo reproduces exactly: 10,000 rows, `primary_key=user_id`, `timestamp_columns=['created_at']`, 357 outlier values in `amount`
- Regression tests pin the fallback behavior, the row-hash stability, and the demo anomaly count, so changes that break them fail CI

## 🗂️ Project Structure

```text
llm-data-pipeline/
├── main.py                        # Demo entry point (demo|run)
├── prompts/
│   └── schema_detection.txt       # Schema prompt, loaded at runtime
├── src/
│   ├── ai/
│   │   ├── claude_client.py       # Anthropic client, None on any failure
│   │   ├── schema_detector.py     # Claude schema + heuristic fallback
│   │   └── anomaly_explainer.py   # Claude explanation + count summary
│   ├── ingestion/
│   │   └── multi_source_loader.py # CSV/JSON/JSONL/Parquet/API loading
│   └── transformation/
│       └── smart_transformer.py   # Transforms + IQR/null anomaly checks
├── docs/assets/                   # Animated README GIFs
├── scripts/make_readme_gifs.py    # Regenerate the GIFs
└── tests/test_pipeline.py         # 21 tests, Claude mocked
```

## 🔧 Tech Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 / 3.12 |
| Data | Pandas, NumPy, PyArrow (Parquet) |
| LLM | Claude Sonnet 4 via Anthropic Messages API (`requests`) |
| Config | `python-dotenv`, `ANTHROPIC_API_KEY` |
| Tests / CI | pytest, GitHub Actions |

## 🧪 Testing & CI

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
# or: make test
```

CI runs the test suite and the no-key demo on Python 3.11 and 3.12 for every push to `main` and every pull request.

## 🗺️ Roadmap

- Schema-aware type coercion in the transformer, driven by detected column types
- A `load` command that runs the full flow on a file path from the CLI
- Optional database loading, if a real use case shows up

## License

MIT. See [LICENSE](LICENSE).
