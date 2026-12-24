import { FIRMSController } from './firms_controller.js';
import { FireGuardController } from './fireguard_controller.js';
import { ChatController } from './chat_controller.js';
import { MediaPipeHandController } from './hand_tracking.js';
import { createBasemaps } from './globe/basemaps.js';
import { enableSpaceDrag } from './globe/spaceDrag.js';
import { enableTrackpadZoom } from './globe/trackpadZoom.js';
import { setUpAtmosphere } from './globe/atmosphere.js';
import { setUpBasemapSwitcher } from './globe/basemapSwitcher.js';
import { createMarkerIcons } from './globe/markerIcon.js';
import { createHotspotRenderer } from './globe/hotspots.js';

/**
 * Main Application Orchestrator for Photorealistic 3D Earth
 */

async function initEarthPulseApp() {
    // =========================================================================
    // 1. Fetch Environment Configuration Securely from Backend (.env)
    // =========================================================================
    const config = await window.dataService.fetchConfig();
    const GOOGLE_MAPS_API_KEY = config?.google_earth_api_key || '';
    if (Cesium.GoogleMaps && GOOGLE_MAPS_API_KEY) {
        Cesium.GoogleMaps.defaultApiKey = GOOGLE_MAPS_API_KEY;
    }

    const { webMercator, basemapProviders } = createBasemaps();

    // Dedicated Night City Lights provider for the unlit hemisphere
    const nightLightsProvider = new Cesium.UrlTemplateImageryProvider({
        url: 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/VIIRS_CityLights_2012/default/2012-04-18/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpg',
        tilingScheme: webMercator,
        maximumLevel: 8,
        credit: 'NASA GIBS VIIRS Night Lights'
    });

    // 2. Initialize Cesium Viewer with Google Earth Hybrid Base Layer
    const activeBaseLayer = new Cesium.ImageryLayer(basemapProviders.google_hybrid);

    const viewer = new Cesium.Viewer('cesiumContainer', {
        baseLayer: activeBaseLayer,
        baseLayerPicker: false,
        geocoder: false,
        homeButton: false,
        infoBox: false,
        sceneModePicker: false,
        selectionIndicator: false,
        timeline: false,
        animation: false,
        navigationHelpButton: false,
        fullscreenButton: false,
        requestRenderMode: false,
        maximumScreenSpaceError: 2
    });

    // Keep the page pinned to the viewport: reset any stray scroll offset
    // (e.g. caused by focusing off-screen elements) and keep canvas size in sync.
    const resetPageScroll = () => {
        if (window.scrollX || window.scrollY) window.scrollTo(0, 0);
        [document.documentElement, document.body].forEach(el => {
            if (el.scrollLeft || el.scrollTop) { el.scrollLeft = 0; el.scrollTop = 0; }
        });
    };
    window.addEventListener('scroll', resetPageScroll, { passive: true });
    window.addEventListener('resize', () => {
        resetPageScroll();
        viewer.resize();
    });
    window.addEventListener('load', () => { resetPageScroll(); viewer.resize(); });

    // =========================================================================
    // 3. Photorealistic Atmosphere & NASA Optics Setup
    // =========================================================================
    const globe = viewer.scene.globe;
    const skyAtmosphere = viewer.scene.skyAtmosphere;

    // Full uniform illumination like NASA Eyes on the Earth
    globe.enableLighting = false;
    globe.showGroundAtmosphere = true;
    globe.baseColor = Cesium.Color.fromCssColorString('#0b1a30');
    globe.atmosphereLightIntensity = 10.0;

    // Glowing NASA Black Marble city lights layer (only shown if Day/Night Shadow is explicitly enabled)
    const nightLightsLayer = viewer.imageryLayers.addImageryProvider(nightLightsProvider);
    nightLightsLayer.dayAlpha = 0.0;
    nightLightsLayer.nightAlpha = 1.0;
    nightLightsLayer.show = false;

    // Ensure camera mouse, trackpad, and touch controllers are explicitly active
    const sscController = viewer.scene.screenSpaceCameraController;
    sscController.enableRotate = true;
    sscController.enableTranslate = true;
    sscController.enableZoom = true;
    sscController.enableTilt = true;
    sscController.enableLook = true;
    sscController.inertiaSpin = 0.85;
    sscController.inertiaTranslate = 0.85;
    sscController.inertiaZoom = 0.85;
    sscController.maximumZoomDistance = 80000000.0; // 80,000 km Whole Earth space view
    sscController.minimumZoomDistance = 100.0;      // 100 meters ground detail

    enableSpaceDrag(viewer);

    enableTrackpadZoom(viewer, sscController);

    setUpAtmosphere(viewer, globe, skyAtmosphere);

    // Hotspots Entity Collection
    const hotspotDataSource = new Cesium.CustomDataSource('satellite_hotspots');
    viewer.dataSources.add(hotspotDataSource);

    setUpBasemapSwitcher(GOOGLE_MAPS_API_KEY, basemapProviders, viewer, globe, skyAtmosphere, nightLightsLayer);

    const createMarkerIcon = createMarkerIcons();

    const renderHotspotsOnGlobe = createHotspotRenderer(viewer, hotspotDataSource, createMarkerIcon);

    // =========================================================================
    // 6. Camera Controller & Telemetry Synchronization
    // =========================================================================
    const uiController = new UIController();
    let currentFilter = {
        sensor: 'ALL',
        minFrp: 0
    };

    async function handleCameraUpdate(viewData) {
        if (!viewData) return;

        uiController.updateTelemetry(viewData.telemetry);
        uiController.setLoading(true);

        const { north, south, east, west } = viewData.bounds;
        const altitude = viewData.telemetry.altitudeMeters;

        try {
            const timeRange = window.firmsController ? window.firmsController.timeRange : '24h';
            const daynight = window.firmsController ? window.firmsController.daynightFilter : 'ALL';

            const data = await window.dataService.fetchHotspots({
                north,
                south,
                east,
                west,
                altitude,
                sensor: currentFilter.sensor,
                minFrp: currentFilter.minFrp,
                timeRange: timeRange,
                daynight: daynight
            });

            if (data) {
                uiController.updateViewportStats(data);
                renderHotspotsOnGlobe(data.items, altitude);
            }
        } catch (err) {
            console.error('Camera update query failed:', err);
        } finally {
            uiController.setLoading(false);
        }
    }

    const cameraController = new CameraController(viewer, handleCameraUpdate);
    window.cameraController = cameraController;

    // Connect UI callbacks
    uiController.onFilterChanged = (filterUpdate) => {
        currentFilter = { ...currentFilter, ...filterUpdate };
        const viewData = cameraController.getViewBoundsAndTelemetry();
        if (viewData) {
            handleCameraUpdate(viewData);
        }
    };

    uiController.onFlyToRequested = (targetKey) => {
        uiController.hideDetailModal();
        cameraController.flyTo(targetKey);
    };

    uiController.onFocusCameraRequested = (lat, lon) => {
        cameraController.flyToHotspot(lat, lon, 25000);
    };

    // =========================================================================
    // NASA FIRMS (Fire Information for Resource Management System) Controller
    // =========================================================================
    const firmsController = new FIRMSController(viewer);
    window.firmsController = firmsController;

    firmsController.onFilterChanged = (filterUpdate) => {
        const viewData = cameraController.getViewBoundsAndTelemetry();
        if (viewData) {
            handleCameraUpdate(viewData);
        }
    };

    firmsController.onFlyToCountry = (lat, lon, countryName) => {
        cameraController.flyToHotspot(lat, lon, 2200000);
    };

    // =========================================================================
    // 7. Interactive NASA FIRMS & NASA Eyes Hover Tooltip & Click Handlers
    // =========================================================================
    const hoverTooltip = document.getElementById('hover-tooltip');
    const ttBadge = document.getElementById('tt-badge');
    const ttId = document.getElementById('tt-id');
    const ttTitle = document.getElementById('tt-title');
    const ttFrp = document.getElementById('tt-frp');
    const ttConf = document.getElementById('tt-conf');
    const ttTemp = document.getElementById('tt-temp');
    const ttSub = document.getElementById('tt-sub');
    const ttCoords = document.getElementById('tt-coords');
    const ttTime = document.getElementById('tt-time');

    let currentHoveredEntity = null;

    function showHoverTooltip(item, mousePosition) {
        if (!hoverTooltip || !item) return;

        if (item.is_cluster) {
            ttBadge.textContent = 'MACRO CLUSTER';
            ttBadge.style.color = '#00e5ff';
            ttBadge.style.borderColor = '#00e5ff';
            ttId.textContent = item.id;
            ttTitle.textContent = `${item.count} Active Hotspots`;
            ttFrp.textContent = `${item.avg_frp} MW`;
            ttConf.textContent = 'High Density';
            ttTemp.textContent = 'Aggregated';
            ttSub.textContent = `Divisional Fire Density Node`;
            ttCoords.textContent = `${item.latitude.toFixed(2)}° N, ${item.longitude.toFixed(2)}° E`;
            ttTime.textContent = 'Live Aggregation';
        } else {
            const isViirs = item.sensor_family === 'VIIRS';
            ttBadge.textContent = `${item.sensor || item.sensor_family} (${item.resolution_m || 375}m)`;
            ttBadge.style.color = item.risk_level === 'CRITICAL' ? '#ff1744' : (isViirs ? '#ff6d00' : '#ffb300');
            ttBadge.style.borderColor = ttBadge.style.color;
            ttId.textContent = item.id;
            ttTitle.textContent = item.region || 'Active Satellite Fire';
            ttFrp.textContent = `${item.harmonized_frp ?? item.raw_frp ?? '—'} MW`;
            ttConf.textContent = item.confidence ? `${Math.round(item.confidence)}%` : '—';
            ttTemp.textContent = item.brightness_k ? `${Math.round(item.brightness_k)} K` : '—';
            ttSub.textContent = item.land_cover || '';
            ttCoords.textContent = `${item.latitude.toFixed(4)}° N, ${item.longitude.toFixed(4)}° E`;
            ttTime.textContent = item.timestamp ? item.timestamp.slice(11, 19) + ' UTC' : 'Recent Pass';
        }

        // Position tooltip smoothly near cursor with screen boundary clamping
        let posX = mousePosition.x + 16;
        let posY = mousePosition.y + 16;
        const ttWidth = 260;
        const ttHeight = 180;

        if (posX + ttWidth > window.innerWidth) {
            posX = mousePosition.x - ttWidth - 10;
        }
        if (posY + ttHeight > window.innerHeight) {
            posY = mousePosition.y - ttHeight - 10;
        }

        hoverTooltip.style.transform = `translate(${posX}px, ${posY}px)`;
        hoverTooltip.classList.remove('hidden');
    }

    function hideHoverTooltip() {
        if (hoverTooltip) {
            hoverTooltip.classList.add('hidden');
        }
    }

    const handler = new Cesium.ScreenSpaceEventHandler(viewer.scene.canvas);

    // MOUSE_MOVE: Real-time NASA FIRMS & NASA Eyes Hover Telemetry
    handler.setInputAction((movement) => {
        // If inspection modal is already open, don't show duplicate hover tooltip
        if (uiController.elModal && !uiController.elModal.classList.contains('hidden')) {
            if (currentHoveredEntity && currentHoveredEntity.billboard) {
                currentHoveredEntity.billboard.scale = 1.0;
                currentHoveredEntity = null;
            }
            hideHoverTooltip();
            return;
        }

        const pickedObject = viewer.scene.pick(movement.endPosition);

        if (Cesium.defined(pickedObject) && pickedObject.id && pickedObject.id.properties) {
            viewer.canvas.style.cursor = 'pointer';
            const entity = pickedObject.id;
            const itemData = entity.properties.data.getValue();

            // Highlight hovered entity
            if (currentHoveredEntity && currentHoveredEntity !== entity && currentHoveredEntity.billboard) {
                currentHoveredEntity.billboard.scale = 1.0;
            }
            currentHoveredEntity = entity;
            if (entity.billboard) {
                entity.billboard.scale = 1.35;
            }

            showHoverTooltip(itemData, movement.endPosition);
        } else {
            viewer.canvas.style.cursor = 'default';
            if (currentHoveredEntity && currentHoveredEntity.billboard) {
                currentHoveredEntity.billboard.scale = 1.0;
                currentHoveredEntity = null;
            }
            hideHoverTooltip();
        }
    }, Cesium.ScreenSpaceEventType.MOUSE_MOVE);

    // LEFT_CLICK: Full Inspection Modal & Cluster Zoom
    handler.setInputAction((movement) => {
        const pickedObject = viewer.scene.pick(movement.position);

        if (Cesium.defined(pickedObject) && pickedObject.id && pickedObject.id.properties) {
            const itemData = pickedObject.id.properties.data.getValue();

            // Always hide hover tooltip on click so it doesn't duplicate
            hideHoverTooltip();

            if (itemData.is_cluster) {
                // Clicked a cluster: Zoom smoothly into its center!
                cameraController.flyToHotspot(itemData.latitude, itemData.longitude, 280000);
            } else {
                // Clicked an individual hotspot: open detailed HUD inspection modal
                uiController.showDetailModal(itemData);
            }
        } else {
            // Clicked empty globe surface
            uiController.hideDetailModal();
        }
    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);

    // =========================================================================
    // 8. Initialize MediaPipe Hand Tracking Controller (DNA Project Engine)
    // =========================================================================
    try {
        const HandClass = (typeof MediaPipeHandController === 'function') ? MediaPipeHandController : window.MediaPipeHandController;
        if (typeof HandClass === 'function') {
            const handController = new HandClass(viewer, cameraController);
            window.handController = handController;
        } else {
            console.warn('MediaPipeHandController is not available yet');
        }
    } catch (err) {
        console.warn('Failed to initialize MediaPipeHandController:', err);
    }

    // =========================================================================
    // 8b. Initialize FireGuard AI Mission Control & RL Dispatch Controller
    // =========================================================================
    const fireGuardController = new FireGuardController(viewer);
    window.fireGuardController = fireGuardController;

    // =========================================================================
    // 8c. Initialize PulseAI Tactical Wildfire Copilot & RAG Assistant
    // =========================================================================
    const chatController = new ChatController({
        viewer,
        cameraController,
        fireGuardController,
        firmsController
    });
    window.chatController = chatController;

    // =========================================================================
    // 9. Wire Up On-Screen Camera D-Pad & Flight Tour
    // =========================================================================
    document.getElementById('dpad-up')?.addEventListener('click', () => cameraController.panUp());
    document.getElementById('dpad-down')?.addEventListener('click', () => cameraController.panDown());
    document.getElementById('dpad-left')?.addEventListener('click', () => cameraController.panLeft());
    document.getElementById('dpad-right')?.addEventListener('click', () => cameraController.panRight());
    document.getElementById('dpad-center')?.addEventListener('click', () => cameraController.flyTo('global'));
    document.getElementById('dpad-zoom-in')?.addEventListener('click', () => cameraController.zoomIn());
    document.getElementById('dpad-zoom-out')?.addEventListener('click', () => cameraController.zoomOut());
    document.getElementById('btn-start-tour')?.addEventListener('click', () => cameraController.startCinematicTour());

    // Initial startup: Fly to whole Earth
    cameraController.flyTo('global');
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initEarthPulseApp);
} else {
    initEarthPulseApp();
}
