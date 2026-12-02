/**
 * EarthPulse 3D - ov_globe.js
 * Hero globe: orthographic Earth (Natural Earth 110m land via world-atlas) with the
 * day's harmonized NASA FIRMS fire events. Two polar-orbit "satellites" sweep
 * across the globe; fires inside a swath flare up as it passes, a visual nod to
 * how MODIS and VIIRS actually see fires on each overpass.
 */
(function () {
    'use strict';

    const LAND_URL = 'https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/land-110m.json';
    const TYPE_VAR = ['--o-both', '--o-modis', '--o-viirs', '--o-muted'];

    function cssVar(el, name, fb) {
        return (getComputedStyle(el).getPropertyValue(name) || '').trim() || fb;
    }

    function hexToRgb(c) {
        const m = /^#?([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(c.trim());
        return m ? [parseInt(m[1], 16), parseInt(m[2], 16), parseInt(m[3], 16)] : [234, 88, 12];
    }

    class OverviewGlobe {
        constructor(canvas) {
            this.canvas = canvas;
            this.ctx = canvas.getContext('2d');
            this.points = [];
            this.land = null;
            this.rotation = [-20, -12, 0];
            this.visible = true;
            this.last = performance.now();
            this.sats = [
                { lon: -40, speed: 26, width: 9, varName: '--o-modis' },   // MODIS-like wide swath
                { lon: 110, speed: 34, width: 5, varName: '--o-viirs' },   // VIIRS-like
            ];
            this.ok = typeof d3 !== 'undefined' && d3.geoOrthographic;
            if (!this.ok) return;
            this.projection = d3.geoOrthographic().clipAngle(90).precision(0.6);
            this.path = d3.geoPath(this.projection, this.ctx);
            this.graticule = d3.geoGraticule10();
            this.readTheme();
            this.resize();
            new ResizeObserver(() => this.resize()).observe(canvas);
            new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; }).observe(canvas);
            document.addEventListener('visibilitychange', () => { this.last = performance.now(); });
            this.loadLand();
            requestAnimationFrame((t) => this.frame(t));
        }

        readTheme() {
            const el = this.canvas;
            this.c = {
                ocean1: cssVar(el, '--o-globe-ocean-1', '#efe6da'),
                ocean2: cssVar(el, '--o-globe-ocean-2', '#d9c9b5'),
                land: cssVar(el, '--o-globe-land', '#c9b49a'),
                landLine: cssVar(el, '--o-globe-coast', 'rgba(60,40,25,.25)'),
                grid: cssVar(el, '--o-globe-grid', 'rgba(60,40,25,.10)'),
                atmo: cssVar(el, '--o-accent', '#c2410c'),
                types: TYPE_VAR.map(v => hexToRgb(cssVar(el, v, '#ea580c'))),
                sats: this.sats.map(s => hexToRgb(cssVar(el, s.varName, '#0284c7'))),
            };
        }

        resize() {
            const r = this.canvas.getBoundingClientRect();
            const dpr = Math.min(window.devicePixelRatio || 1, 2);
            this.w = Math.max(1, r.width); this.h = Math.max(1, r.height);
            this.canvas.width = Math.round(this.w * dpr);
            this.canvas.height = Math.round(this.h * dpr);
            this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            this.radius = Math.min(this.w, this.h) * 0.44;
            this.projection.translate([this.w / 2, this.h / 2]).scale(this.radius);
            this.draw(0);
        }

        async loadLand() {
            try {
                const topo = await fetch(LAND_URL).then(r => r.json());
                this.land = topojson.feature(topo, topo.objects.land);
            } catch (_) { this.land = null; /* fires alone still trace the continents */ }
        }

        setPoints(points) {
            // [lat, lon, frp, type]
            this.points = points.map(p => ({ lat: p[0], lon: p[1], r: Math.min(3.2, 0.7 + Math.log10(1 + p[2]) * 0.8), t: p[3] }));
        }

        get motionOff() { return document.documentElement.classList.contains('no-motion') || matchMedia('(prefers-reduced-motion: reduce)').matches; }

        frame(t) {
            const dt = Math.min(0.1, (t - this.last) / 1000);
            this.last = t;
            if (this.visible && !document.hidden && !this.motionOff) {
                this.rotation[0] += dt * 7;               // ~51 s per revolution
                this.sats.forEach(s => { s.lon = ((s.lon + dt * s.speed + 540) % 360) - 180; });
                this.draw(dt);
            } else if (!this.drawnStatic) {
                this.draw(0);
            }
            requestAnimationFrame((tt) => this.frame(tt));
        }

        draw() {
            if (!this.ok) return;
            this.drawnStatic = true;
            const { ctx, w, h, c } = this;
            const [cx, cy, R] = [w / 2, h / 2, this.radius];
            this.projection.rotate(this.rotation);
            ctx.clearRect(0, 0, w, h);

            // atmosphere halo
            const halo = ctx.createRadialGradient(cx, cy, R * 0.96, cx, cy, R * 1.22);
            halo.addColorStop(0, `${c.atmo}55`); halo.addColorStop(1, `${c.atmo}00`);
            ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(cx, cy, R * 1.22, 0, Math.PI * 2); ctx.fill();

            // ocean sphere
            const oc = ctx.createRadialGradient(cx - R * 0.35, cy - R * 0.4, R * 0.1, cx, cy, R);
            oc.addColorStop(0, c.ocean1); oc.addColorStop(1, c.ocean2);
            ctx.fillStyle = oc; ctx.beginPath(); this.path({ type: 'Sphere' }); ctx.fill();

            // graticule
            ctx.strokeStyle = c.grid; ctx.lineWidth = 0.6; ctx.beginPath(); this.path(this.graticule); ctx.stroke();

            // land
            if (this.land) {
                ctx.fillStyle = c.land; ctx.beginPath(); this.path(this.land); ctx.fill();
                ctx.strokeStyle = c.landLine; ctx.lineWidth = 0.6; ctx.stroke();
            }

            // satellite swaths (polar orbits = meridian bands)
            this.sats.forEach((s, i) => {
                const band = { type: 'Polygon', coordinates: [[[s.lon - s.width, -85], [s.lon + s.width, -85], [s.lon + s.width, 85], [s.lon - s.width, 85], [s.lon - s.width, -85]]] };
                const [r, g, b] = c.sats[i];
                ctx.fillStyle = `rgba(${r},${g},${b},0.10)`; ctx.beginPath(); this.path(band); ctx.fill();
                ctx.strokeStyle = `rgba(${r},${g},${b},0.55)`; ctx.lineWidth = 1;
                ctx.beginPath(); this.path({ type: 'LineString', coordinates: [[s.lon, -85], [s.lon, 0], [s.lon, 85]] }); ctx.stroke();
                // satellite marker riding the ground track
                const lat = 60 * Math.sin((s.lon + i * 90) * Math.PI / 90);
                const p = this.projection([s.lon, lat]);
                if (p && d3.geoDistance([s.lon, lat], [-this.rotation[0], -this.rotation[1]]) < Math.PI / 2) {
                    ctx.fillStyle = `rgb(${r},${g},${b})`; ctx.fillRect(p[0] - 3, p[1] - 3, 6, 6);
                    ctx.fillRect(p[0] - 10, p[1] - 1.2, 5, 2.4); ctx.fillRect(p[0] + 5, p[1] - 1.2, 5, 2.4);
                }
            });

            // fires
            const center = [-this.rotation[0], -this.rotation[1]];
            ctx.globalCompositeOperation = 'source-over';
            for (const f of this.points) {
                if (d3.geoDistance([f.lon, f.lat], center) > Math.PI / 2 - 0.02) continue;
                const p = this.projection([f.lon, f.lat]);
                if (!p) continue;
                let boost = 0;
                for (const s of this.sats) {
                    let d = Math.abs(((f.lon - s.lon + 540) % 360) - 180);
                    if (d < s.width) boost = Math.max(boost, 1 - d / s.width);
                }
                const [r, g, b] = c.types[f.t] || c.types[3];
                const rad = f.r * (1 + boost * 1.6);
                if (boost > 0.05) {
                    ctx.fillStyle = `rgba(255,214,120,${0.35 * boost})`;
                    ctx.beginPath(); ctx.arc(p[0], p[1], rad * 2.6, 0, Math.PI * 2); ctx.fill();
                }
                ctx.fillStyle = `rgba(${r},${g},${b},${0.55 + 0.45 * boost})`;
                ctx.beginPath(); ctx.arc(p[0], p[1], rad, 0, Math.PI * 2); ctx.fill();
            }

            // terminator-like shading for depth
            const shade = ctx.createLinearGradient(cx - R, cy - R, cx + R, cy + R);
            shade.addColorStop(0.45, 'rgba(0,0,0,0)'); shade.addColorStop(1, 'rgba(20,10,5,0.28)');
            ctx.fillStyle = shade; ctx.beginPath(); this.path({ type: 'Sphere' }); ctx.fill();
            ctx.strokeStyle = `${c.atmo}66`; ctx.lineWidth = 1.2; ctx.beginPath(); this.path({ type: 'Sphere' }); ctx.stroke();
        }
    }

    window.OverviewGlobe = OverviewGlobe;
})();
