/**
 * EarthPulse 3D - intelligence_controller.js
 *
 * Fire Intelligence page:
 *   1. Global overview KPIs              5. Anomalies + 24 h activity forecast
 *   2. MODIS vs VIIRS + harmonization    6. RL decision support (DQN / PPO vs baselines)
 *   3. Harmonized fire activity calendar 7. Multi-agent AI (LangGraph) + LangSmith status
 *   4. Activity risk zones               8. Alerts, reports, limitations, data sources
 *
 * Every number on the page comes from the /api/intel, /api/ml, /api/rl/v2,
 * /api/agent, /api/alerts and /api/reports endpoints.
 */
(function () {
    'use strict';

    // Colours come from the theme tokens (theme_orbit.css) so charts follow light/dark mode
    const COLORS = {};
    function readColors() {
        const page = document.getElementById('fullscreen-page-intelligence') || document.documentElement;
        const cs = getComputedStyle(page);
        const v = (name, fb) => (cs.getPropertyValue(name) || '').trim() || fb;
        Object.assign(COLORS, {
            both: v('--o-both', '#7c3aed'), modis: v('--o-modis', '#ea580c'), viirs: v('--o-viirs', '#0284c7'),
            text: v('--o-ink-2', '#4f4740'), grid: v('--o-line', '#e2d9cd'), muted: v('--o-muted', '#857b71'),
            brand: v('--o-brand', '#2a1a12')
        });
    }
    readColors();
    const POLICY_LABEL = {
        dqn: 'DQN', ppo: 'PPO', nearest_team_first: 'Nearest team first',
        highest_risk_first: 'Highest risk first', fifo: 'FIFO', random: 'Random'
    };

    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const fmt = (n, d = 0) => (n === null || n === undefined || Number.isNaN(n)) ? '—' : Number(n).toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: 0 });
    const pct = (n) => (n === null || n === undefined) ? '—' : `${(n * 100).toFixed(1)}%`;

    async function api(url, opts = {}) {
        const res = await fetch(url, opts);
        if (!res.ok) {
            let detail = `${res.status}`;
            try { detail = (await res.json()).detail || detail; } catch (_) { /* ignore */ }
            throw new Error(detail);
        }
        return res.json();
    }

    class IntelligenceController {
        constructor() {
            this.root = document.getElementById('intel-root');
            this.status = document.getElementById('intel-status');
            this.regionSel = document.getElementById('intel-region');
            this.windowSel = document.getElementById('intel-window');
            this.refreshBtn = document.getElementById('intel-refresh');
            this.charts = {};
            this.loaded = false;
            this.loading = false;
            if (!this.root) return;
            this.renderSkeleton();
            this.bind();
        }

        get region() { return this.regionSel?.value || ''; }
        get windowVal() { return this.windowSel?.value || '24h'; }
        q(extra = {}) {
            const p = new URLSearchParams({ window: this.windowVal, ...extra });
            if (this.region) p.set('region', this.region);
            return p.toString();
        }

        bind() {
            this.regionSel?.addEventListener('change', () => this.load(true));
            this.windowSel?.addEventListener('change', () => this.load(true));
            this.refreshBtn?.addEventListener('click', () => this.refreshFirms());
            this.root.addEventListener('click', (e) => {
                const fly = e.target.closest('[data-fly]');
                if (fly) {
                    const [lat, lon, alt] = fly.dataset.fly.split(',').map(Number);
                    window.pageController?.showPage('globe');
                    setTimeout(() => window.cameraController?.flyToCoordinates(lon, lat, alt || 250000), 300);
                }
                const act = e.target.closest('[data-action]');
                if (act) this.handleAction(act.dataset.action, act);
            });
            this.root.addEventListener('submit', (e) => {
                if (e.target.id === 'intel-agent-form') { e.preventDefault(); this.askAgent(); }
            });
        }

        // ------------------------------------------------------------------
        renderSkeleton() {
            this.root.innerHTML = `
            <section class="intel-section">
                <div class="intel-kpis" id="intel-kpis"></div>
            </section>

            <section class="intel-section">
                <h3 class="intel-h">Fire activity calendar <small>harmonized events per day, split by sensor agreement</small></h3>
                <div class="intel-grid-2">
                    <div class="intel-card"><div class="intel-chart"><canvas id="intel-cal-chart"></canvas></div></div>
                    <div class="intel-card"><div class="intel-card-title">Diurnal pattern (UTC hour × day)</div><div id="intel-diurnal" class="intel-heat"></div></div>
                </div>
            </section>

            <section class="intel-section">
                <h3 class="intel-h">MODIS vs VIIRS <small>footprint-aware spatio-temporal matching with full provenance</small></h3>
                <div class="intel-grid-2">
                    <div class="intel-card"><div class="intel-card-title">FRP distribution by sensor</div><div class="intel-chart"><canvas id="intel-frp-chart"></canvas></div></div>
                    <div class="intel-card" id="intel-harmonization"></div>
                </div>
            </section>

            <section class="intel-section">
                <h3 class="intel-h">Risk, anomalies &amp; forecast <small>activity risk index · Isolation Forest · GRU</small></h3>
                <div class="intel-grid-2">
                    <div class="intel-card" id="intel-risk"></div>
                    <div class="intel-card" id="intel-anomalies"></div>
                </div>
                <div class="intel-grid-2">
                    <div class="intel-card" id="intel-forecast"></div>
                    <div class="intel-card" id="intel-models"></div>
                </div>
            </section>

            <section class="intel-section">
                <h3 class="intel-h">RL decision support <small>simulated response allocation · R = −(αT + βD + γC + δE)</small></h3>
                <div class="intel-grid-2">
                    <div class="intel-card"><div class="intel-card-title">Benchmark: mean episode return (higher is better)</div><div class="intel-chart"><canvas id="intel-rl-chart"></canvas></div><div id="intel-rl-table"></div></div>
                    <div class="intel-card" id="intel-rl-plan"></div>
                </div>
            </section>

            <section class="intel-section">
                <h3 class="intel-h">AI research assistant <small>LangChain tools · LangGraph multi-agent · LangSmith tracing</small></h3>
                <div class="intel-grid-2">
                    <div class="intel-card" id="intel-agent-graph"></div>
                    <div class="intel-card">
                        <form id="intel-agent-form" class="intel-agent-form">
                            <input id="intel-agent-input" type="text" placeholder="e.g. Show high-risk fire zones in Brazil and which need emergency attention" autocomplete="off">
                            <button type="submit" class="intel-btn-primary">Ask agents</button>
                        </form>
                        <div class="intel-prompt-chips">
                            ${['Compare MODIS and VIIRS fire detections in California',
                               'Show unusual FRP activity in Africa',
                               'Which regions have the highest fire risk?',
                               'Generate an emergency response simulation report for Australia',
                               'বাংলাদেশে আগুনের ঝুঁকি কেমন?'].map(t => `<button type="button" class="intel-chip" data-action="prompt" data-text="${esc(t)}">${esc(t)}</button>`).join('')}
                        </div>
                        <div id="intel-agent-answer" class="intel-agent-answer"></div>
                    </div>
                </div>
            </section>

            <section class="intel-section">
                <h3 class="intel-h">Alerts &amp; reports</h3>
                <div class="intel-grid-2">
                    <div class="intel-card" id="intel-alerts"></div>
                    <div class="intel-card" id="intel-reports"></div>
                </div>
            </section>

            <section class="intel-section">
                <h3 class="intel-h">What it can't do</h3>
                <div class="intel-limits">
                    <div><strong>Detections, not confirmed fires</strong><p>A hotspot is a thermal anomaly seen from orbit. Industry, gas flares and volcanoes also appear.</p></div>
                    <div><strong>NRT data gets replaced</strong><p>FIRMS near-real-time records are superseded by science-quality products after ~2–5 months. Use standard products for research.</p></div>
                    <div><strong>Risk index ≠ ignition probability</strong><p>Risk zones rank observed activity. They are not a validated forecast of where new fires will start.</p></div>
                    <div><strong>RL runs in a simulation</strong><p>Dispatch plans come from a simplified fire model with simulated population exposure. They are never operational orders.</p></div>
                    <div><strong>Weak labels</strong><p>The hotspot classifier learns from FIRMS confidence and multi-day persistence, not field-verified labels.</p></div>
                    <div><strong>Bounding-box regions</strong><p>Named regions are rectangles, so neighbouring countries can be included.</p></div>
                </div>
                <div class="intel-sources">
                    <span>Data sources</span>
                    <a href="https://firms.modaps.eosdis.nasa.gov/" target="_blank" rel="noopener">NASA FIRMS (MODIS C6.1, VIIRS 375 m NOAA-20/21, S-NPP)</a>
                    <a href="https://power.larc.nasa.gov/" target="_blank" rel="noopener">NASA POWER weather</a>
                    <a href="https://h3geo.org/" target="_blank" rel="noopener">H3 hexagonal grid</a>
                </div>
            </section>`;
        }

        // ------------------------------------------------------------------
        async load(force = false) {
            if (!this.root || this.loading) return;
            if (this.loaded && !force) return;
            this.loading = true;
            this.setStatus(`Harmonizing NASA FIRMS ${this.windowVal === '7d' ? '7-day (first load ~30 s)' : '24 h'} detections…`, 'busy');
            try {
                if (this.regionSel && this.regionSel.options.length <= 1) await this.loadRegions();
                const [summary, cal, sensors] = await Promise.all([
                    api(`/api/intel/summary?${this.q()}`),
                    api(`/api/intel/calendar?${this.q()}`),
                    api(`/api/intel/sensors?${this.q()}`),
                ]);
                this.renderKpis(summary);
                this.renderCalendar(cal);
                this.renderSensors(sensors);
                const sampleNote = summary.sampled && summary.feed_totals
                    ? ` · analysed sample of ${fmt(summary.feed_totals.total)} feed detections (low-memory host: all MODIS, even VIIRS sample)` : '';
                this.setStatus(`Source: ${summary.source} · ${fmt(summary.raw_detections)} detections → ${fmt(summary.harmonized_events)} harmonized events · ${summary.region}${sampleNote}`, 'ok');
                this.loaded = true;
                // Secondary panels load independently so one slow model does not block the page
                this.loadRisk(); this.loadAnomalies(); this.loadForecast(); this.loadModels();
                this.loadRL(); this.loadAgentGraph(); this.loadAlerts(); this.renderReports();
            } catch (err) {
                this.setStatus(`Could not load fire data: ${err.message}. Use “Refresh FIRMS” or load a dataset.`, 'error');
            } finally {
                this.loading = false;
            }
        }

        async loadRegions() {
            try {
                const data = await api('/api/intel/regions');
                Object.keys(data.regions).forEach(name => {
                    const o = document.createElement('option');
                    o.value = name; o.textContent = name.replace(/\b\w/g, c => c.toUpperCase());
                    this.regionSel.appendChild(o);
                });
            } catch (_) { /* region list is optional */ }
        }

        setStatus(text, kind) {
            if (!this.status) return;
            this.status.textContent = text;
            this.status.dataset.kind = kind || '';
        }

        chart(id, config) {
            if (typeof Chart === 'undefined') return;
            const el = document.getElementById(id);
            if (!el) return;
            this.charts[id]?.destroy();
            readColors();
            Chart.defaults.color = COLORS.text;
            Chart.defaults.font.family = 'Inter, system-ui, sans-serif';
            this.charts[id] = new Chart(el, config);
        }

        // ------------------------------------------------------------------
        renderKpis(s) {
            const m = s.by_match_type || {};
            const items = [
                ['Raw detections', fmt(s.raw_detections), Object.entries(s.by_sensor_family || {}).map(([k, v]) => `${k} ${fmt(v)}`).join(' · ')],
                ['Harmonized fire events', fmt(s.harmonized_events), 'MODIS pixels + grouped VIIRS pixels'],
                ['Confirmed by both sensors', fmt(m['MODIS+VIIRS'] || 0), `MODIS only ${fmt(m.MODIS_ONLY || 0)} · VIIRS only ${fmt(m.VIIRS_ONLY || 0)}`],
                ['Total FRP', `${fmt(s.frp_total_mw)} MW`, `mean ${fmt(s.frp_mean_mw, 1)} · p95 ${fmt(s.frp_p95_mw, 1)} MW`],
                ['Night-time share', pct(s.night_fraction), Object.entries(s.by_satellite || {}).map(([k, v]) => `${k} ${fmt(v)}`).join(' · ')],
            ];
            document.getElementById('intel-kpis').innerHTML = items.map(([l, v, sub]) =>
                `<div class="intel-kpi"><div class="intel-kpi-l">${esc(l)}</div><div class="intel-kpi-v">${v}</div><div class="intel-kpi-s">${esc(sub)}</div></div>`).join('');
        }

        restyleCharts() {
            readColors();
            if (this.last?.cal) this.renderCalendar(this.last.cal);
            if (this.last?.sensors) this.renderSensors(this.last.sensors);
            if (this.last?.bench) this.renderRLBenchmark(this.last.bench, {});
        }

        renderCalendar(cal) {
            this.last = { ...(this.last || {}), cal };
            const d = cal.daily || [];
            this.chart('intel-cal-chart', {
                type: 'bar',
                data: {
                    labels: d.map(r => r.period),
                    datasets: [
                        { label: 'MODIS + VIIRS', data: d.map(r => r.modis_viirs), backgroundColor: COLORS.both, stack: 's' },
                        { label: 'MODIS only', data: d.map(r => r.modis_only), backgroundColor: COLORS.modis, stack: 's' },
                        { label: 'VIIRS only', data: d.map(r => r.viirs_only), backgroundColor: COLORS.viirs, stack: 's' },
                    ]
                },
                options: {
                    responsive: true, maintainAspectRatio: false,
                    plugins: { legend: { position: 'bottom' }, tooltip: { mode: 'index' } },
                    scales: { x: { stacked: true, grid: { display: false } }, y: { stacked: true, grid: { color: COLORS.grid } } }
                }
            });
            const rows = cal.diurnal || [];
            const max = Math.max(1, ...rows.flatMap(r => r.hours));
            const heat = document.getElementById('intel-diurnal');
            heat.innerHTML = rows.length ? `
                <div class="intel-heat-grid" style="--cols:24">
                    <div></div>${Array.from({ length: 24 }, (_, h) => `<div class="intel-heat-h">${h % 3 === 0 ? h : ''}</div>`).join('')}
                    ${rows.map(r => `<div class="intel-heat-d">${r.date.slice(5)}</div>` + r.hours.map((v, h) =>
                        `<div class="intel-heat-c" title="${r.date} ${h}:00 UTC — ${v} events" style="--a:${(Math.sqrt(v / max)).toFixed(3)}"></div>`).join('')).join('')}
                </div>
                <p class="intel-note">Bands reflect satellite overpass times (Terra ≈10:30, Aqua and VIIRS ≈13:30 local), not when fires start.</p>`
                : '<p class="intel-empty">No dated events.</p>';
        }

        renderSensors(data) {
            this.last = { ...(this.last || {}), sensors: data };
            const s = data.sensors || {};
            const labels = Object.keys(s.MODIS?.frp_histogram || s.VIIRS?.frp_histogram || {});
            this.chart('intel-frp-chart', {
                type: 'bar',
                data: {
                    labels: labels.map(l => `${l} MW`),
                    datasets: ['MODIS', 'VIIRS'].filter(k => s[k]).map(k => ({
                        label: `${k} (${fmt(s[k].detections)})`,
                        data: labels.map(l => s[k].frp_histogram[l]),
                        backgroundColor: k === 'MODIS' ? COLORS.modis : COLORS.viirs
                    }))
                },
                options: {
                    responsive: true, maintainAspectRatio: false,
                    plugins: { legend: { position: 'bottom' } },
                    scales: { x: { grid: { display: false } }, y: { type: 'logarithmic', grid: { color: COLORS.grid }, title: { display: true, text: 'detections (log)' } } }
                }
            });
            const m = data.matching || {};
            const c = m.frp_calibration || {};
            document.getElementById('intel-harmonization').innerHTML = `
                <div class="intel-card-title">Harmonization metrics <span class="intel-tag">${esc(m.matcher_version || '')}</span></div>
                <table class="intel-table">
                    <tr><td>MODIS match rate (co-observed)</td><td>${pct(m.modis_match_rate_coobserved)}</td></tr>
                    <tr><td>VIIRS match rate (co-observed)</td><td>${pct(m.viirs_match_rate_coobserved)}</td></tr>
                    <tr><td>Co-observed MODIS / VIIRS</td><td>${fmt(m.co_observed?.modis)} / ${fmt(m.co_observed?.viirs)}</td></tr>
                    <tr><td>Mean match distance</td><td>${fmt(m.mean_match_distance_km, 3)} km</td></tr>
                    <tr><td>Mean time gap</td><td>${fmt(m.mean_time_gap_min, 1)} min</td></tr>
                    <tr><td>VIIRS pixels per matched MODIS pixel</td><td>${fmt(m.viirs_pixels_per_modis_match, 2)}</td></tr>
                    <tr><td>FRP calibration (log-log)</td><td>a=${fmt(c.intercept_a, 3)}, b=${fmt(c.slope_b, 3)}, r=${fmt(c.pearson_r_log, 3)} (n=${fmt(c.pairs_used)})</td></tr>
                </table>
                <div class="intel-row-actions">
                    <button class="intel-btn-secondary" data-action="benchmark-matcher">Run controlled matching benchmark</button>
                </div>
                <div id="intel-matcher-bench" class="intel-note">Time window ${fmt(m.params?.time_window_min)} min: Aqua's drifted orbit puts it ~1.5–2 h after NOAA-20/21, so a 60 min window misses most real co-observations.</div>`;
        }

        async loadRisk() {
            const el = document.getElementById('intel-risk');
            el.innerHTML = '<div class="intel-card-title">Activity risk zones</div><p class="intel-empty">Loading…</p>';
            try {
                const d = await api(`/api/intel/risk-zones?${this.q({ top_k: 10 })}`);
                el.innerHTML = `<div class="intel-card-title">Activity risk zones <span class="intel-tag">H3 res ${d.h3_resolution}</span></div>
                    <table class="intel-table intel-table-rows"><thead><tr><th>Level</th><th>Index</th><th>Events</th><th>FRP (MW)</th><th></th></tr></thead><tbody>
                    ${(d.zones || []).map(z => `<tr><td><span class="intel-level" data-level="${esc(z.risk_level)}">${esc(z.risk_level)}</span></td><td>${z.risk_index}</td><td>${fmt(z.events)}</td><td>${fmt(z.frp_total_mw)}</td>
                        <td><button class="intel-link" data-fly="${z.latitude},${z.longitude},300000">Fly to ↗</button></td></tr>`).join('')}
                    </tbody></table><p class="intel-note">${esc(d.method || '')}</p>`;
            } catch (err) { el.innerHTML = `<div class="intel-card-title">Activity risk zones</div><p class="intel-empty">${esc(err.message)}</p>`; }
        }

        async loadAnomalies() {
            const el = document.getElementById('intel-anomalies');
            el.innerHTML = '<div class="intel-card-title">Anomalies (Isolation Forest)</div><p class="intel-empty">Loading…</p>';
            try {
                const d = await api(`/api/ml/anomalies?${this.q({ top_k: 8 })}`);
                const spikes = (d.frp_spikes || []).slice(0, 3);
                el.innerHTML = `<div class="intel-card-title">Anomalies (Isolation Forest) <span class="intel-tag">${fmt(d.flagged)} flagged / ${fmt(d.cell_days)} cell-days</span></div>
                    ${(d.anomalies || []).length ? `<ul class="intel-list">${d.anomalies.map(a => `<li>
                        <div><strong>${esc(a.date)}</strong> · ${fmt(a.events)} events · ${fmt(a.frp_total_mw)} MW <button class="intel-link" data-fly="${a.latitude},${a.longitude},250000">Fly to ↗</button></div>
                        <div class="intel-sub">${esc(a.reasons.join(', '))} · score ${a.anomaly_score}</div></li>`).join('')}</ul>` : `<p class="intel-empty">${esc(d.detail || 'No anomalies')}</p>`}
                    ${spikes.length ? `<div class="intel-sub">FRP spikes above p99.9 (${fmt(d.frp_spike_threshold_mw)} MW): ${spikes.map(s => `${fmt(s.harmonized_frp)} MW`).join(', ')}</div>` : ''}`;
            } catch (err) { el.innerHTML = `<div class="intel-card-title">Anomalies</div><p class="intel-empty">${esc(err.message)}</p>`; }
        }

        async loadForecast() {
            const el = document.getElementById('intel-forecast');
            el.innerHTML = '<div class="intel-card-title">Next 24 h activity forecast</div><p class="intel-empty">Loading 7-day history…</p>';
            try {
                const p = new URLSearchParams({ window: '7d', top_k: 8 });
                if (this.region) p.set('region', this.region);
                const d = await api(`/api/ml/activity-forecast?${p}`);
                el.innerHTML = `<div class="intel-card-title">Next 24 h activity forecast <span class="intel-tag">${esc(d.model)}</span></div>
                    <table class="intel-table intel-table-rows"><thead><tr><th>Region centre</th><th>Last 24 h</th><th>Next 24 h</th><th>Trend</th></tr></thead><tbody>
                    ${(d.regions || []).map(r => `<tr><td><button class="intel-link" data-fly="${r.latitude},${r.longitude},900000">${r.latitude}, ${r.longitude}</button></td><td>${fmt(r.last_24h_events)}</td><td>${fmt(r.forecast_next_24h)}</td>
                        <td><span class="intel-trend" data-trend="${r.trend}">${r.trend}</span></td></tr>`).join('')}</tbody></table>`;
            } catch (err) { el.innerHTML = `<div class="intel-card-title">Next 24 h activity forecast</div><p class="intel-empty">${esc(err.message)}</p>`; }
        }

        async loadModels() {
            const el = document.getElementById('intel-models');
            try {
                const d = await api('/api/ml/advanced/status');
                const rf = d.models.random_forest_hotspot_classifier || {};
                const gru = d.models.gru_activity_forecaster || {};
                const job = d.job || {};
                el.innerHTML = `<div class="intel-card-title">ML models</div>
                    <table class="intel-table">
                        <tr><td>XGBoost fire spread risk</td><td>${esc(d.models.xgboost_fire_risk.status)}</td></tr>
                        <tr><td>Random Forest hotspot classes</td><td>${rf.status === 'TRAINED' ? `macro F1 ${rf.macro_f1} · PR-AUC ${Object.entries(rf.pr_auc || {}).map(([k, v]) => `${k.split('_')[0]} ${v}`).join(', ')}` : 'not trained'}</td></tr>
                        <tr><td>GRU 24 h forecast (MAE)</td><td>${gru.gru ? `GRU ${gru.gru.mae} vs persistence ${gru.baselines.persistence.mae} vs ridge ${gru.baselines.ridge_lags.mae}` : 'not trained'}</td></tr>
                        <tr><td>Isolation Forest anomalies</td><td>fit on demand</td></tr>
                    </table>
                    <div class="intel-row-actions"><button class="intel-btn-secondary" data-action="train-ml" ${job.status === 'RUNNING' ? 'disabled' : ''}>${job.status === 'RUNNING' ? 'Training…' : 'Retrain RF + GRU (7 days)'}</button></div>
                    <p class="intel-note">Spatial-block (RF) and chronological (GRU) splits avoid leakage. RF labels are weak labels.</p>`;
            } catch (err) { el.innerHTML = `<div class="intel-card-title">ML models</div><p class="intel-empty">${esc(err.message)}</p>`; }
        }

        async loadRL() {
            try {
                const st = await api('/api/rl/v2/status');
                this.renderRLBenchmark(st.last_benchmark, st);
            } catch (err) {
                document.getElementById('intel-rl-table').innerHTML = `<p class="intel-empty">${esc(err.message)}</p>`;
            }
            this.renderRLPlanPlaceholder();
        }

        renderRLBenchmark(b, st) {
            const table = document.getElementById('intel-rl-table');
            const training = Object.entries(st?.training || {}).filter(([, v]) => v.status === 'RUNNING').map(([k]) => k.toUpperCase());
            const actions = `<div class="intel-row-actions">
                <button class="intel-btn-secondary" data-action="rl-benchmark">Run benchmark (100 episodes)</button>
                <button class="intel-btn-secondary" data-action="rl-train" data-algo="dqn">Train DQN</button>
                <button class="intel-btn-secondary" data-action="rl-train" data-algo="ppo">Train PPO</button></div>
                ${training.length ? `<p class="intel-note">Training in background: ${training.join(', ')}</p>` : ''}`;
            if (b) this.last = { ...(this.last || {}), bench: b };
            if (!b) { table.innerHTML = '<p class="intel-empty">No benchmark yet.</p>' + actions; return; }
            const order = b.ranking;
            this.chart('intel-rl-chart', {
                type: 'bar',
                data: {
                    labels: order.map(k => POLICY_LABEL[k] || k),
                    datasets: [{
                        label: 'mean return', data: order.map(k => b.results[k].mean_return),
                        backgroundColor: order.map(k => (k === 'dqn' || k === 'ppo') ? COLORS.both : COLORS.muted)
                    }]
                },
                options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } },
                    scales: { x: { grid: { color: COLORS.grid } }, y: { grid: { display: false } } } }
            });
            table.innerHTML = `<table class="intel-table intel-table-rows"><thead><tr><th>Policy</th><th>Return ± sd</th><th>Damage</th><th>Response (h)</th><th>Cost</th></tr></thead><tbody>
                ${order.map(k => { const r = b.results[k]; return `<tr><td>${esc(POLICY_LABEL[k] || k)}</td><td>${r.mean_return} ± ${r.std_return}</td><td>${r.mean_damage}</td><td>${r.mean_response_time_h}</td><td>${r.mean_cost}</td></tr>`; }).join('')}
                </tbody></table><p class="intel-note">${esc(b.episodes)} seeded episodes, ${esc(b.n_clusters)} clusters, ${esc(b.n_teams)} teams. ${esc(b.note)}</p>${actions}`;
        }

        renderRLPlanPlaceholder() {
            document.getElementById('intel-rl-plan').innerHTML = `<div class="intel-card-title">Response plan for the selected region</div>
                <p class="intel-sub">Builds a scenario from the strongest harmonized events in ${esc(this.region || 'the whole dataset')}, adds NASA POWER wind and humidity, and runs every policy on it.</p>
                <div class="intel-row-actions"><button class="intel-btn-primary" data-action="rl-recommend">Simulate response plan</button></div>
                <div id="intel-rl-plan-body"></div>`;
        }

        async recommend() {
            const body = document.getElementById('intel-rl-plan-body');
            body.innerHTML = '<p class="intel-empty">Simulating…</p>';
            try {
                const d = await api(`/api/rl/v2/recommend?${this.q({ teams: 3, clusters: 10 })}`);
                body.innerHTML = `<p><strong>Best policy:</strong> ${esc(POLICY_LABEL[d.best_policy] || d.best_policy)} · wind ${fmt(d.scenario.wind_ms, 1)} m/s · RH ${fmt(d.scenario.humidity_pct)}% <span class="intel-sub">(${esc(d.scenario.weather_source)})</span></p>
                    <ol class="intel-list intel-plan">${d.dispatch_plan.slice(0, 8).map(s => `<li>t+${s.t_h} h · team ${s.team + 1} → ${esc(s.label)} · ${fmt(s.harmonized_frp)} MW · travel ${s.travel_h} h
                        ${s.latitude != null ? `<button class="intel-link" data-fly="${s.latitude},${s.longitude},60000">Fly to ↗</button>` : ''}</li>`).join('')}</ol>
                    <p class="intel-note">${esc(d.disclaimer)} Exposure: ${esc(d.scenario.exposure)}.</p>`;
            } catch (err) { body.innerHTML = `<p class="intel-empty">${esc(err.message)}</p>`; }
        }

        async loadAgentGraph() {
            const el = document.getElementById('intel-agent-graph');
            try {
                const g = await api('/api/agent/graph');
                const nodes = [
                    ['supervisor', 'Supervisor', 'routes the question, resolves the region'],
                    ['satellite', 'Satellite agent', 'MODIS/VIIRS, harmonization, calendar'],
                    ['prediction', 'Prediction agent', 'risk zones, anomalies, GRU, RF, weather'],
                    ['rl', 'RL decision agent', 'DQN / PPO vs baselines'],
                    ['research', 'Research agent', 'NASA documentation RAG'],
                    ['report', 'Report agent', 'grounded answer, map action, charts'],
                ];
                el.innerHTML = `<div class="intel-card-title">Agent graph <span class="intel-tag">${esc(g.engine)}</span></div>
                    <div class="intel-flow">${nodes.map(([id, t, d], i) => `<div class="intel-node" data-node="${id}"><strong>${t}</strong><span>${d}</span></div>${i < nodes.length - 1 ? '<div class="intel-arrow">↓</div>' : ''}`).join('')}</div>
                    <table class="intel-table">
                        <tr><td>LLM</td><td>${g.llm.configured ? esc(`${g.llm.provider_class} · ${g.llm.model}`) : 'not configured: answers are assembled from tool outputs'}</td></tr>
                        <tr><td>LangSmith tracing</td><td>${g.langsmith_tracing ? 'enabled' : 'off (set LANGSMITH_API_KEY)'}</td></tr>
                        <tr><td>Tools</td><td>${g.tools.map(t => `<code>${esc(t.name)}</code>`).join(' ')}</td></tr>
                    </table>`;
            } catch (err) { el.innerHTML = `<p class="intel-empty">${esc(err.message)}</p>`; }
        }

        async askAgent(text) {
            const input = document.getElementById('intel-agent-input');
            const out = document.getElementById('intel-agent-answer');
            const message = (text || input.value || '').trim();
            if (!message) return;
            input.value = message;
            out.innerHTML = '<p class="intel-empty">Agents working… (Supervisor → specialists → Report)</p>';
            document.querySelectorAll('.intel-node').forEach(n => n.classList.remove('ran'));
            try {
                const d = await api('/api/agent/chat', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ message })
                });
                (d.metadata.trace || []).forEach(t => document.querySelector(`.intel-node[data-node="${t.node}"]`)?.classList.add('ran'));
                const md = window.chatController?.renderMarkdown ? window.chatController.renderMarkdown(d.answer) : esc(d.answer).replace(/\n/g, '<br>');
                const trace = (d.metadata.trace || []).map(t => `${t.node} ${t.ms} ms`).join(' → ');
                out.innerHTML = `<div class="intel-agent-meta">${esc(d.metadata.plan_reason)} · ${esc(trace)}</div>
                    <div class="intel-agent-md">${md}</div>
                    ${d.action ? `<button class="intel-btn-secondary" data-fly="${d.action.params.lat},${d.action.params.lon},${d.action.params.alt}">Show on 3D globe ↗</button>` : ''}`;
            } catch (err) { out.innerHTML = `<p class="intel-empty">${esc(err.message)}</p>`; }
        }

        async loadAlerts() {
            const el = document.getElementById('intel-alerts');
            el.innerHTML = '<div class="intel-card-title">Alerts</div><p class="intel-empty">Evaluating rules…</p>';
            try {
                const d = await api(`/api/alerts?${this.region ? `region=${encodeURIComponent(this.region)}` : ''}`);
                el.innerHTML = `<div class="intel-card-title">Alerts <span class="intel-tag">${Object.entries(d.counts || {}).map(([k, v]) => `${v} ${k}`).join(' · ') || 'none'}</span></div>
                    <ul class="intel-list intel-alerts">${(d.alerts || []).slice(0, 12).map(a => `<li data-sev="${a.severity}">
                        <div><span class="intel-sev">${esc(a.severity)}</span> <strong>${esc(a.title)}</strong>
                        ${a.latitude != null ? `<button class="intel-link" data-fly="${a.latitude},${a.longitude},200000">Fly to ↗</button>` : ''}</div>
                        <div class="intel-sub">${esc(a.type)} · ${esc(a.message)}</div></li>`).join('') || '<li>No alerts.</li>'}</ul>
                    <p class="intel-note">${esc(d.note || '')}</p>`;
            } catch (err) { el.innerHTML = `<div class="intel-card-title">Alerts</div><p class="intel-empty">${esc(err.message)}</p>`; }
        }

        renderReports() {
            const r = this.region ? `&region=${encodeURIComponent(this.region)}` : '';
            document.getElementById('intel-reports').innerHTML = `<div class="intel-card-title">Reports</div>
                <p class="intel-sub">Overview, calendar, sensor comparison, risk zones, anomalies, forecast, alerts, simulated RL plan and limitations for ${esc(this.region || 'the whole dataset')}.</p>
                <div class="intel-row-actions">
                    <a class="intel-btn-primary" href="/api/reports/fire-summary?format=html${r}" target="_blank" rel="noopener">Open printable report (PDF)</a>
                    <a class="intel-btn-secondary" href="/api/reports/fire-summary?format=md${r}" target="_blank" rel="noopener">Markdown</a>
                    <a class="intel-btn-secondary" href="/api/reports/fire-summary?format=json${r}" target="_blank" rel="noopener">JSON</a>
                </div>
                <p class="intel-note">API docs for every endpoint: <a href="/docs" target="_blank" rel="noopener">/docs</a></p>`;
        }

        // ------------------------------------------------------------------
        async handleAction(action, el) {
            if (action === 'prompt') { this.askAgent(el.dataset.text); return; }
            if (action === 'rl-recommend') { this.recommend(); return; }
            el.disabled = true;
            const original = el.textContent;
            try {
                if (action === 'benchmark-matcher') {
                    el.textContent = 'Running…';
                    const d = await api(`/api/intel/harmonization?window=${this.windowVal}&evaluate=true`);
                    const b = d.controlled_benchmark;
                    document.getElementById('intel-matcher-bench').innerHTML = b.status === 'OK'
                        ? `<strong>Controlled benchmark</strong> (${fmt(b.true_pairs)} simulated VIIRS pairs around ${fmt(b.modis_sampled)} real MODIS pixels): precision ${b.precision}, recall ${b.recall}, F1 ${b.f1}. Validates the algorithm, not real-world sensor agreement.`
                        : esc(b.detail || b.status);
                } else if (action === 'train-ml') {
                    el.textContent = 'Training…';
                    await api('/api/ml/advanced/train?models=rf,gru&window=7d', { method: 'POST' });
                    this.pollJob(() => this.loadModels(), '/api/ml/advanced/status', s => s.job?.status !== 'RUNNING');
                    return;
                } else if (action === 'rl-benchmark') {
                    el.textContent = 'Running…';
                    const b = await api('/api/rl/v2/benchmark?episodes=100', { method: 'POST' });
                    this.renderRLBenchmark(b, {});
                } else if (action === 'rl-train') {
                    el.textContent = 'Started…';
                    await api(`/api/rl/v2/train?algo=${el.dataset.algo}`, { method: 'POST' });
                    this.pollJob(() => this.loadRL(), '/api/rl/v2/status', s => s.training?.[el.dataset.algo]?.status !== 'RUNNING');
                    return;
                }
            } catch (err) {
                alert(`Action failed: ${err.message}`);
            } finally {
                if (document.body.contains(el)) { el.disabled = false; el.textContent = original; }
            }
        }

        pollJob(onDone, url, isDone) {
            const tick = async () => {
                try {
                    const s = await api(url);
                    if (isDone(s)) { onDone(); return; }
                } catch (_) { /* keep polling */ }
                setTimeout(tick, 5000);
            };
            setTimeout(tick, 3000);
        }

        async refreshFirms() {
            this.refreshBtn.disabled = true;
            this.setStatus('Downloading the latest NASA FIRMS NRT feeds and re-running harmonization…', 'busy');
            try {
                await api(`/api/intel/refresh?window=${this.windowVal}`, { method: 'POST' });
                this.pollJob(() => { this.refreshBtn.disabled = false; this.load(true); }, '/api/intel/status',
                    s => s.jobs?.[`refresh_${this.windowVal}`]?.status !== 'RUNNING');
            } catch (err) {
                this.refreshBtn.disabled = false;
                this.setStatus(`Refresh failed: ${err.message}`, 'error');
            }
        }
    }

    const boot = () => { window.intelligenceController = new IntelligenceController(); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
    else boot();
})();
