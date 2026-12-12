<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/banner-dark.svg">
  <img alt="EarthPulse 3D: See every fire twice. Count it once." src="docs/brand/banner-light.svg" width="100%">
</picture>

<p align="center"><b lang="bn">প্রতিটি আগুন দুবার দেখুন, একবার গুনুন</b><br><sub>"See every fire twice. Count it once."</sub></p>

**Wildfire hotspot intelligence built for the NASA Space Apps Challenge 2026, where it reached the finals.** EarthPulse pulls NASA FIRMS near-real-time fire detections from the MODIS and VIIRS sensors, links observations of the same fire into one event, builds a burning-activity calendar, and layers machine learning, reinforcement-learning response planning and a multi-agent AI copilot on a 3D globe — in English and Bangla.

![NASA Space Apps 2026: Finalist](https://img.shields.io/badge/NASA%20Space%20Apps%202026-Finalist-B91C1C) ![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-1F1214?logo=python) ![FastAPI: backend](https://img.shields.io/badge/FastAPI-backend-1F1214?logo=fastapi) ![CesiumJS: 3D globe](https://img.shields.io/badge/CesiumJS-3D%20globe-1F1214) ![LangGraph: agents](https://img.shields.io/badge/LangGraph-agents-1F1214)

|  |  |
| --- | --- |
| **Live app** | <https://earthpulse-ae81.onrender.com> (free hosting: the first visit can take about a minute while it wakes) |
| **Challenge** | NASA Space Apps Challenge 2026 · *Harmonization of MODIS and VIIRS Hot Spots* |
| **Repository** | https://github.com/Turjo101365/earthpulse |

<p align="center">
  <img src="docs/screens/overview.webp" width="1200" alt="EarthPulse overview in dark mode: a globe of harmonized fires and MODIS, VIIRS and fire-event counts">
</p>

**Contents:** [In 30 seconds](#in-30-seconds) · [How it works](#how-it-works) · [What's inside](#whats-inside) · [Screenshots](#screenshots) · [Tech stack](#tech-stack) · [Quick start](#quick-start) · [Project structure](#project-structure) · [Limitations](#limitations) · [Team](#team) · [Full documentation](docs/DOCUMENTATION.md)

## In 30 seconds

- **The problem.** MODIS and VIIRS see the same fires at different resolutions, times and footprints, so their hotspot feeds disagree and double-count.
- **What we built.** A platform that matches the two sensor families into single fire events and shows them on a camera-driven 3D globe.
- **How we use AI.** ML classifies, forecasts and flags anomalies; RL plans fire-team response; a LangGraph copilot writes evidence-based reports. The harmonized calendar stays the core deliverable.
- **Where it stands.** Live, finalist at NASA Space Apps 2026. Matcher benchmark F1 0.997; 122,522 detections harmonized into 64,762 events over 24 h.

## How it works

```mermaid
flowchart LR
  A["NASA FIRMS feeds<br/>MODIS · VIIRS NOAA-20/21 · S-NPP"] --> B["Footprint-aware matcher<br/>±120 min · never drops a pixel"]
  B --> C["Fire events +<br/>activity calendar"]
  C --> D["ML layer<br/>RF · GRU · Isolation Forest"]
  C --> E["RL response<br/>DQN · PPO"]
  D --> F["LangGraph copilot<br/>reports & alerts"]
  E --> F
  C --> G["3D CesiumJS globe<br/>LOD clustering"]
```

## What's inside

| For | What they get |
| --- | --- |
| Analysts | Daily, monthly and hour-of-day fire calendars split by MODIS+VIIRS / MODIS-only / VIIRS-only; MODIS vs VIIRS comparison; printable reports |
| Responders | Next-24 h activity forecast per region, anomaly alerts, and fire-team dispatch plans from trained DQN / PPO agents |
| Everyone | 3D globe and 2D GIS views with level-of-detail clustering, Earth Impact page, PulseAI copilot, English / বাংলা and light / dark modes |

## Screenshots

Every page, one picture each. Captured from the live site.

<table>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/overview.webp" alt="Overview"><br><sub><b>Overview</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/globe.webp" alt="3D globe"><br><sub><b>3D globe</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/firms-2d.webp" alt="FIRMS 2D map"><br><sub><b>FIRMS 2D map</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/impact.webp" alt="Earth Impact"><br><sub><b>Earth Impact</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/intel.webp" alt="Fire Intel"><br><sub><b>Fire Intel</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/response.webp" alt="Response AI"><br><sub><b>Response AI</b></sub></td></tr>
</table>

## Tech stack

| Layer | Technology |
| --- | --- |
| Backend | Python, FastAPI, scikit-learn, PyTorch (GRU), XGBoost, Gymnasium, H3 |
| AI | LangGraph multi-agent supervisor, LangSmith tracing, OpenAI / Anthropic / NVIDIA (optional) |
| Frontend | CesiumJS, d3-geo, vanilla JS, MediaPipe hand gestures (WASM) |
| Ops | Docker Compose, PostgreSQL + pgvector, Prometheus, Grafana |

## Quick start

```bash
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r backend/requirements.txt
python -m uvicorn backend.main:app --port 8050
```

Open <http://localhost:8050/>. The first request downloads the FIRMS feeds; the agents run without an LLM key (evidence-only reports).

## Project structure

```text
backend/
├── main.py              FastAPI app, REST endpoints, static routing
├── spatial_index.py     viewport bounding-box filter and level-of-detail clustering
├── ml_harmonization.py  MODIS ⇄ VIIRS footprint matcher and FRP calibration
├── app/                 ml/, rl/, agents/, rag/, chat/, alerts/, analytics/, reports/, telemetry/
├── db/                  database init and manager
└── tests/               offline tests on synthetic fixtures
frontend/
├── index.html           CesiumJS globe and the mission-control UI
├── js/                  globe, FIRMS layer, intelligence, chat and hand-tracking controllers
└── impact.html, rl.html, architecture.html
knowledge/               RAG knowledge base (NASA, datasets, ML, glossary)
observability/           Prometheus + Grafana
```

## Limitations

- Measured numbers come from the live feeds on a given date and change as the feeds update.
- The matcher benchmark uses simulated VIIRS pixels — it validates the algorithm, not real-world sensor agreement.
- Seven days of history is a short record for the forecaster; gains over persistence are modest.

## Team

| Name | Role | GitHub |
| --- | --- | --- |
| Tanmoy Chowdhury Turjo | Project author | [@Turjo101365](https://github.com/Turjo101365) |

## Licence

No licence file has been added yet; all rights reserved by the authors until one is.

## Acknowledgements

Fire detections from NASA FIRMS (MODIS and VIIRS near-real-time feeds). Built for the NASA Space Apps Challenge 2026 (*Harmonization of MODIS and VIIRS Hot Spots*), where it reached the finals.

---

<p align="center"><sub>Part of <a href="https://github.com/Turjo101365">Tanmoy Chowdhury Turjo</a>’s portfolio · <a href="https://turjo-portfolio.onrender.com">turjo-portfolio.onrender.com</a></sub></p>
