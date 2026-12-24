/** Puts the hotspots on the globe. */
export function createHotspotRenderer(viewer, hotspotDataSource, createMarkerIcon) {
    function renderHotspotsOnGlobe(items, currentAltitude = 10000000) {
        hotspotDataSource.entities.removeAll();

        if (!items || items.length === 0) return;

        const showLaserStalk = currentAltitude < 750000;

        items.forEach(item => {
            const lat = item.latitude;
            const lon = item.longitude;
            const size = item.marker_size || 22;
            const isCluster = item.is_cluster;

            // Color Palette (Standard FRP vs NASA Day/Night Satellite Overpass):
            let color = item.color_hex;
            if (window.firmsController && window.firmsController.colorMode === 'daynight' && !isCluster) {
                // NASA FIRMS standard: Solar Yellow for Day, Infrared Crimson for Night
                color = item.daynight === 'D' ? '#ffd600' : '#ff1744';
            } else if (isCluster) {
                color = '#fbbf24'; // Ember gold for clusters (matches the Orbit theme)
            } else if (item.risk_level === 'CRITICAL') {
                color = '#ff1744'; // Plasma Flare
            } else if (item.sensor_family === 'MODIS') {
                color = '#ffb300'; // NASA Golden Amber
            } else {
                color = '#ff6d00'; // NASA Solar Flame
            }

            const labelText = isCluster ? (item.count > 999 ? `${(item.count/1000).toFixed(1)}k` : `${item.count}`) : null;
            const iconUrl = createMarkerIcon(color, size, labelText, isCluster);

            const is2D = viewer.scene.mode === Cesium.SceneMode.SCENE2D;
            const hoveringHeight = (showLaserStalk && !isCluster && !is2D) ? 1800 : 50;

            const entityConfig = {
                position: Cesium.Cartesian3.fromDegrees(lon, lat, hoveringHeight),
                billboard: {
                    image: iconUrl,
                    width: size * 1.8,
                    height: size * 1.8,
                    verticalOrigin: Cesium.VerticalOrigin.CENTER,
                    horizontalOrigin: Cesium.HorizontalOrigin.CENTER,
                    scaleByDistance: is2D ? undefined : new Cesium.NearFarScalar(5.0e4, 1.25, 1.2e7, 0.7),
                    disableDepthTestDistance: Number.POSITIVE_INFINITY
                },
                properties: {
                    data: item
                }
            };

            // Authentic NASA Eyes Vertical 3D Laser Beacon Stalk (only rendered in 3D mode)
            if (showLaserStalk && !isCluster && !is2D) {
                entityConfig.polyline = {
                    positions: Cesium.Cartesian3.fromDegreesArrayHeights([
                        lon, lat, 0,
                        lon, lat, hoveringHeight
                    ]),
                    width: 1.5,
                    material: new Cesium.ColorMaterialProperty(
                        Cesium.Color.fromCssColorString(color).withAlpha(0.7)
                    )
                };
            }

            hotspotDataSource.entities.add(entityConfig);
        });
    }

    return renderHotspotsOnGlobe;
}
