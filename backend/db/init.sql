-- =============================================================================
-- EarthPulse 3D: NASA Multi-Sensor Geospatial Database Initialization
-- Includes pgvector extension for RAG embeddings & spatial indexing
-- =============================================================================

-- Enable pgvector extension for high-performance similarity search
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Active Satellite Fire Hotspots Table
CREATE TABLE IF NOT EXISTS hotspots (
    id VARCHAR(128) PRIMARY KEY,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    brightness DOUBLE PRECISION,
    frp DOUBLE PRECISION DEFAULT 0.0,
    confidence DOUBLE PRECISION DEFAULT 80.0,
    acq_date VARCHAR(32),
    acq_time VARCHAR(32),
    satellite VARCHAR(64),
    instrument VARCHAR(64),
    daynight VARCHAR(16),
    risk_level VARCHAR(32),
    h3_index VARCHAR(64),
    raw_payload JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Spatial and Telemetry Indexes for fast bounding box filtering
CREATE INDEX IF NOT EXISTS idx_hotspots_coords ON hotspots (latitude, longitude);
CREATE INDEX IF NOT EXISTS idx_hotspots_frp ON hotspots (frp);
CREATE INDEX IF NOT EXISTS idx_hotspots_satellite ON hotspots (satellite);
CREATE INDEX IF NOT EXISTS idx_hotspots_h3 ON hotspots (h3_index);

-- 2. RAG Knowledge Base & Embeddings (Vector Database)
CREATE TABLE IF NOT EXISTS rag_embeddings (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    category VARCHAR(64),
    content TEXT NOT NULL,
    embedding vector(1536),
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. PulseAI Copilot & Incident Logs
CREATE TABLE IF NOT EXISTS chat_audit_logs (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(64),
    user_query TEXT NOT NULL,
    copilot_response TEXT NOT NULL,
    model VARCHAR(64),
    latency_ms DOUBLE PRECISION,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Seed initial test verification row
INSERT INTO hotspots (id, latitude, longitude, brightness, frp, confidence, acq_date, acq_time, satellite, instrument, daynight, risk_level, h3_index)
VALUES ('NASA_TEST_001', 23.8103, 90.4125, 335.5, 45.2, 92.0, '2026-10-07', '12:00', 'NOAA-20', 'VIIRS', 'D', 'HIGH', '8828308281fffff')
ON CONFLICT (id) DO NOTHING;

-- =============================================================================
-- Fire intelligence schema (harmonization provenance, ML, RL, agents, alerts)
-- The engines currently compute these in memory; the tables define the
-- persistence layout so raw and harmonized records stay separate and every
-- harmonized event can be traced back to its source MODIS / VIIRS detections.
-- =============================================================================

CREATE TABLE IF NOT EXISTS raw_hotspots (
    id VARCHAR(128) PRIMARY KEY,
    sensor_family VARCHAR(8) NOT NULL CHECK (sensor_family IN ('MODIS', 'VIIRS', 'CUSTOM')),
    satellite VARCHAR(32) NOT NULL,
    source_product VARCHAR(32),
    processing_version VARCHAR(32),
    observation_status VARCHAR(16),            -- NRT | STANDARD
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    acq_datetime TIMESTAMPTZ,
    frp DOUBLE PRECISION,
    confidence DOUBLE PRECISION,
    brightness DOUBLE PRECISION,
    bright_bg DOUBLE PRECISION,
    scan DOUBLE PRECISION,
    track DOUBLE PRECISION,
    daynight CHAR(1),
    ingested_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_raw_hotspots_time ON raw_hotspots (acq_datetime);
CREATE INDEX IF NOT EXISTS idx_raw_hotspots_geo ON raw_hotspots (latitude, longitude);

CREATE TABLE IF NOT EXISTS harmonized_hotspots (
    harmonized_id VARCHAR(32) PRIMARY KEY,
    matcher_version VARCHAR(32) NOT NULL,
    match_type VARCHAR(16) NOT NULL,           -- MODIS+VIIRS | MODIS_ONLY | VIIRS_ONLY | OTHER
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    acq_datetime TIMESTAMPTZ,
    harmonized_frp DOUBLE PRECISION,            -- MODIS-equivalent FRP
    frp_modis DOUBLE PRECISION,
    frp_viirs_sum DOUBLE PRECISION,
    confidence DOUBLE PRECISION,
    modis_ids TEXT[] NOT NULL DEFAULT '{}',     -- provenance: references raw_hotspots.id
    viirs_ids TEXT[] NOT NULL DEFAULT '{}',
    max_match_distance_km DOUBLE PRECISION,
    max_time_gap_min DOUBLE PRECISION,
    h3_cell VARCHAR(20),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_harmonized_time ON harmonized_hotspots (acq_datetime);
CREATE INDEX IF NOT EXISTS idx_harmonized_h3 ON harmonized_hotspots (h3_cell);

CREATE TABLE IF NOT EXISTS fire_risk_predictions (
    id BIGSERIAL PRIMARY KEY,
    h3_cell VARCHAR(20) NOT NULL,
    method VARCHAR(64) NOT NULL,
    risk_index DOUBLE PRECISION,
    risk_level VARCHAR(16),
    forecast_next_24h DOUBLE PRECISION,
    computed_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS anomaly_events (
    id BIGSERIAL PRIMARY KEY,
    h3_cell VARCHAR(20) NOT NULL,
    event_date DATE NOT NULL,
    anomaly_score DOUBLE PRECISION,
    reasons TEXT[],
    computed_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rl_episodes (
    id BIGSERIAL PRIMARY KEY,
    policy VARCHAR(32) NOT NULL,
    seed INTEGER,
    episode_return DOUBLE PRECISION,
    damage DOUBLE PRECISION,
    response_time_h DOUBLE PRECISION,
    cost DOUBLE PRECISION,
    exposure DOUBLE PRECISION,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rl_recommendations (
    id BIGSERIAL PRIMARY KEY,
    region VARCHAR(64),
    best_policy VARCHAR(32),
    dispatch_plan JSONB,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ai_agent_traces (
    run_id UUID PRIMARY KEY,
    question TEXT NOT NULL,
    plan TEXT[],
    region VARCHAR(64),
    trace JSONB,
    llm_used BOOLEAN,
    total_ms DOUBLE PRECISION,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS alerts (
    id VARCHAR(32) PRIMARY KEY,
    alert_type VARCHAR(32) NOT NULL,
    severity VARCHAR(16) NOT NULL,
    title TEXT,
    message TEXT,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    evidence JSONB,
    generated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS generated_reports (
    id BIGSERIAL PRIMARY KEY,
    region VARCHAR(64),
    format VARCHAR(8),
    content TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
