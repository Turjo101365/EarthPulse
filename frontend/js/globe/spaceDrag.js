/** Lets the globe be turned by dragging the space around it. */
export function enableSpaceDrag(viewer) {
    let isSpaceDragging = false;
    let spaceDragLastX = 0;
    let spaceDragLastY = 0;

    viewer.canvas.addEventListener('mousedown', (e) => {
        if (e.button !== 0) return; // Only primary left click
        // Only space-drag in 3D mode! In 2D, let Cesium translate/pan normally!
        if (viewer.scene.mode !== Cesium.SceneMode.SCENE3D) return;

        const rect = viewer.canvas.getBoundingClientRect();
        const mouseX = e.clientX - rect.left;
        const mouseY = e.clientY - rect.top;
        const ray = viewer.camera.getPickRay(new Cesium.Cartesian2(mouseX, mouseY));
        const intersection = viewer.scene.globe.pick(ray, viewer.scene);
        if (!Cesium.defined(intersection)) {
            // Click was in outer space outside the Earth globe!
            isSpaceDragging = true;
            spaceDragLastX = e.clientX;
            spaceDragLastY = e.clientY;
        }
    });

    window.addEventListener('mousemove', (e) => {
        if (!isSpaceDragging || viewer.scene.mode !== Cesium.SceneMode.SCENE3D) return;
        const dx = e.clientX - spaceDragLastX;
        const dy = e.clientY - spaceDragLastY;
        spaceDragLastX = e.clientX;
        spaceDragLastY = e.clientY;

        // Proportional rotation around Earth's center
        const rotFactor = 0.0035;
        viewer.camera.rotate(Cesium.Cartesian3.UNIT_Z, dx * rotFactor);
        viewer.camera.rotate(viewer.camera.right, -dy * rotFactor);
    });

    window.addEventListener('mouseup', (e) => {
        if (e.button === 0) {
            isSpaceDragging = false;
        }
    });
}
