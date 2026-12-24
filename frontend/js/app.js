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
import { setUpHotspotTooltip } from './globe/hotspotTooltip.js';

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

    setUpHotspotTooltip(viewer, uiController, cameraController);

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
