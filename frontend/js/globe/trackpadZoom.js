/** Zooms with two fingers or a pinch on a trackpad. */
export function enableTrackpadZoom(viewer, sscController) {
    // Prevent default Cesium wheel conflict and handle Mac trackpad directly
    sscController.zoomEventTypes = [Cesium.CameraEventType.RIGHT_DRAG, Cesium.CameraEventType.PINCH];

    // 1. Two-finger scroll & trackpad pinch on macOS (Safari, Chrome, Firefox)
    window.addEventListener('wheel', (e) => {
        // If scrolling inside left/right panels, allow normal sidebar scroll
        if (e.target.closest('.left-panel, .right-panel, .modal-body, .firms-analytics-drawer, .firms-timeline-bar')) {
            return;
        }

        e.preventDefault();

        const camera = viewer.camera;
        if (!camera) return;

        const delta = e.deltaY;
        const isMacPinch = e.ctrlKey;
        const sensitivity = isMacPinch ? 0.0055 : 0.0022;

        if (viewer.scene.mode === Cesium.SceneMode.SCENE2D) {
            // 2D Orthographic Zoom
            const currentWidth = (camera.frustum && camera.frustum.width) ? camera.frustum.width : 20000000;
            const zoomAmount = currentWidth * Math.min(0.35, Math.max(0.04, Math.abs(delta) * sensitivity * 1.8));
            if (delta < 0) {
                camera.zoomIn(zoomAmount);
            } else if (delta > 0) {
                camera.zoomOut(zoomAmount);
            }
            if (window.cameraController) window.cameraController._handleCameraChange();
            return;
        }

        // 3D Altitude Zoom
        if (!camera.positionCartographic) return;

        const altitude = camera.positionCartographic.height;

        // Proportional altitude zoom (butter-smooth across all zoom levels)
        const zoomStep = Math.min(altitude * 0.35, Math.max(80.0, altitude * Math.abs(delta) * sensitivity));

        if (delta < 0) {
            // Scroll UP / Pinch OUT = Zoom In
            camera.zoomIn(zoomStep);
        } else if (delta > 0) {
            // Scroll DOWN / Pinch IN = Zoom Out
            camera.zoomOut(zoomStep);
        }
    }, { passive: false });

    // 2. Safari Native Mac Trackpad Pinch Gesture (gesturestart / gesturechange / gestureend)
    let safariPinchStartScale = 1.0;
    document.addEventListener('gesturestart', (e) => {
        if (!e.target.closest('.left-panel, .right-panel')) {
            e.preventDefault();
            safariPinchStartScale = e.scale;
        }
    }, { passive: false });

    document.addEventListener('gesturechange', (e) => {
        if (!e.target.closest('.left-panel, .right-panel')) {
            e.preventDefault();
            const camera = viewer.camera;
            if (!camera || !camera.positionCartographic) return;

            const altitude = camera.positionCartographic.height;
            const deltaScale = e.scale - safariPinchStartScale;
            safariPinchStartScale = e.scale;

            const zoomStep = altitude * Math.min(0.4, Math.abs(deltaScale) * 0.9);
            if (deltaScale > 0) {
                camera.zoomIn(zoomStep); // Spreading fingers = Zoom IN
            } else if (deltaScale < 0) {
                camera.zoomOut(zoomStep); // Pinching fingers = Zoom OUT
            }
        }
    }, { passive: false });

    document.addEventListener('gestureend', (e) => {
        safariPinchStartScale = 1.0;
    });
}
