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

**Contents:** [In 30 seconds](#in-30-seconds) · [How it works](#how-it-works) · [What's inside](#whats-inside) · [Screenshots](#screenshots) · [Tech stack](#tech-stack) · [Quick start](#quick-start) · [Limitations](#limitations) · [Team](#team) · [Full technical documentation](#full-technical-documentation)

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

## Full technical documentation

The complete original write-up — architecture, API reference, configuration and design notes — is kept below unchanged.

<details>
<summary><b>Open the full documentation</b></summary>

# 🌍 EarthPulse 3D: Camera-Driven Geospatial Wildfire & Biosphere Telemetry

[![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![CesiumJS](https://img.shields.io/badge/CesiumJS-1.119-689F38.svg?logo=cesium&logoColor=white)](https://cesium.com/platform/cesiumjs/)
[![NASA FIRMS](https://img.shields.io/badge/NASA%20FIRMS-MODIS%20%26%20VIIRS-E31B23.svg?logo=nasa&logoColor=white)](https://firms.modaps.eosdis.nasa.gov/)
[![MediaPipe](https://img.shields.io/badge/MediaPipe-Hand%20Tracking%20WASM-007ACC.svg?logo=google&logoColor=white)](https://developers.google.com/mediapipe)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**EarthPulse 3D** is an enterprise-grade, camera-driven orbital geospatial monitoring platform engineered with **FastAPI**, **CesiumJS**, and **WebAssembly (WASM)**. Built to process massive-scale environmental telemetry from NASA's Earth Observing System satellites (**Terra**, **Aqua**, **Suomi-NPP**, and **NOAA-20**), EarthPulse dynamically harmonizes multi-sensor active fire observations, performs viewport-bounded spatial querying with altitude-driven Level-of-Detail (LOD) clustering, and renders high-fidelity 3D/2D planetary visual analytics in real time.

- **Repository**: [https://github.com/Turjo101365/EarthPulse](https://github.com/Turjo101365/EarthPulse)
- **Primary Stack**: FastAPI (Python 3.10+) • CesiumJS 1.119 • MediaPipe Vision WASM • Glassmorphism UI
- **Default Port**: `http://localhost:8050` (Local / Docker ready)
- **Spatial Engine**: Bounding-Box Dynamic Quadtree/Grid LOD Indexing with debounced camera tracking

---

## Table of Contents
1. [Fire Intelligence Platform (v3)](#fire-intelligence-platform-v3)
1. [Why EarthPulse?](#why-earthpulse)
2. [What EarthPulse Does](#what-earthpulse-does)
3. [Camera-Driven Telemetry Lifecycle](#camera-driven-telemetry-lifecycle)
4. [System Architecture](#system-architecture)
5. [Level of Detail (LOD) Dynamic Hierarchy](#level-of-detail-lod-dynamic-hierarchy)
6. [Dual-View Paradigm: 3D Globe vs. NASA FIRMS 2D GIS](#dual-view-paradigm-3d-globe-vs-nasa-firms-2d-gis)
7. [Project Structure](#project-structure)
8. [Local Development & Setup](#local-development--setup)
9. [Camera & AI Hand Gesture Navigation](#camera--ai-hand-gesture-navigation)
10. [REST API Documentation](#rest-api-documentation)
11. [Brand Identity & Logo Suite](#brand-identity--logo-suite)
12. [Testing & Quality Assurance](#testing--quality-assurance)
13. [Project Context & Engineering Background](#project-context--engineering-background)
14. [Roadmap & Future Enhancements](#roadmap--future-enhancements)
15. [License & Acknowledgments](#license--acknowledgments)

---

## Fire Intelligence Platform (v3)

EarthPulse v3 turns the hotspot viewer into a **satellite data + ML + RL + agentic AI** platform for the NASA Space Apps challenge *Harmonization of MODIS and VIIRS Hot Spots*. The core deliverable stays the harmonized burning-activity calendar; the ML, RL and agent layers support it.

| Module | What it does | Where |
|:---|:---|:---|
| **Footprint-aware matcher** | Links every VIIRS pixel to the MODIS pixel whose footprint contains it (distance ≤ ½·MODIS diagonal + ½·VIIRS diagonal + 0.4 km, \|Δt\| ≤ 120 min). Groups unmatched VIIRS pixels per overpass. Never drops or edits an observation: each event keeps `modis_ids` / `viirs_ids`. Fits a log-log FRP calibration on matched pairs. | `backend/app/harmonizer/matching.py` |
| **Fire activity calendar** | Daily, monthly and hour-of-day × day calendars split into MODIS+VIIRS / MODIS-only / VIIRS-only events. | `backend/app/harmonizer/fire_calendar.py` |
| **Random Forest classifier** | Vegetation fire / possible false detection / other thermal anomaly from radiometry, pixel geometry, solar time and density (weak labels). | `backend/app/ml/hotspot_classifier.py` |
| **GRU forecaster** | Next-24 h event count per H3-res-2 region from 48 h of hourly history; learns a correction on top of persistence. | `backend/app/ml/activity_forecaster.py` |
| **Isolation Forest** | Unusual H3-res-4 cell-days with human-readable reasons, plus FRP spikes above p99.9. | `backend/app/ml/anomaly_detector.py` |
| **RL decision support** | Gymnasium `FireResponseEnv` (N fire clusters, K teams, reward `R = −(αT + βD + γC + δE)`), trained **DQN** and **PPO** agents benchmarked against FIFO, nearest-team-first, highest-risk-first and random. | `backend/app/rl/` |
| **LangGraph multi-agent** | Supervisor → Satellite / Prediction / RL / Research agents → Report agent, built on LangChain tools. Works without an LLM key (evidence-only report); with OpenAI, Anthropic or NVIDIA (Nemotron) keys it routes and writes with the LLM. LangSmith traces every run when `LANGSMITH_API_KEY` is set. | `backend/app/agents/` |
| **Hybrid RAG** | Header-aware chunks of `knowledge/` (23 documents, incl. a fire remote-sensing glossary), BM25 + word/char TF-IDF (+ OpenAI embeddings when a key is set) fused with reciprocal-rank fusion, Bangla/Banglish query expansion, cited extractive answers without an LLM, and a scope guard that refuses off-topic questions. Evaluation on 25 EN/BN questions: hit@1 0.88, hit@3 1.0, MRR 0.93, out-of-scope refusal 100 % (`GET /api/rag/v2/eval`). | `backend/app/rag/hybrid.py`, `backend/app/rag/evaluation.py` |
| **Smart PulseAI routing** | Each chat question goes to the engine that answers it best: science questions to RAG, live-data questions (regions, counts, risk, comparisons, plans) to the LangGraph agents, "fly to X" / "যাও" to instant navigation. Bangla questions get Bangla agent reports. | `backend/app/chat/smart_router.py` |
| **Alerts & reports** | FRP spikes, anomalies, new clusters, Very High zones, rising forecasts and data freshness; printable HTML (save as PDF), Markdown and JSON reports. | `backend/app/alerts/`, `backend/app/reports/` |
| **Background ingestion** | Re-downloads the FIRMS 24 h and 7 day NRT feeds (MODIS, VIIRS NOAA-20/21, S-NPP) every `FIRMS_REFRESH_HOURS` and re-harmonizes. | `backend/app/core/hotspot_store.py` |
| **Web UI** | **Overview** landing page with an animated orbital-dawn hero, a rotating d3-geo globe of the day's harmonized fires, EN / বাংলা and light / dark modes; **Fire Intel** dashboard; Earth Impact, Architecture, RL, Grafana and LangSmith pages restyled in the same theme. The PulseAI chat gains a **Multi-Agent** toggle. | `frontend/js/overview_controller.js`, `frontend/js/ov_globe.js`, `frontend/js/intelligence_controller.js`, `frontend/css/theme_orbit.css`, `frontend/css/pages_orbit.css` |
| **Live globe data** | On startup the 3D globe and Earth Impact page are filled with real FIRMS NRT detections (MODIS, VIIRS NOAA-20/21) when no dataset was uploaded (`FIRMS_AUTOLOAD_GLOBE`). Countries come from Natural Earth borders, and the 7-day trend comes from the harmonized 7-day feed (no synthetic back-fill). | `backend/app/core/countries.py`, `backend/spatial_index.py` |

### Measured results (NASA FIRMS NRT, 25 Nov – 2 Dec 2026)

These numbers come from the live feeds on the date above and will change as the feeds update.

- **Harmonization (24 h):** 122,522 detections (7,102 MODIS, 115,420 VIIRS) → 64,762 events; 35.6 % of co-observed MODIS pixels matched, 3.6 VIIRS pixels per matched MODIS pixel, mean distance 0.89 km, mean time gap 99 min. Aqua's drifted orbit now crosses ~1.5–2 h after NOAA-20/21, which is why the default window is 120 min rather than 60.
- **Matcher validation:** on a controlled benchmark (simulated VIIRS pixels placed in and around real MODIS footprints) precision 0.996, recall 0.998, F1 0.997. This validates the algorithm, not real-world sensor agreement.
- **Random Forest (7 days, spatial 2° block hold-out):** vegetation fire F1 0.95, possible false detection F1 0.82, static thermal anomaly F1 0.25 (PR-AUC 0.34); macro F1 0.67. Static sources are hard to separate from radiometry alone.
- **GRU 24 h forecast (chronological split):** MAE 24.8 / RMSE 69.9 events vs persistence 25.8 / 71.9 and ridge 31.4 / 97.6. A modest gain; 7 days is a short record.
- **Isolation Forest:** recall@K = 1.0 on injected extreme cell-days.
- **RL (200 seeded episodes, 10 clusters, 3 teams):** nearest-team-first −42.4, PPO −43.6, DQN −43.9, highest-risk-first −66.3, FIFO −66.6, random −81.3 (mean return; std ≈ 18). The learned agents match the strongest heuristic within noise and beat the other baselines by ~35 %.

### Quick start

```bash
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r backend/requirements.txt
```

```bash
python -m uvicorn backend.main:app --port 8050
```

Open `http://localhost:8050/` for the Overview and `#intelligence` for Fire Intel. The first request downloads the FIRMS feeds. To retrain the models on the latest 7 days:

```bash
curl -X POST "http://localhost:8050/api/ml/advanced/train?models=rf,gru&window=7d"
```

```bash
curl -X POST "http://localhost:8050/api/rl/v2/train?algo=ppo"
```

Tests run offline on synthetic fixtures:

```bash
python -m pytest backend/tests -q
```

### Low-memory deployment (Render free plan)

The full platform needs ~2 GB RAM (7-day harmonization). On a 512 MB host set:

| Variable | Value | Effect |
|:---|:---|:---|
| `EARTHPULSE_LITE` | `1` | PyTorch is never imported (RL runs the baseline policies, the forecast uses persistence); 7-day requests are served from the 24 h feed |
| `FIRMS_MAX_DETECTIONS` | `15000` | Keeps every MODIS pixel plus an even VIIRS sample, applied before caching |
| `FIRMS_GLOBE_SAMPLES_PER_SENSOR` | `1500` | Detections loaded onto the 3D globe |
| `MALLOC_ARENA_MAX` | `2` | Stops glibc from holding freed memory |

Measured peak RSS with these settings: ~465 MB, including a FIRMS refresh and multi-agent chats.

### New API endpoints

| Method | Route | Purpose |
|:---:|:---|:---|
| `GET` | `/api/intel/summary`, `/calendar`, `/sensors`, `/events`, `/risk-zones` | Harmonized data views (`region=brazil` or `region=N,S,E,W`, `window=24h|7d`) |
| `GET` | `/api/intel/harmonization?evaluate=true` | Matcher metrics + controlled benchmark |
| `POST` | `/api/intel/refresh` | Download FIRMS feeds and re-harmonize (background) |
| `GET` | `/api/ml/anomalies`, `/api/ml/activity-forecast`, `/api/ml/hotspot-classes` | Isolation Forest, GRU, Random Forest |
| `POST` | `/api/ml/advanced/train` | Retrain RF + GRU (background) |
| `GET/POST` | `/api/rl/v2/status`, `/train`, `/benchmark`, `/recommend` | RL agents, benchmark, simulated response plan |
| `POST` | `/api/agent/chat` | LangGraph multi-agent answer with trace, map action and charts |
| `GET` | `/api/agent/graph`, `/api/agent/runs` | Graph, tools, LLM / LangSmith status, recent runs |
| `GET` | `/api/alerts`, `/api/reports/fire-summary?format=html|md|json` | Alerts and reports |
| `GET` | `/api/weather?lat=&lon=` | NASA POWER daily weather |

### Limitations

- A hotspot is a thermal detection, not a confirmed fire. NRT records are replaced by science-quality products after ~2–5 months.
- The risk index ranks observed activity; it is not a validated ignition probability.
- The RL environment is a simplified fire model with simulated population exposure. Its plans are decision-support experiments, never operational orders.
- The classifier uses weak labels. SAC and multi-agent PPO (MAPPO) are not implemented yet.
- Results are computed in memory; `backend/db/init.sql` defines the tables for persisting raw, harmonized, prediction, RL, agent and alert records.

---

## Why EarthPulse?

Global wildfires and biomass burning events release gigatons of $CO_2$, destroy critical biodiversity, and cause catastrophic economic disruptions across vulnerable biomes—from the Amazon Basin, Siberian Taiga, and Australian Bush to South Asian agricultural fire zones. However, classical remote-sensing portals suffer from significant architectural bottlenecks:

- **Viewport Telemetry Explosion**: Rendering hundreds of thousands of active raw satellite coordinates globally in browser WebGL contexts creates severe memory bloat, frame drops, and browser crashes.
- **Sensor Discrepancy & Scale Mismatch**: NASA FIRMS operates two divergent sensor constellations with conflicting spatial footprints: **MODIS** (1,000m resolution, multi-decade historical baseline) and **VIIRS** (375m resolution, higher sensitivity to small sub-pixel fires). Merging these feeds without normalization creates distorted risk metrics.
- **Static Map Limitations**: Traditional 2D GIS portals lack global planetary context, terrain elevation depth, and immersive orbital exploration required for crisis management and research.
- **Lack of Real-Time Viewport Analytics**: Users zooming into a specific country, division, or city often cannot get localized, instant breakdowns of Fire Radiative Power (FRP), day/night passes, or environmental burned area calculations without heavy manual polygon queries.

**EarthPulse solves this through an engineered separation of concerns**:
1. **Camera-Driven Viewport Filtering**: The browser camera acts as a dynamic spatial query generator. Camera movements continuously transmit the visible geographic bounding box (`North, South, East, West`) and altitude to the backend, loading only visible data.
2. **Altitude-Adaptive Level of Detail (LOD)**: From high-orbit Space View (>3,500 km) down to high-precision street-level inspections (<50 km), the spatial index dynamically switches between macro grid clustering, regional grouping, and raw individual detections to maintain 60 FPS performance.
3. **Multi-Sensor Harmonization Core**: Standardizes Fire Radiative Power (MW) across MODIS and VIIRS, normalizes spatial resolution deltas, and computes machine-learning fire probability scores.
4. **Instant Dual-Mode Morphing**: Effortlessly switches between photorealistic 3D orbital space and an equirectangular 2D NASA FIRMS GIS projection without page reloads.

---

## What EarthPulse Does

- **Camera-Driven Orbital Streaming**: Continuous debounced telemetry streaming synchronized with CesiumJS camera altitude, orientation, and geographic viewport bounding coordinates.
- **5-Stage Altitude LOD Pipeline**: Automatic transition across 5 discrete LOD tiers: Macro Space Density ➔ Continental Clustering ➔ Country Divisions ➔ District Detections ➔ High-Precision Telemetry Inspection.
- **Multi-Sensor Harmonization (MODIS & VIIRS)**: Ingestion and standardization of MODIS (Terra/Aqua, 1km) and VIIRS (S-NPP/NOAA-20, 375m) observations into unified risk levels (`CRITICAL`, `HIGH`, `MODERATE`, `LOW`).
- **Environmental Impact Analytics Engine**: Real-time calculations of total burned area ($km^2$ and hectares), carbon emissions ($Mt\ CO_2$), methane release ($kt\ CH_4$), and total thermal energy ($GW$).
- **Dual 3D / 2D GIS Projections**: One-click smooth camera morph between 3D photorealistic Cesium globe and 2D equirectangular NASA FIRMS GIS map.
- **Historical 7-Day Time-Lapse Player**: Dynamic timeline scrubber enabling day-by-day analysis (`Today` through `T-6`) with automated play/pause animation.
- **AI Hand-Gesture Navigation (MediaPipe WASM)**: Touchless orbital navigation via webcam—pan, zoom, lock, and fly-to gestures powered by local WebAssembly machine learning.
- **Global OSM Photon Geocoding**: Instant search bar with worldwide location resolution and automatic camera fly-to altitude based on place hierarchy (country, administrative, city).
- **Secure Architecture**: Server-side `.env` configuration pattern protecting Google Earth API keys while providing clean `/api/config` hydration to client applications.

---

## Camera-Driven Telemetry Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor User as Researcher / Operator
    participant Camera as CesiumJS Camera Tracker
    participant Service as DataService (Debounce)
    participant API as FastAPI Backend (/api/hotspots)
    participant Index as SpatialHotspotIndex
    participant HUD as Telemetry HUD & 3D Layer

    User->>Camera: Pan / Zoom / Rotate Earth
    Camera->>Camera: Compute Bounding Box (N, S, E, W) & Altitude
    Camera->>Service: Trigger debounced query (250ms)
    Service->>API: GET /api/hotspots?north=..&south=..&altitude=..&time_range=..
    activate API
    API->>Index: query(north, south, east, west, altitude, sensor)
    activate Index
    Index->>Index: Spatial Bounding Box Filter
    Index->>Index: Evaluate LOD Tier (1 to 5)
    alt Altitude > 300,000 m (LOD 1 - 3)
        Index->>Index: Execute Spatial Grid Clustering
    else Altitude <= 300,000 m (LOD 4 - 5)
        Index->>Index: Retain Individual MODIS / VIIRS Hotspots
    end
    Index->>Index: Compute Local Viewport Summary (FRP, Counts, Emissions)
    Index-->>API: Return LOD Metadata, Summary & Items
    deactivate Index
    API-->>Service: JSON Response (200 OK)
    deactivate API
    Service->>HUD: Update Left Panel Stats, Sensor Bars & FRP Peak
    Service->>HUD: Render 3D Hotspot Billboards / Cluster Badges
```

---

## System Architecture

```mermaid
flowchart TB
    subgraph CLIENT["Client Tier (Browser WebGL & WebAssembly)"]
        UI["Glassmorphic Telemetry HUD & Command Center"]
        CESIUM["CesiumJS 3D Virtual Globe Engine"]
        FIRMS_2D["NASA FIRMS 2D Equirectangular Morph Layer"]
        HAND_AI["MediaPipe Hand Gesture Tracker (WASM)"]
        DATA_SVC["Client DataService (Debounced REST Client)"]
    end

    subgraph BACKEND["Application Tier — FastAPI Server (Port 8050)"]
        ROUTING["API Routing & CORS Middleware"]
        CONFIG_MGR["Environment Config Service (.env Secure Hydration)"]
        GEO_PROXY["Photon Komoot Geocoder Proxy & Cache"]

        subgraph CORE["Geospatial & Harmonization Engine"]
            SPATIAL["SpatialHotspotIndex (BBox Filter & Grid Cluster)"]
            LOD_EVAL["Altitude-Driven LOD Tier Evaluator"]
            HARMONIZER["ML Multi-Sensor Harmonization Model"]
            ANALYTICS["FIRMS Environmental Impact Calculator"]
        end
    end

    subgraph DATA_TIER["External Geospatial & Telemetry Feeds"]
        NASA_FEEDS["NASA FIRMS NRT CSVs (MODIS & VIIRS)"]
        GE_TILES["Google Earth 3D Tiles & Imagery API"]
        OSM_GEO["OpenStreetMap / Photon Geocoding API"]
    end

    CLIENT -->|Camera Bounds & Gestures| ROUTING
    ROUTING --> SPATIAL
    SPATIAL --> LOD_EVAL
    SPATIAL --> HARMONIZER
    SPATIAL --> ANALYTICS
    GEO_PROXY --> OSM_GEO
    CESIUM --> GE_TILES
    CORE --> NASA_FEEDS
```

---

## Level of Detail (LOD) Dynamic Hierarchy

To guarantee optimal 60 FPS rendering under massive global point clouds, the system uses an altitude-driven Level of Detail engine:

| Tier | Altitude Threshold | Viewport Scope | Visual Representation | Telemetry Aggregation |
|:---|:---|:---|:---|:---|
| **LOD 1** | **> 3,500 km** | Space View | Global macro-density cells (8.0° grid) | Global Earth summary, MODIS vs. VIIRS breakdown |
| **LOD 2** | **1,200 – 3,500 km** | Continental View | Sub-continental cluster badges (3.0° grid) | Regional fire prevalence, collective FRP, risk score |
| **LOD 3** | **300 – 1,200 km** | Country / Division View | Division clusters (0.8° grid, e.g. Bangladesh sectors) | National statistics, average FRP, burned area estimation |
| **LOD 4** | **50 – 300 km** | City / District View | Discrete hotspot markers (MODIS 1km, VIIRS 375m) | Sub-district point density, peak fire power |
| **LOD 5** | **< 50 km** | High-Precision View | Interactive 3D pulsing markers with click inspection | Complete telemetry (FRP, Kelvin, Confidence %, ML Prob) |

---

## Dual-View Paradigm: 3D Globe vs. NASA FIRMS 2D GIS

EarthPulse provides two complementary views designed for different analytical workflows:

| Feature Dimension | 🌐 3D Photorealistic Globe | 🗺️ NASA FIRMS 2D Equirectangular |
|:---|:---|:---|
| **Projection** | WGS84 Ellipsoid (3D Sphere) | EPSG:4326 Equirectangular Flat Map |
| **Visual Depth** | Planetary atmosphere, terrain elevation, day/night shadow | Global planar overview, uninterrupted borderlines |
| **Camera Dynamics** | Free orbital pitch, yaw, roll, continuous zoom | Seamless 2D pan, planar coordinate tracking |
| **Analytical Use** | Realistic tactical inspection, elevation-aware fly-throughs | Cross-continental comparison, time-lapse GIS auditing |
| **Performance** | Optimized via Cesium WebGL Batching | Zero-altitude distortion, rapid macro scanning |
| **Transition** | Native 3D rendering | Smooth continuous morphing via `viewer.scene.morphTo2D()` |

---

## Project Structure

```text
EarthPulse/
├── .env.example                       # Environment configuration template
├── .gitignore                         # Git exclusion rules (protects .env & virtualenvs)
├── README.md                          # Comprehensive architectural documentation
├── run.sh                             # One-click startup script (auto-venv & launch)
│
├── backend/                           # FastAPI Application & Spatial Core
│   ├── __init__.py                    # Python package declaration
│   ├── main.py                        # REST endpoints, CORS, config & static routing
│   ├── spatial_index.py               # Viewport BBox filter, LOD clustering & analytics
│   ├── ml_harmonization.py            # MODIS & VIIRS cross-sensor harmonization engine
│   ├── data_generator.py              # In-memory hotspot storage & ingestion container
│   └── requirements.txt               # Backend dependencies (FastAPI, Uvicorn, Dotenv)
│
└── frontend/                          # Client-Side Application
    ├── index.html                     # Main glassmorphism UI & Cesium container
    ├── css/
    │   └── styles.css                 # Dark mission-control theme & HUD styles
    ├── js/
    │   ├── app.js                     # CesiumJS initialization & engine lifecycle
    │   ├── camera_controller.js       # Viewport bounding box tracker & fly-to controls
    │   ├── data_service.js            # Debounced backend REST client
    │   ├── firms_controller.js        # FIRMS 2D mode, timeline player & impact drawer
    │   ├── ui_controller.js           # Telemetry cards, HUD charts & inspection modals
    │   ├── hand_tracking.js           # MediaPipe AI hand gesture recognition engine
    │   └── world_atlas.js             # Geographic boundary anchors & coordinates
    │
    ├── assets/
    │   └── logos/                     # 10 Official EarthPulse Brand Design Concepts
    │       ├── logo_concept_01_orbit_pulse.jpg
    │       ├── logo_concept_02_planetary_heartbeat.jpg
    │       ├── logo_concept_03_satellite_mission_emblem.jpg
    │       ├── logo_concept_04_dual_ribbon_sphere.jpg
    │       ├── logo_concept_05_cyber_mesh_matrix.jpg
    │       ├── logo_concept_06_squircle_app_icon.jpg
    │       ├── logo_concept_07_thermal_flare_core.jpg
    │       ├── logo_concept_08_waveform_globe.jpg
    │       ├── logo_concept_09_apex_hexagon_badge.jpg
    │       └── logo_concept_10_kinetic_orbit_rings.jpg
    │
    ├── models/
    │   └── hand_landmarker.task       # MediaPipe Hand Landmarker neural model
    ├── vendor/
    │   └── vision_bundle.mjs          # MediaPipe Vision ESM bundle
    └── wasm/                          # Local WebAssembly binaries for gesture AI
        ├── vision_wasm_internal.wasm
        └── vision_wasm_module_internal.wasm
```

---

## Local Development & Setup

### Prerequisites
- **Python 3.10+** (verified on macOS, Linux, Windows WSL)
- **Modern Browser** with WebGL2 / WebGPU support (Chrome, Edge, Firefox, Safari)
- **Webcam** *(Optional; required only for MediaPipe hand gesture tracking)*

### 1. Clone the Repository
```bash
git clone https://github.com/Turjo101365/EarthPulse.git
cd EarthPulse
```

### 2. Configure Environment Variables
Create a local `.env` file from the provided `.env.example`:
```bash
cp .env.example .env
```
Edit `.env` to include your configuration:
```env
# Google Earth / Maps Platform API Key (Optional for Photorealistic 3D Tiles)
GOOGLE_EARTH_API_KEY=YOUR_GOOGLE_EARTH_API_KEY

# Application Server Port
PORT=8050
```

### 3. Launch with Automated Script
EarthPulse includes an automated setup script that creates a virtual environment, installs dependencies, and boots the server:
```bash
chmod +x run.sh
./run.sh
```

### 4. Or Run Manually
```bash
# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate       # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r backend/requirements.txt

# Start FastAPI Uvicorn Server
uvicorn backend.main:app --host 0.0.0.0 --port 8050 --reload
```

Navigate to **`http://localhost:8050`** in your browser.

---

## Camera & AI Hand Gesture Navigation

EarthPulse supports dual navigation paradigms: standard hardware controls and touchless AI vision controls.

### Hardware Controls (Mouse & Keyboard)
| Action | Input Combination | Operational Behavior |
|:---|:---|:---|
| **Rotate Earth** | Left Click + Drag | Orbits the 3D globe freely around its geographic axis |
| **Zoom In / Out** | Mouse Scroll Wheel / Right Click + Drag | Changes camera altitude continuously from space to street |
| **Tilt / Pitch** | Middle Click + Drag / Ctrl + Left Drag | Adjusts camera angle to inspect terrain slope and horizon |
| **Quick Fly-To** | Quick Select Buttons in Right Drawer | Smooth cinematic flight to Bangladesh, Dhaka, Amazon, etc. |
| **Inspect Fire** | Left Click on any Hotspot Marker | Opens detailed modal card with full telemetry and sensor stats |

### AI Hand Gesture Controls (MediaPipe Vision WASM)
Click the **"🖐️ Enable Hand Tracking"** button in the top navigation to activate webcam-based touchless gesture navigation:

| Gesture Icon | Hand Gesture | Action Performed |
|:---:|:---|:---|
| 🖐️ | **Open Palm** | Rotates and pans the 3D Earth following hand velocity |
| 🤏 | **Pinch (Thumb + Index)** | Dynamic Zoom In (close pinch) and Zoom Out (open pinch) |
| ✊ | **Closed Fist** | Freezes and locks camera in place (Zen viewing mode) |
| 👍 | **Thumbs Up** | Resets camera to global Earth overview (LOD 1 Space View) |
| ✌️ | **Peace Sign (Two Fingers)** | Executes cinematic fly-to directly to Bangladesh sector |
| ☝️ | **Point (Single Finger)** | Casts laser raycast target onto the 3D planetary surface |

---

## REST API Documentation

The FastAPI backend exposes high-throughput endpoints designed for high-frequency viewport tracking and spatial aggregations:

| HTTP Method | Route | Description | Query Parameters |
|:---:|:---|:---|:---|
| `GET` | `/api/config` | Client configuration (Google Earth API key, version) | None |
| `GET` | `/api/health` | Service health status and catalog item counter | None |
| `GET` | `/api/stats/global` | Planet-wide baseline statistics and summaries | None |
| `GET` | `/api/hotspots` | Primary camera viewport endpoint with LOD clustering | `north`, `south`, `east`, `west`, `altitude`, `sensor`, `min_frp`, `time_range`, `daynight` |
| `GET` | `/api/hotspots/{id}` | Detailed telemetry lookup for an individual detection | Path param `id` |
| `GET` | `/api/firms/analytics` | Global environmental impact analytics (emissions, leaderboard, 7-day trend) | `time_range` (`24h`, `48h`, `7d`, `day_0`..`day_6`) |
| `GET` | `/api/geocode` | Global forward geocoding powered by OSM Photon Komoot | `q` (query string, min 2 chars) |

---

## Brand Identity & Logo Suite

Ten distinct brand identity concepts were developed to encapsulate the essence of **EarthPulse**—balancing planetary conservation with aerospace satellite telemetry. All assets are archived in `frontend/assets/logos/`:

| # | Concept Name | Architectural Style | Core Visual Metaphor |
|:---:|:---|:---|:---|
| **01** | **The Orbit Pulse** | Geospatial Startup Mark | Geodesic blue globe sliced by an electric neon-orange orbital trajectory |
| **02** | **Planetary Heartbeat** | Vital Signs / ECG | Electrocardiogram pulse wave transitioning from cyan to fiery magma red |
| **03** | **Satellite Mission Emblem** | NASA Goddard Mission Patch | Orbiting satellite transmitting concentric radar sonar sweeps over Earth |
| **04** | **Dual Ribbon Sphere** | Luxury Abstract 3D | Two intertwining fluid ribbons representing ocean water and thermal fire |
| **05** | **Cyber Mesh Matrix** | Sci-Fi GIS Hotspots | Wireframe globe with luminous telemetry nodes and expanding sonar rings |
| **06** | **Squircle App Icon** | Apple Glassmorphism | Polished titanium dark squircle app icon with central glowing pulse line |
| **07** | **Thermal Flare Core** | Planetary Sensor Core | Concentric orbital rings opening into a radiant solar thermal core |
| **08** | **Waveform Globe** | Eco-Metrics / Equalizer | Vertical audio frequency bars curved dynamically to trace Earth's shape |
| **09** | **Apex Hexagon Badge** | Tactical Aerospace Defense | Gunmetal hexagonal crest enclosing orbital radar surveillance telemetry |
| **10** | **Kinetic Orbit Rings** | Minimalist Swiss Flat Design | Pure circular globe encircled by dual interlocking neon kinetic rings |

---

## Testing & Quality Assurance

EarthPulse maintains strict code health and validation standards:

```bash
# 1. Validate Python backend syntax
python3 -m py_compile backend/*.py

# 2. Validate Frontend JavaScript integrity
for f in frontend/js/*.js; do node -c "$f"; done

# 3. Live API endpoint health verification
curl -s http://localhost:8050/api/health
curl -s "http://localhost:8050/api/hotspots?north=40&south=20&east=100&west=80&altitude=5000000"
curl -s http://localhost:8050/api/firms/analytics
```

---

## Project Context & Engineering Background

EarthPulse was engineered as a high-performance geospatial intelligence system by:
- **Lead Developer**: **Tanmoy Chowdhury Turjo** ([@Turjo101365](https://github.com/Turjo101365))
- **Affiliation**: [Ahsanullah University of Science and Technology (AUST)](https://www.aust.edu/), Department of Computer Science and Engineering
- **Focus Areas**: High-Throughput Geospatial Systems, WebGL Orbital Engines, Computer Vision Telemetry, and Environmental Remote Sensing.

---

## Roadmap & Future Enhancements

- [x] **Automated NASA FIRMS Ingestion Worker**: Background cron scheduler periodically fetching live NRT CSVs from NASA FIRMS servers.
- [ ] **Custom Machine Learning Calibration Panel**: UI slider interface allowing researchers to adjust MODIS vs. VIIRS regression weights in real time.
- [ ] **Wildfire Perimeter Propagation Simulation**: Cellular-automata smoke and fire spread projection based on local wind vectors and vegetation fuel index.
- [ ] **Progressive Web App (PWA) Offline Caching**: Complete offline capability for pre-cached regional tile packages.
- [ ] **Multi-Node Redis Cluster**: Distributed viewport tile caching for concurrent multi-user operations.

---

## License & Acknowledgments

- **License**: Distributed under the [MIT License](LICENSE).
- **Data Providers**: NASA FIRMS (MODIS Terra/Aqua & VIIRS Suomi-NPP/NOAA-20 active fire data).
- **Engines & Tools**: CesiumJS (Analytical Graphics, Inc.), Google Earth 3D Tiles, MediaPipe (Google DeepMind/Research), OpenStreetMap Photon.

</details>

---

<p align="center"><sub>Part of <a href="https://github.com/Turjo101365">Tanmoy Chowdhury Turjo</a>’s portfolio · <a href="https://turjo-portfolio.onrender.com">turjo-portfolio.onrender.com</a></sub></p>
