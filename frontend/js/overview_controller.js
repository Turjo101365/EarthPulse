/**
 * EarthPulse 3D - overview_controller.js
 * Landing page: live NASA FIRMS summary card, top activity zones,
 * EN / বাংলা language switch and light / dark theme toggle.
 */
(function () {
    'use strict';

    const BN = {
        'nav.overview': 'সারসংক্ষেপ',
        'strip.label': 'লাইভ',
        'strip.text': 'NASA FIRMS প্রায়-রিয়েল-টাইম ফিড · এগুলো পর্যবেক্ষণ সংকেত, জরুরি সতর্কবার্তা নয়',
        'hero.badge': 'NASA SPACE APPS 2026 · MODIS × VIIRS',
        'hero.h1a': 'প্রতিটি আগুন দুবার দেখুন।',
        'hero.h1b': 'গুনুন',
        'hero.h1c': 'একবার।',
        'hero.lead': 'EarthPulse MODIS ও VIIRS-এর আগুন শনাক্তকরণ মিলিয়ে একটি রেকর্ড বানায়, একটি সামঞ্জস্যপূর্ণ আগুন-ক্যালেন্ডার তৈরি করে, আর দেখায় কোথায় আগুন বাড়ছে এবং কীভাবে রেসপন্স টিম পাঠানো যেতে পারে।',
        'hero.cta1': '3D গ্লোব খুলুন →',
        'hero.cta2': 'কীভাবে কাজ করে',
        'live.title': 'লাইভ · NASA FIRMS NRT',
        'live.modis': 'Terra + Aqua · ১ কিমি',
        'live.viirs': 'NOAA-20/21 · ৩৭৫ মি',
        'live.events': 'আগুনের ঘটনা',
        'live.both': 'দুই সেন্সরেই দেখা',
        'live.cal': 'দিনপ্রতি সমন্বিত ঘটনা',
        'live.fine': 'প্রতি ৩ ঘণ্টায় NASA FIRMS থেকে হালনাগাদ হয়। একটি সমন্বিত ঘটনা মানে একটি MODIS পিক্সেল ও তার ভেতরের VIIRS পিক্সেলগুলো, অথবা শুধু VIIRS-এর একটি দল।',
        'marquee.label': 'ডেটা সূত্র',
        's1.h': 'দুই সেন্সর একই আগুনকে ভিন্নভাবে দেখে।',
        's1.p': 'একটি MODIS পিক্সেল প্রায় ১ কিমি চওড়া, VIIRS পিক্সেল ৩৭৫ মিটার। একটি MODIS পিক্সেলের ভেতরে সাধারণত কয়েকটি VIIRS পিক্সেল থাকে, আর স্যাটেলাইটগুলো ভিন্ন সময়ে যায়। শুধু অবস্থান দিয়ে মেলালে একই আগুন দুবার গোনা হয়।',
        's1.k1': 'MODIS পিক্সেল',
        's1.k2': 'VIIRS পিক্সেল',
        's1.k3': 'Aqua → VIIRS ব্যবধান',
        's1.src': 'সূত্র: NASA FIRMS NRT, গত ২৪ ঘণ্টার মিলানো জোড়া।',
        's1.link': 'মিলানো দেখুন →',
        's2.h': 'এখন কোথায় আগুনের তৎপরতা সবচেয়ে বেশি।',
        's2.sub': 'শনাক্তকরণ ও ফায়ার রেডিয়েটিভ পাওয়ার অনুযায়ী সাজানো।',
        's2.warn': 'এটি পর্যবেক্ষিত শনাক্তকরণ থেকে বানানো তৎপরতা সূচক। নতুন আগুন কোথায় লাগবে তার পূর্বাভাস নয়।',
        's3.h': 'পিক্সেল থেকে পরিকল্পনা, পাঁচ ধাপে।',
        's3.sub': 'প্রতিটি ধাপ পরের ধাপকে তথ্য দেয়।',
        'st1.h': 'শনাক্তকরণ সংগ্রহ', 'st1.p': 'প্রতি তিন ঘণ্টায় NASA FIRMS থেকে MODIS ও VIIRS সক্রিয় আগুনের রেকর্ড আনা হয়।', 'st1.a': 'গ্লোব খুলুন →',
        'st2.h': 'সেন্সর সমন্বয়', 'st2.p': 'ফুটপ্রিন্ট ও পাসের সময় দিয়ে পিক্সেল মেলানো হয়। প্রতিটি সোর্স আইডি রাখা হয়, তাই আবার মেলানো যায়।', 'st2.a': 'ক্যালেন্ডার দেখুন →',
        'st3.h': 'ঝুঁকি ও অস্বাভাবিকতা', 'st3.p': 'সক্রিয় এলাকা সাজানো, Isolation Forest দিয়ে অস্বাভাবিক দিন চিহ্নিত করা, আর GRU দিয়ে পরের ২৪ ঘণ্টার পূর্বাভাস।', 'st3.a': 'Fire Intel খুলুন →',
        'st4.h': 'রেসপন্স পরিকল্পনা যাচাই', 'st4.p': 'সিমুলেটেড আগুনের পরিস্থিতিতে DQN ও PPO এজেন্টকে সাধারণ নিয়মের সঙ্গে তুলনা।', 'st4.a': 'সিমুলেশন চালান →',
        'st5.h': 'নিজের ভাষায় প্রশ্ন', 'st5.p': 'ইংরেজি বা বাংলায় জিজ্ঞেস করুন। একজন সুপারভাইজার প্রশ্নটি স্যাটেলাইট, প্রেডিকশন, RL ও রিসার্চ এজেন্টে পাঠায়।', 'st5.a': 'PulseAI-কে জিজ্ঞেস করুন →',
        's4.h': 'এটি যা পারে না।',
        's4.lead': 'এখানকার ফলাফল পর্যবেক্ষণ সংকেত ও "যদি-হয়" বিশ্লেষণ, কখনো সরকারি সতর্কবার্তা বা নির্দেশ নয়।',
        'l1.h': 'শনাক্তকরণ মানেই নিশ্চিত আগুন নয়', 'l1.p': 'হটস্পট একটি তাপীয় অস্বাভাবিকতা। গ্যাস ফ্লেয়ার, কারখানা ও আগ্নেয়গিরিও দেখা যায়।',
        'l2.h': 'NRT ডেটা বদলে যায়', 'l2.p': 'প্রায়-রিয়েল-টাইম রেকর্ড ২ থেকে ৫ মাস পরে বিজ্ঞান-মানের ডেটা দিয়ে বদলানো হয়।',
        'l3.h': 'সিমুলেটেড রেসপন্স', 'l3.p': 'RL-এর আগুনের মডেল সরলীকৃত, আর জনসংখ্যার ঝুঁকি সিমুলেটেড।',
        'l4.h': 'দুর্বল লেবেল', 'l4.p': 'হটস্পট ক্লাসিফায়ার FIRMS confidence ও স্থায়িত্ব থেকে শেখে, মাঠ পর্যায়ের যাচাই থেকে নয়।',
        's5.h': 'যে লক্ষ্যগুলোতে সহায়তা করতে চায়।', 's5.sub': 'জাতিসংঘের টেকসই উন্নয়ন লক্ষ্য',
        'g3': 'সুস্বাস্থ্য', 'g11': 'টেকসই নগর', 'g13': 'জলবায়ু পদক্ষেপ', 'g15': 'স্থলজ জীবন',
        's6.h': 'সূত্রসমূহ।',
        'src1': 'MODIS ও VIIRS সক্রিয় আগুন, ২৪ ঘণ্টা ও ৭ দিনের NRT ফিড। সবখানে ব্যবহৃত।',
        'src2': 'Terra ও Aqua, ১ কিমি। দীর্ঘ রেকর্ড, তাই FRP-এর রেফারেন্স।',
        'src3': 'NOAA-20, NOAA-21 ও Suomi-NPP। সূক্ষ্ম পিক্সেল, ছোট আগুন বেশি ধরা পড়ে।',
        'src4': 'রেসপন্স সিমুলেশনের জন্য তাপমাত্রা, আর্দ্রতা ও বাতাস।',
        'src5': 'ঝুঁকি এলাকা, অস্বাভাবিকতা ও অঞ্চলের জন্য ষড়ভুজ গ্রিড।',
        'src6': '"fly to" ও চ্যাট প্রশ্নের জন্য স্থান অনুসন্ধান।',
        'f.h': 'কক্ষপথ থেকে পৃথিবীর আগুন দেখুন।', 'f.cta1': '3D গ্লোব খুলুন →', 'f.cta2': 'Fire Intel',
        'f.tag': 'দাবানল সমন্বয় ও সিদ্ধান্ত সহায়তা',
        'f.about': 'NASA MODIS ও VIIRS আগুন শনাক্তকরণ সমন্বয়ের একটি উন্মুক্ত প্রোটোটাইপ। সিমুলেশন ও পূর্বাভাস সিদ্ধান্তে সহায়তা করে; সিদ্ধান্ত নেয় মানুষ।',
        'js.strongest': 'সবচেয়ে শক্তিশালী ঘটনা', 'js.flyto': 'সেখানে যান ↗', 'js.events': 'ঘটনা', 'js.region': 'অঞ্চল',
        'eb1': 'সমন্বয়', 'eb2': 'লাইভ তৎপরতা', 'eb3': 'কীভাবে কাজ করে', 'eb4': 'সৎ সীমাবদ্ধতা', 'eb5': 'প্রভাব', 'eb6': 'ডেটা',
        'f.motion': 'অ্যানিমেশন বন্ধ করুন', 'js.motionOn': 'অ্যানিমেশন চালু করুন',
        'js.globe': '২৪ ঘণ্টায় {n}টি সমন্বিত আগুন · {s}টি দেখানো হচ্ছে · স্যাটেলাইট স্ক্যান চলছে',
        'f.explore': 'ঘুরে দেখুন', 'f.data': 'ডেটা সূত্র', 'f.built': 'নির্মাতা', 'f.top': 'উপরে ফিরুন ↑',
    };

    const EN = { 'js.motionOn': 'Resume animations', 'js.globe': '{n} harmonized fires in 24 h · {s} shown · satellites scanning', 'js.strongest': 'Strongest event', 'js.flyto': 'Fly to ↗', 'js.events': 'events', 'js.region': 'region' };

    const store = {
        get(k) { try { return localStorage.getItem(k); } catch (_) { return null; } },
        set(k, v) { try { localStorage.setItem(k, v); } catch (_) { /* private mode */ } },
    };
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

    class OverviewController {
        constructor() {
            this.page = document.getElementById('fullscreen-page-overview');
            this.lang = store.get('ep-lang') || 'en';
            this.loaded = false;
            this.regions = null;
            this.captureEnglish();
            this.bindPrefs();
            this.applyLang(this.lang);
            this.bindPage();
            this.buildDecor();
            this.bindMotion();
            this.bindReveal();
        }

        // ---------------- Decorative motion ----------------
        buildDecor() {
            const rays = document.getElementById('ov-rays');
            if (rays && !rays.children.length) {
                const n = 23;
                rays.innerHTML = Array.from({ length: n }, (_, i) => {
                    const a = -54 + (108 / (n - 1)) * i;
                    const h = 70 + ((i * 37) % 30);
                    const w = 22 + ((i * 29) % 52);
                    return `<i style="--a:${a.toFixed(1)}deg;--h:${h}%;--w:${w}px;--d:${(-(i * 1.37) % 9).toFixed(2)}s;--c:var(${i % 3 === 1 ? '--o-ray-2' : '--o-ray-1'})"></i>`;
                }).join('');
            }
            const sparks = document.getElementById('ov-sparks');
            if (sparks && !sparks.children.length) {
                // golden-ratio spacing keeps sparks evenly spread without randomness
                sparks.innerHTML = Array.from({ length: 28 }, (_, i) => {
                    const x = ((i * 61.8) % 100).toFixed(1), y = (55 + ((i * 23.6) % 45)).toFixed(1);
                    const sz = 2 + (i * 7) % 6, t = 9 + (i * 3) % 9;
                    return `<i style="left:${x}%;top:${y}%;--s:${sz}px;--t:${t}s;--d:${(-i * 0.83).toFixed(2)}s;--c:var(${i % 2 ? '--o-ray-1' : '--o-ray-2'})"></i>`;
                }).join('');
            }
            const pings = document.getElementById('ov-pings');
            if (pings && !pings.children.length) {
                pings.innerHTML = [12, 23, 31, 44, 57, 66, 78, 87].map((x, i) =>
                    `<i style="left:${x}%;top:${(6 + Math.abs(50 - x) * 0.12).toFixed(1)}%;--d:${(-i * 0.7).toFixed(1)}s;--c:var(${i % 3 === 0 ? '--o-viirs' : '--o-modis'})"></i>`).join('');
            }
            const flames = document.getElementById('ov-flames');
            if (flames && !flames.children.length) {
                const n = 96, W = 1440, step = W / n;
                let paths = '';
                for (let i = 0; i < n; i++) {
                    const x = i * step + (i % 3) * 4, h = 16 + ((i * 17) % 26), wd = 9 + (i % 5) * 3;
                    const col = i % 6 === 0 ? 'var(--o-gold)' : (i % 2 ? '#ea580c' : '#f97316');
                    paths += `<path class="ov-flame" style="--d:${(-(i * 0.37) % 2.4).toFixed(2)}s;--o:${(0.7 + (i % 3) * 0.1).toFixed(2)}" fill="${col}"
                        d="M${x - wd} 48 C ${x - wd} ${48 - h * 0.45}, ${x - wd * 0.2} ${48 - h * 0.62}, ${x} ${48 - h} C ${x + wd * 0.25} ${48 - h * 0.55}, ${x + wd} ${48 - h * 0.42}, ${x + wd} 48 Z"/>`;
                }
                paths += '<rect x="0" y="44" width="1440" height="4" fill="#2a1a12"/>';
                flames.innerHTML = `<svg viewBox="0 0 1440 48" preserveAspectRatio="none">${paths}</svg>`;
            }
        }

        bindMotion() {
            const btn = document.getElementById('ov-motion-toggle');
            const apply = (off) => {
                document.documentElement.classList.toggle('no-motion', off);
                if (btn) {
                    btn.setAttribute('aria-pressed', String(off));
                    btn.textContent = off ? this.t('js.motionOn') : (this.lang === 'bn' ? BN['f.motion'] : btn.dataset.i18nEn);
                }
                document.querySelectorAll('svg').forEach(svg => { try { off ? svg.pauseAnimations?.() : svg.unpauseAnimations?.(); } catch (_) {} });
            };
            this.motionOff = store.get('ep-motion') === 'off';
            apply(this.motionOff);
            btn?.addEventListener('click', () => {
                this.motionOff = !this.motionOff;
                store.set('ep-motion', this.motionOff ? 'off' : 'on');
                apply(this.motionOff);
            });
        }

        bindReveal() {
            const els = document.querySelectorAll('.ov-reveal');
            if (!('IntersectionObserver' in window)) { els.forEach(e => e.classList.add('in')); return; }
            const io = new IntersectionObserver((entries) => entries.forEach(e => {
                if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
            }), { root: this.page, threshold: 0.12 });
            els.forEach(e => io.observe(e));
        }

        countUp(id, value) {
            const el = document.getElementById(id);
            if (!el) return;
            const target = Number(value || 0);
            if (document.documentElement.classList.contains('no-motion') || matchMedia('(prefers-reduced-motion: reduce)').matches) {
                el.textContent = target.toLocaleString(); return;
            }
            const t0 = performance.now(), dur = 1400;
            const tick = (t) => {
                const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3);
                el.textContent = Math.round(target * e).toLocaleString();
                if (k < 1) requestAnimationFrame(tick);
            };
            requestAnimationFrame(tick);
        }

        // ---------------- Language ----------------
        captureEnglish() {
            document.querySelectorAll('[data-i18n]').forEach(el => { el.dataset.i18nEn = el.textContent; });
        }

        applyLang(lang) {
            this.lang = lang === 'bn' ? 'bn' : 'en';
            document.documentElement.lang = this.lang;
            document.querySelectorAll('[data-i18n]').forEach(el => {
                const key = el.dataset.i18n;
                el.textContent = this.lang === 'bn' && BN[key] ? BN[key] : el.dataset.i18nEn;
            });
            document.querySelectorAll('.lang-switch [data-lang]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.lang === this.lang)));
            store.set('ep-lang', this.lang);
            if (this.loaded) { this.renderGap(); this.renderGlobeNote(); if (this.lastSum) this.renderLive(this.lastSum); if (this.lastZones) this.renderZones(this.lastZones); }
        }

        t(key) { return (this.lang === 'bn' && BN[key]) || EN[key] || key; }

        bindPrefs() {
            document.querySelectorAll('.lang-switch [data-lang]').forEach(b => b.addEventListener('click', () => this.applyLang(b.dataset.lang)));
            document.getElementById('btn-theme-toggle')?.addEventListener('click', () => {
                const root = document.documentElement;
                const current = root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
                const next = current === 'dark' ? 'light' : 'dark';
                root.dataset.theme = next;
                store.set('ep-theme', next);
                window.intelligenceController?.restyleCharts?.();
                if (this.globe) { this.globe.readTheme(); this.globe.draw(); }
            });
        }

        bindPage() {
            if (!this.page) return;
            this.page.addEventListener('click', (e) => {
                const scroll = e.target.closest('[data-scroll]');
                if (scroll) {
                    e.preventDefault();
                    this.page.querySelector(scroll.getAttribute('href'))?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                }
                if (e.target.closest('[data-scroll-top]')) { e.preventDefault(); this.page.scrollTo({ top: 0, behavior: 'smooth' }); }
                if (e.target.closest('[data-open-chat]')) {
                    e.preventDefault();
                    document.getElementById('btn-open-chatbot')?.click();
                }
                const fly = e.target.closest('[data-fly]');
                if (fly) {
                    e.preventDefault();
                    const [lat, lon, alt] = fly.dataset.fly.split(',').map(Number);
                    window.pageController?.showPage('globe');
                    setTimeout(() => window.cameraController?.flyToCoordinates(lon, lat, alt || 400000), 300);
                }
            });
        }

        // ---------------- Live data ----------------
        async load() {
            if (this.loaded || this.loading) return;
            this.loading = true;
            try {
                const [sum, sensors, zones, regions] = await Promise.all([
                    fetch('/api/intel/summary?window=24h').then(r => r.json()),
                    fetch('/api/intel/sensors?window=24h').then(r => r.json()),
                    fetch('/api/intel/risk-zones?window=24h&top_k=5').then(r => r.json()),
                    fetch('/api/intel/regions').then(r => r.json()).catch(() => ({ regions: {} })),
                ]);
                this.regions = regions.regions || {};
                this.renderLive(sum);
                this.gap = sensors.matching?.mean_time_gap_min;
                this.renderGap();
                this.renderZones(zones);
                this.loaded = true;
                this.initGlobe();
                // 7-day calendar for the mini chart (cached by the background worker)
                fetch('/api/intel/calendar?window=7d').then(r => r.json()).then(c => this.renderCal(c)).catch(() => {});
            } catch (err) {
                document.getElementById('ov-top-event').textContent = 'Live data unavailable right now.';
            } finally {
                this.loading = false;
            }
        }

        renderLive(s) {
            this.lastSum = s;
            const fam = s.by_sensor_family || {};
            const mt = s.by_match_type || {};
            const total = (fam.MODIS || 0) + (fam.VIIRS || 0);
            const set = (id, v) => this.countUp(id, v);
            // Low-memory hosts analyse a sample: show the real feed totals on the sensor tiles
            const feed = s.sampled && s.feed_totals ? s.feed_totals : null;
            set('ov-modis', feed ? feed.MODIS : fam.MODIS); set('ov-viirs', feed ? feed.VIIRS : fam.VIIRS);
            set('ov-events', s.harmonized_events); set('ov-both', mt['MODIS+VIIRS']);
            const fine = document.querySelector('[data-i18n="live.fine"]');
            if (fine && feed) {
                const note = this.lang === 'bn'
                    ? ` এই সার্ভারে মেমরি সীমিত, তাই ${Number(feed.total).toLocaleString()}টি শনাক্তকরণের মধ্যে ${Number(feed.sampled_to).toLocaleString()}টির নমুনা বিশ্লেষণ করা হয় (সব MODIS, VIIRS-এর সমান-দূরত্বের নমুনা)। MODIS ও VIIRS সংখ্যা পুরো ফিডের।`
                    : ` This server has limited memory, so ${Number(feed.sampled_to).toLocaleString()} of ${Number(feed.total).toLocaleString()} detections are analysed (all MODIS, an even VIIRS sample). MODIS and VIIRS counts are full-feed totals.`;
                fine.textContent = (this.lang === 'bn' && BN['live.fine'] ? BN['live.fine'] : fine.dataset.i18nEn) + note;
            }
            const bar = (id, frac) => document.getElementById(id)?.style.setProperty('--w', `${Math.max(2, Math.min(100, frac * 100)).toFixed(1)}%`);
            const mCount = feed ? feed.MODIS : fam.MODIS, vCount = feed ? feed.VIIRS : fam.VIIRS;
            const allCount = (mCount || 0) + (vCount || 0);
            bar('ov-modis-bar', allCount ? (mCount || 0) / allCount : 0);
            bar('ov-viirs-bar', allCount ? (vCount || 0) / allCount : 0);
            bar('ov-both-bar', s.harmonized_events ? (mt['MODIS+VIIRS'] || 0) / ((mt['MODIS+VIIRS'] || 0) + (mt.MODIS_ONLY || 0)) : 0);
            const t = (s.top_events || [])[0];
            document.getElementById('ov-top-event').innerHTML = t
                ? `<span>${this.t('js.strongest')} · ${Number(t.harmonized_frp).toLocaleString()} MW · ${esc(this.placeName(t.latitude, t.longitude))}</span>
                   <a href="#" data-fly="${t.latitude},${t.longitude},120000">${this.t('js.flyto')}</a>`
                : 'No detections loaded yet.';
        }

        async initGlobe() {
            const canvas = document.getElementById('ov-globe');
            if (!canvas || !window.OverviewGlobe || this.globe) return;
            this.globe = new window.OverviewGlobe(canvas);
            try {
                const d = await fetch('/api/intel/points?window=24h&limit=3500').then(r => r.json());
                this.globe.setPoints(d.points || []);
                this.globeCount = this.lastSum?.harmonized_events || d.count;
                this.globeSample = d.count;
                this.renderGlobeNote();
            } catch (_) {
                const n = document.getElementById('ov-globe-note'); if (n) n.textContent = 'Fire layer unavailable';
            }
        }

        renderGlobeNote() {
            const n = document.getElementById('ov-globe-note');
            if (n && this.globeCount) n.textContent = this.t('js.globe').replace('{n}', Number(this.globeCount).toLocaleString()).replace('{s}', Number(this.globeSample || 0).toLocaleString());
        }

        renderGap() {
            const el = document.getElementById('ov-gap');
            if (el) el.textContent = this.gap != null ? Math.round(this.gap) : '—';
        }

        renderCal(cal) {
            const days = (cal.daily || []).slice(-8);
            const max = Math.max(1, ...days.map(d => d.events));
            const host = document.getElementById('ov-cal-bars');
            if (!host) return;
            host.innerHTML = days.map(d => {
                const h = (v) => `${(v / max * 100).toFixed(2)}%`;
                return `<div class="ov-cal-col" title="${d.period}: ${d.events.toLocaleString()} events">
                    <div class="ov-cal-stack">
                        <span style="height:${h(d.viirs_only)}; --c:var(--o-viirs)"></span>
                        <span style="height:${h(d.modis_only)}; --c:var(--o-modis)"></span>
                        <span style="height:${h(d.modis_viirs)}; --c:var(--o-both)"></span>
                    </div>
                    <small>${d.period.slice(5)}</small></div>`;
            }).join('');
            const w = document.getElementById('ov-live-window');
            if (w && days.length) w.textContent = `${days.length} DAYS`;
        }

        placeName(lat, lon) {
            let best = null, bestArea = Infinity;
            Object.entries(this.regions || {}).forEach(([name, b]) => {
                const inLon = b.west <= b.east ? (lon >= b.west && lon <= b.east) : (lon >= b.west || lon <= b.east);
                if (lat >= b.south && lat <= b.north && inLon) {
                    const area = (b.north - b.south) * Math.abs(b.east - b.west);
                    if (area < bestArea) { bestArea = area; best = name; }
                }
            });
            const coords = `${Math.abs(lat).toFixed(2)}°${lat >= 0 ? 'N' : 'S'}, ${Math.abs(lon).toFixed(2)}°${lon >= 0 ? 'E' : 'W'}`;
            return best ? `${best.replace(/\b\w/g, c => c.toUpperCase())} ${this.t('js.region')} · ${coords}` : coords;
        }

        renderZones(d) {
            this.lastZones = d;
            const host = document.getElementById('ov-zones');
            const zones = d.zones || [];
            if (!zones.length) { host.innerHTML = '<li class="ov-empty">No active zones in the loaded data.</li>'; return; }
            host.innerHTML = zones.map((z, i) => `
                <li>
                    <div class="ov-zone-head">
                        <div><span class="ov-zone-rank">${i + 1}</span><strong>${esc(this.placeName(z.latitude, z.longitude))}</strong></div>
                        <span class="ov-zone-score">${z.risk_index.toFixed(1)}</span>
                    </div>
                    <div class="ov-zone-tags">
                        <span class="ov-tag" data-level="${esc(z.risk_level)}">${esc(z.risk_level)}</span>
                        <span class="ov-tag">${z.events.toLocaleString()} ${this.t('js.events')}</span>
                        <span class="ov-tag">${Math.round(z.frp_total_mw).toLocaleString()} MW</span>
                        <a href="#" class="ov-tag ov-tag-link" data-fly="${z.latitude},${z.longitude},300000">${this.t('js.flyto')}</a>
                    </div>
                    <div class="ov-zone-bar"><span style="--w:${z.risk_index}%"></span></div>
                </li>`).join('');
        }
    }

    const boot = () => { window.overviewController = new OverviewController(); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
    else boot();
})();
