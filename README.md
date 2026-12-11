# Epidemiological Surveillance Agent — Measles (ECDC Atlas)

A multi-agent early-warning system built with **LangGraph**. It collects monthly measles
data from the **ECDC Surveillance Atlas of Infectious Diseases**, detects unusual
increases per country with **Prophet**, looks for context (neighbouring countries,
persistence, seasonality) and writes structured alerts for **human review**.

> Scope: one data source (ECDC Atlas) and one disease (measles). Signals are
> statistical associations, not proof of causation. Every alert requires human review.

## Architecture

```
collector ──(data?)──► anomaly_detector ──(anomalies?)──► causal_correlator ──► alert_writer ──► END
    │                        │                                                    ▲
    └──── no data ───────────┴────────────── no anomaly ─────────────────────────┘
```

| Agent | What it does | Main files |
|---|---|---|
| 1. Collector | Reads the Atlas files in `data/raw` (or downloads them), validates, cleans and normalizes them | `agents/collector/`, `data_pipeline/` |
| 2. Anomaly detector | For each country, compares the last 12 months with Prophet's 95% prediction interval (or historical limits: same month ±1 over 5 years, mean + 2 SD) | `agents/anomaly_detector/` |
| 3. Causal correlator | Simultaneous anomalies, anomalies in neighbouring countries, historical lagged correlation, persistence, usual peak season, EU/EEA trend | `agents/causal_correlator/` |
| 4. Alert writer | One alert per country: evidence, context, uncertainty, data quality, recommended actions, narrative (template or LLM) | `agents/alert_writer/` |

The agents share one state (`graph/state.py`); `graph/edges.py` makes the workflow skip the
correlator when nothing was found.

## Data: ECDC Surveillance Atlas

Settings are in `configs/settings.yaml` (`data_source`):

| Parameter | Value |
|---|---|
| Health topic | 35 (Measles) |
| Dataset | 335 |
| Population | All cases |
| measure Ids | 1264152 and 1264149 – Reported confirmed cases (monthly, 1999-01 → 2021-01) |
| Geo level | 2 (country; the API also returns the EU/EEA total) |

Raw files are expected in this layout (the one produced by `extractor.py` / `surveillance download`):

```
data/raw/measure_493023/measure_1264149.json   (or .csv)
data/raw/measure_493020/measure_1264152.json
...
```

Notes on the API:
- it rejects the default `python-requests` User-Agent (404 from the bot protection); the connector sends a browser-like one;
- `YValue` is the measure value (cases), `N` / `NMissing` are counts of reported / missing records;
- an empty `YValue` means *not reported*. It is kept as missing, never converted to 0.

## Installation

```bash
python -m venv .venv
source .venv/bin/activate            # Windows (Git Bash): source .venv/Scripts/activate
pip install -r requirements-dev.txt
pip install -e .
cp .env.example .env
```

## Usage

```bash
surveillance download                    # refresh data/raw from the ECDC Atlas
surveillance run                         # run the 4 agents on the latest data
surveillance run --as-of 2019-06         # backtest: analyse as if June 2019 were "now"
surveillance run --countries FR,IT,RO --output results.json
surveillance api                         # FastAPI on http://127.0.0.1:8000/docs
streamlit run frontend/app.py            # dashboard on http://localhost:8501
```

Dashboard tabs: **Overview** (country × month heatmap with flagged months outlined, alert
ranking by excess cases, EU/EEA trend), **Alerts** (narrative, observed-vs-expected chart with
the 95 % normal band, evidence, context, confirm/dismiss) and **Country explorer** (any country,
1–27 years).

Example (`--as-of 2019-06`): *"9 measles alert(s) to review (8 high). Highest priority:
Poland, Lithuania, Slovakia."* With the most recent data (2020–2021, COVID-19 period) the
system correctly reports no unusual increase.

### API

| Method | Route | Description |
|---|---|---|
| GET | `/health` | Service status |
| POST | `/runs` | Run the agents (`{"source_mode": "local", "as_of": "2019-06"}`) |
| GET | `/runs`, `/runs/latest`, `/runs/{id}` | Run reports (with baselines and data quality) |
| GET | `/alerts?run_id=&severity=&status=` | Alerts of a run (default: latest) |
| PATCH | `/alerts/{id}` | Human review: `confirmed` / `dismissed` |
| GET | `/observations?country_code=&measure_id=` | Stored observations |

### LLM narrative (optional)

Set `agents.alert_writer.use_llm: true` and `ANTHROPIC_API_KEY` in `.env`. The LLM only
rewrites the facts of the alert (prompt in `agents/alert_writer/prompts.py`). Without a key,
or if the call fails, the template narrative is used.

### Docker

```bash
docker compose up --build      # PostgreSQL + API (:8000) + dashboard (:8501)
```

`data/raw` is mounted into the API container.

## Tests

```bash
pytest -q          # 34 tests, no network: they use data/sample/measure_493023.json
ruff check src tests frontend
```

GitHub Actions (`.github/workflows/ci.yml`) runs lint and tests on every push.

## Project structure

```
configs/            settings.yaml (source, measures, model parameters), logging.yaml
data/raw/           ECDC Atlas files (git-ignored)
data/processed/     observations.csv written by the collector (git-ignored)
data/sample/        small committed extract used by the tests
src/surveillance/
  config.py
  main.py                                    CLI
  agents/collector/connectors/ecdc_atlas.py  API client + local file reader
  agents/collector/agent.py
  agents/anomaly_detector/{agent,prophet_model,schemas}.py
  agents/causal_correlator/{agent,analysis,schemas}.py
  agents/alert_writer/{agent,prompts,schemas}.py
  graph/{state,nodes,edges,workflow}.py
  data_pipeline/{ingestion,validation,cleaning,normalization,pipeline}.py
  database/{connection,repositories}.py      SQLite by default, PostgreSQL via DATABASE_URL
  api/{routes,schemas}.py                    FastAPI
  utils/{logging,date_utils}.py
frontend/app.py     Streamlit dashboard (3 tabs: Overview, Alerts, Country explorer)
frontend/charts.py  Altair charts (heatmap, alert ranking, EU/EEA trend, observed vs expected)
tests/              unit/ + integration/
```

## Roadmap

- [x] Phase 1 – Project initialization
- [x] Phase 2 – Architecture prototype (LangGraph, 4 agents, shared state)
- [x] Phase 3 – Data engineering (ECDC Atlas connector + pipeline)
- [x] Phase 4 – Analytical agents (Prophet, historical limits, contextual correlation)
- [x] Phase 5 – Alert generation (evidence, uncertainty, data quality, human review)
- [x] Phase 6 – Interface (FastAPI + Streamlit)
- [~] Phase 7 – Testing and deployment (tests, CI, Docker done; detection-performance evaluation to do)
