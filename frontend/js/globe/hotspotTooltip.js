/** The card that follows the mouse over a hotspot, and the click on a hotspot. */
export function setUpHotspotTooltip(viewer, uiController, cameraController) {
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
}
