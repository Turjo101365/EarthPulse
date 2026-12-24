<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/banner-dark.svg?v=2">
    <img alt="EarthPulse: See every fire twice. Count it once." src="docs/brand/banner-light.svg?v=2" width="100%">
  </picture>
</p>

<h1 align="center">EarthPulse 3D</h1>

<p align="center"><b lang="bn">প্রতিটি আগুন দুবার দেখুন, একবার গুনুন</b><br>See every fire twice, count it once: NASA MODIS and VIIRS fire hotspots harmonized into one wildfire intelligence platform</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/CesiumJS-3D%20globe-6CADDF?logo=cesium&logoColor=white" alt="CesiumJS 3D globe">
  <img src="https://img.shields.io/badge/PyTorch-GRU-EE4C2C?logo=pytorch&logoColor=white" alt="PyTorch GRU">
  <img src="https://img.shields.io/badge/scikit--learn-RF%20%C2%B7%20IF-F7931E?logo=scikitlearn&logoColor=white" alt="scikit-learn">
  <img src="https://img.shields.io/badge/LangGraph-agents-1C3C3C?logo=langchain&logoColor=white" alt="LangGraph agents">
  <img src="https://img.shields.io/badge/tests-36%20passing-2ea44f" alt="36 tests passing">
  <img src="https://img.shields.io/badge/app-live%20on%20Render-46E3B7?logo=render&logoColor=black" alt="Live on Render">
</p>

<p align="center">Built for the <b>NASA Space Apps Challenge 2026</b> (<i>Harmonization of MODIS and VIIRS Hot Spots</i>), where it reached the finals.</p>

| | |
|---|---|
| **Live app** | <https://earthpulse-ae81.onrender.com> (free hosting: the first visit can take about a minute while it wakes) |
| **Repository** | <https://github.com/Turjo101365/EarthPulse> |

<p align="center">
  <img src="docs/screens/overview.webp" width="1200" alt="EarthPulse overview with the harmonized fire globe">
</p>

## Contents

- [Overview](#overview)
- [Screenshots](#screenshots)
- [Architecture](#architecture)
- [Request lifecycle](#request-lifecycle)
- [Harmonization](#harmonization)
- [Machine learning](#machine-learning)
- [Reinforcement learning](#reinforcement-learning)
- [Results](#results)
- [Quick start](#quick-start)
- [Deploy](#deploy)
- [Configuration](#configuration)
- [Reliability](#reliability)
- [Limitations](#limitations)
- [Security and privacy](#security-and-privacy)
- [Credits](#credits)
- [Team](#team)

## Overview

MODIS and VIIRS see the same fires at different resolutions, times and footprints, so their hotspot feeds disagree and double-count. EarthPulse pulls NASA FIRMS near-real-time detections from both sensor families, links observations of the same fire into one event, and builds a burning-activity calendar. Machine learning, reinforcement-learning response planning and a multi-agent copilot sit on top, on a 3D globe, in English and Bangla.

Two rules hold everywhere: **never drop or edit an observation** (every event keeps its MODIS and VIIRS IDs), and **the harmonized calendar is the core deliverable**; the ML, RL and agent layers only support it.

### Key features

- **Footprint-aware matcher:** links each VIIRS pixel to the MODIS pixel whose footprint contains it, within ±120 minutes.
- **Fire activity calendar:** daily, monthly and hour-of-day calendars split into MODIS+VIIRS, MODIS-only and VIIRS-only events.
- **ML layer:** a Random Forest classifies hotspots, a GRU forecasts the next 24 h per region, an Isolation Forest flags unusual cell-days.
- **Response planning:** DQN and PPO agents in a Gymnasium fire-response environment, benchmarked against simple rules.
- **PulseAI copilot:** a LangGraph supervisor with satellite, prediction, RL and research agents; hybrid RAG over 23 knowledge documents; Bangla answers.
- **Globe and maps:** CesiumJS 3D globe with altitude-driven level-of-detail clustering, a FIRMS 2D map, Earth Impact page and hand-gesture control.
- **Alerts and reports:** FRP spikes, anomalies, new clusters and rising forecasts; HTML, Markdown and JSON reports.

### Endpoints

| Method and path | Purpose |
|---|---|
| `GET /api/health`, `GET /api/config` | Health and client configuration |
| `GET /api/hotspots`, `GET /api/hotspots/{id}` | Viewport-bounded hotspots with level-of-detail clustering |
| `GET /api/intel/summary`, `/calendar`, `/sensors`, `/events`, `/risk-zones` | Harmonized views (`region=…`, `window=24h|7d`) |
| `GET /api/intel/harmonization?evaluate=true` | Matcher metrics and the controlled benchmark |
| `POST /api/intel/refresh` | Re-download FIRMS feeds and re-harmonize (background) |
| `GET /api/ml/anomalies`, `/api/ml/activity-forecast`, `/api/ml/hotspot-classes` | Isolation Forest, GRU, Random Forest |
| `POST /api/ml/advanced/train` | Retrain RF and GRU (background) |
| `GET/POST /api/rl/v2/status`, `/train`, `/benchmark`, `/recommend` | RL agents, benchmark, simulated response plan |
| `POST /api/agent/chat`, `GET /api/agent/graph`, `/api/agent/runs` | Multi-agent answers, graph and recent runs |
| `GET /api/rag/v2/search`, `/answer`, `/eval` | Knowledge search and cited answers |
| `GET /api/alerts`, `GET /api/reports/fire-summary?format=html|md|json` | Alerts and reports |
| `GET /api/weather?lat=&lon=` | NASA POWER daily weather |
| `GET /metrics` | Prometheus metrics |

## Screenshots

Every page, one picture each. Captured from the live site.

<table>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/overview.webp" alt="Overview"><br><sub><b>Overview</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/globe.webp" alt="3D globe"><br><sub><b>3D globe</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/firms-2d.webp" alt="FIRMS 2D map"><br><sub><b>FIRMS 2D map</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/impact.webp" alt="Earth Impact"><br><sub><b>Earth Impact</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/intel.webp" alt="Fire Intel"><br><sub><b>Fire Intel</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/response.webp" alt="Response AI"><br><sub><b>Response AI</b></sub></td></tr>
</table>

## Architecture

```mermaid
flowchart LR
    F["NASA FIRMS NRT feeds<br/>MODIS · VIIRS NOAA-20/21 · S-NPP"] --> H["Harmonizer<br/>footprint matcher · calendar"]
    H --> S["Hotspot store<br/>refresh every 3 h"]
    S --> API["FastAPI"]
    S --> ML["ML: RF · GRU · Isolation Forest"]
    S --> RL["RL: DQN · PPO (Gymnasium)"]
    ML --> AG["LangGraph agents"]
    RL --> AG
    K["Knowledge base (RAG)"] --> AG
    AG -. "only with a key" .-> LLM["OpenAI / Anthropic / NVIDIA"]
    API --> UI["CesiumJS globe + Fire Intel UI"]
    API --> P["Prometheus / Grafana"]
```

| File | Responsibility |
|---|---|
| `backend/main.py` | FastAPI app, REST endpoints, static routing |
| `backend/spatial_index.py` | Viewport bounding-box filter and level-of-detail clustering |
| `backend/ml_harmonization.py`, `backend/app/harmonizer/` | MODIS ⇄ VIIRS matcher, FRP calibration, fire calendar |
| `backend/app/core/hotspot_store.py` | Scheduled FIRMS download and re-harmonization |
| `backend/app/ml/` | Hotspot classifier, activity forecaster, anomaly detector |
| `backend/app/rl/` | Fire-response environment, DQN and PPO agents, baselines |
| `backend/app/agents/`, `backend/app/chat/` | LangGraph supervisor and agents, smart chat routing |
| `backend/app/rag/`, `knowledge/` | Hybrid RAG (BM25 + TF-IDF, optional embeddings) and its documents |
| `backend/app/alerts/`, `backend/app/reports/` | Alerts and printable reports |
| `backend/db/` | PostgreSQL schema and manager |
| `backend/tests/` | Offline tests on synthetic fixtures |
| `frontend/` | Globe, FIRMS map, Fire Intel, Earth Impact, RL and architecture pages |
| `observability/` | Prometheus and Grafana |

## Request lifecycle

A question to PulseAI:

```mermaid
sequenceDiagram
    participant U as User
    participant W as UI
    participant A as API
    participant R as Router
    participant G as Agents
    U->>W: "ব্রাজিলে কাল আগুন বাড়বে?"
    W->>A: POST /api/agent/chat
    A->>R: science → RAG, live data → agents, "fly to" → map
    R->>G: supervisor
    G->>G: satellite + prediction agents call tools
    G-->>A: evidence-based report (LLM only if a key is set)
    A-->>W: answer, trace, map action, charts
    W-->>U: Bangla report on the globe
```

## Harmonization

| # | Step | What it does |
|---|---|---|
| 1 | Ingest | Download the FIRMS 24 h and 7-day NRT feeds for MODIS and VIIRS |
| 2 | Match | A VIIRS pixel joins a MODIS pixel when it is within ½ MODIS diagonal + ½ VIIRS diagonal + 0.4 km and within 120 minutes |
| 3 | Group | Unmatched VIIRS pixels are grouped per overpass |
| 4 | Keep | No observation is dropped or edited; each event lists its `modis_ids` and `viirs_ids` |
| 5 | Calibrate | A log-log FRP calibration is fitted on matched pairs |
| 6 | Calendar | Daily, monthly and hour-of-day calendars by event type |

The 120-minute window exists because Aqua's drifted orbit now crosses about 1.5–2 hours after NOAA-20/21.

## Machine learning

| Model | Task | Validation |
|---|---|---|
| Random Forest | Vegetation fire / possible false detection / static thermal anomaly (weak labels) | Spatial 2° block hold-out over 7 days |
| GRU | Next-24 h event count per H3 region from 48 h of hourly history, as a correction on persistence | Chronological split |
| Isolation Forest | Unusual H3 cell-days with readable reasons, plus FRP spikes above p99.9 | Injected extreme cell-days |

## Reinforcement learning

| Part | Definition |
|---|---|
| Environment | Gymnasium `FireResponseEnv`: N fire clusters, K teams |
| Reward | `R = −(αT + βD + γC + δE)`: time, distance, cost and exposure |
| Agents | DQN and PPO |
| Baselines | FIFO, nearest-team-first, highest-risk-first, random |
| Use | Decision-support experiments only, never operational orders |

## Results

Measured on the live NASA FIRMS NRT feeds, 25 November – 2 December 2026; numbers change as the feeds update.

| Check | Result |
|---|---|
| Harmonization (24 h) | 122,522 detections (7,102 MODIS, 115,420 VIIRS) → 64,762 events; mean distance 0.89 km, mean time gap 99 min |
| Matcher benchmark (simulated VIIRS pixels around real MODIS footprints) | Precision 0.996, recall 0.998, F1 0.997 |
| Random Forest | Vegetation fire F1 0.95, false detection F1 0.82, static thermal anomaly F1 0.25; macro F1 0.67 |
| GRU 24 h forecast | MAE 24.8 / RMSE 69.9 vs persistence 25.8 / 71.9 and ridge 31.4 / 97.6 |
| Isolation Forest | Recall@K 1.0 on injected extreme cell-days |
| Low-memory mode | Peak RSS about 465 MB on a 512 MB host, including a refresh and agent chats |
| Backend tests (24 Dec 2026, `python -m pytest backend/tests`) | 32 passed, offline on synthetic fixtures |
| Frontend tests (24 Dec 2026, `node --test tests/frontend/*.test.mjs`) | 4 passed: escaping of web sources and answers |

## Quick start

```bash
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r backend/requirements.txt
cp .env.example .env                       # all keys are optional
python -m uvicorn backend.main:app --port 8050
```

Open <http://localhost:8050/> for the overview and `#intelligence` for Fire Intel. The first request downloads the FIRMS feeds; the agents answer from tool outputs without an LLM key.

```bash
curl -X POST "http://localhost:8050/api/ml/advanced/train?models=rf,gru&window=7d"   # retrain on the latest 7 days
curl -X POST "http://localhost:8050/api/rl/v2/train?algo=ppo"                        # train the PPO agent
python -m pytest backend/tests -q                                                     # offline tests
node --test tests/frontend/*.test.mjs                                                  # frontend helpers (Node 22+)
```

Full stack with PostgreSQL, pgAdmin, Adminer, Prometheus and Grafana: `docker compose up -d --build`.

### Docker Hub image

GitHub Actions (`.github/workflows/docker-publish.yml`) builds the `Dockerfile` on every push and pushes `<dockerhub-user>/earthpulse` to Docker Hub from `main` and from `v*` tags. The one image holds the FastAPI backend and the CesiumJS frontend on port 8050.

```bash
docker run -p 8050:8050 -e OPENAI_API_KEY=... -e DATABASE_URL=... <dockerhub-user>/earthpulse
```

Keys are passed at run time; `.env` files are kept out of the image.

## Deploy

| Part | Service | Notes |
|---|---|---|
| App | Render web service (free plan) | Backend serves the frontend; about 2 GB RAM for the full 7-day harmonization |
| Low-memory mode | `EARTHPULSE_LITE=1`, `FIRMS_MAX_DETECTIONS=15000`, `FIRMS_GLOBE_SAMPLES_PER_SENSOR=1500`, `MALLOC_ARENA_MAX=2` | No PyTorch import (baseline RL, persistence forecast); 7-day requests served from the 24 h feed |
| CI | GitHub Actions | `.github/workflows/ci.yml` |

## Configuration

Settings come from `.env`; see `.env.example`.

| Var | Default | Meaning |
|---|---|---|
| `PORT` | `8050` | App port |
| `FIRMS_REFRESH_HOURS`, `FIRMS_AUTO_DOWNLOAD` | `3`, `true` | Re-download and re-harmonize interval; download when no cache exists |
| `FIRMS_AUTOLOAD_GLOBE`, `FIRMS_GLOBE_SAMPLES_PER_SENSOR` | `true`, `5000` | Fill the globe with live detections |
| `AGENT_LLM_PROVIDER` | none | `openai`, `anthropic` or `nvidia`; without a key agents answer from tool outputs |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `NVIDIA_API_KEY` and `*_CHAT_MODEL` | none | LLM providers |
| `LANGSMITH_*` | — | Optional tracing |
| `GOOGLE_EARTH_API_KEY` | none | Google Earth 3D tiles |
| `ALERT_FRP_WARN_MW`, `ALERT_FRP_CRIT_MW`, `ALERT_NEW_CLUSTER_MIN` | `500`, `1000`, `10` | Alert thresholds |
| `DATABASE_URL`, `POSTGRES_*` | Compose defaults | PostgreSQL |
| `EARTHPULSE_LITE`, `FIRMS_MAX_DETECTIONS`, `MALLOC_ARENA_MAX` | unset | Low-memory hosting |

## Reliability

| Layer | What it does |
|---|---|
| Data | Scheduled FIRMS refresh in the background; cached feeds keep serving if a download fails |
| Viewport | Queries are bounded by the camera view and clustered by altitude, so the browser never loads every pixel |
| Agents | Work without any LLM key (evidence-only reports); a scope guard refuses off-topic questions |
| Memory | A lite mode keeps peak memory under 512 MB |
| Tests | Offline pytest suites for harmonization, ML / RL, RAG and the agent API |

## Limitations

- A hotspot is a thermal detection, not a confirmed fire; NRT records are later replaced by science-quality products.
- The matcher benchmark uses simulated VIIRS pixels: it validates the algorithm, not real-world sensor agreement.
- Seven days of history is a short record for the forecaster; gains over persistence are modest.
- The risk index ranks observed activity; it is not a validated ignition probability.
- The RL environment is a simplified fire model; the classifier uses weak labels.

## Security and privacy

- Keys live only in `.env` or host settings, never in the repository.
- Only questions and tool results go to an LLM, and only when a key is set.
- The hand-gesture tracker runs on-device (MediaPipe WASM); camera frames never leave the browser.

## Credits

- Fire detections: NASA FIRMS (MODIS and VIIRS NRT). Weather: NASA POWER. Borders: Natural Earth.
- Open-source packages: FastAPI, scikit-learn, PyTorch, XGBoost, Gymnasium, H3, LangChain, LangGraph, CesiumJS, d3-geo, MediaPipe, Prometheus, Grafana.
- Original full write-up: [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md).
- License: none yet; all rights reserved by the author until one is added.

## Team

| Name | Role | GitHub |
|---|---|---|
| Tanmoy Chowdhury Turjo | Project author | [@Turjo101365](https://github.com/Turjo101365) |

---

<p align="center"><sub>Part of <a href="https://github.com/Turjo101365">Tanmoy Chowdhury Turjo</a>’s portfolio · <a href="https://turjo-portfolio.onrender.com">turjo-portfolio.onrender.com</a></sub></p>
