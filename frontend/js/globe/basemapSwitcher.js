/** The buttons for the background, the 3D buildings, the sunlight and the haze. */
export function setUpBasemapSwitcher(GOOGLE_MAPS_API_KEY, basemapProviders, viewer, globe, skyAtmosphere, nightLightsLayer) {
    let currentBasemapKey = 'google_hybrid';
    const basemapButtons = document.querySelectorAll('.basemap-btn');

    function switchBasemap(key) {
        if (!basemapProviders[key]) return;
        currentBasemapKey = key;

        // Remove previous base imagery layer
        const layers = viewer.imageryLayers;
        if (layers.length > 0) {
            layers.remove(layers.get(0));
        }

        // Insert new base layer at bottom index 0
        const newLayer = new Cesium.ImageryLayer(basemapProviders[key]);
        layers.add(newLayer, 0);

        basemapButtons.forEach(btn => {
            if (btn.getAttribute('data-map') === key) {
                btn.classList.add('active');
            } else {
                btn.classList.remove('active');
            }
        });
    }

    basemapButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const key = btn.getAttribute('data-map');
            switchBasemap(key);
        });
    });

    // Google Photorealistic 3D Tiles (3D Buildings & Mesh)
    let google3DTileset = null;
    const google3DToggle = document.getElementById('google-3d-tiles-toggle');
    if (google3DToggle) {
        google3DToggle.addEventListener('change', async (e) => {
            if (e.target.checked) {
                try {
                    Cesium.GoogleMaps.defaultApiKey = GOOGLE_MAPS_API_KEY;
                    if (!google3DTileset) {
                        google3DTileset = await Cesium.createGooglePhotorealistic3DTileset();
                    }
                    viewer.scene.primitives.add(google3DTileset);
                } catch (err) {
                    console.warn('Google 3D Tiles error:', err);
                    google3DToggle.checked = false;
                    alert('Google Earth 4K Ultra-HD Satellite imagery is active and streaming! Note: To also enable 3D Photorealistic mesh buildings, please enable "Map Tiles API" and billing in Google Cloud Console for project 902229379327.');
                }
            } else {
                if (google3DTileset) {
                    viewer.scene.primitives.remove(google3DTileset);
                }
            }
        });
    }

    // Sun Lighting (Day/Night Shadow) Toggle
    const sunLightingCheckbox = document.getElementById('sun-lighting-toggle');
    if (sunLightingCheckbox) {
        sunLightingCheckbox.addEventListener('change', (e) => {
            globe.enableLighting = e.target.checked;
            nightLightsLayer.show = e.target.checked;
        });
    }

    // Atmospheric Glow Toggle
    const atmosphereHaloCheckbox = document.getElementById('atmosphere-halo-toggle');
    if (atmosphereHaloCheckbox) {
        atmosphereHaloCheckbox.addEventListener('change', (e) => {
            skyAtmosphere.show = e.target.checked;
            globe.showGroundAtmosphere = e.target.checked;
        });
    }
}
