/** Draws the round markers of the hotspots, each look only once. */
export function createMarkerIcons() {
    const iconCache = new Map();

    function createMarkerIcon(colorHex, size, label = null, isCluster = false) {
        const key = `${colorHex}_${size}_${label || ''}_${isCluster}`;
        if (iconCache.has(key)) {
            return iconCache.get(key);
        }

        const canvas = document.createElement('canvas');
        const cSize = Math.max(64, Math.floor(size * 2.4));
        canvas.width = cSize;
        canvas.height = cSize;
        const ctx = canvas.getContext('2d');
        const center = cSize / 2;
        const radius = cSize * 0.42;

        if (isCluster) {
            // =========================================================
            // NASA Eyes Macro Cluster Telemetry Target
            // =========================================================
            // Subtle glowing radar halo
            const aura = ctx.createRadialGradient(center, center, radius * 0.3, center, center, radius);
            aura.addColorStop(0, colorHex + '28');
            aura.addColorStop(0.8, colorHex + '12');
            aura.addColorStop(1, 'transparent');
            ctx.fillStyle = aura;
            ctx.beginPath();
            ctx.arc(center, center, radius, 0, Math.PI * 2);
            ctx.fill();

            // Segmented HUD Radar Ring (4 arcs)
            ctx.strokeStyle = colorHex;
            ctx.lineWidth = 2.2;
            const segments = 4;
            const gap = 0.26;
            const segAngle = (Math.PI * 2 / segments) - gap;
            for (let i = 0; i < segments; i++) {
                const start = i * (segAngle + gap) + 0.13;
                const end = start + segAngle;
                ctx.beginPath();
                ctx.arc(center, center, radius * 0.86, start, end);
                ctx.stroke();
            }

            // Inner dark glass circular badge
            ctx.fillStyle = 'rgba(7, 14, 28, 0.90)';
            ctx.beginPath();
            ctx.arc(center, center, radius * 0.65, 0, Math.PI * 2);
            ctx.fill();
            ctx.strokeStyle = 'rgba(255, 255, 255, 0.45)';
            ctx.lineWidth = 1;
            ctx.stroke();

            // Center neon badge with glowing count
            ctx.fillStyle = '#ffffff';
            ctx.font = `bold ${Math.floor(radius * 0.50)}px "JetBrains Mono", sans-serif`;
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.shadowColor = colorHex;
            ctx.shadowBlur = 8;
            ctx.fillText(label || '', center, center);
            ctx.shadowBlur = 0;

        } else {
            // =========================================================
            // NASA Eyes Holographic Active Fire Blip / Reticle
            // =========================================================
            // 1. Soft Outer Luminous Bloom
            const halo = ctx.createRadialGradient(center, center, radius * 0.1, center, center, radius * 0.96);
            halo.addColorStop(0, colorHex + 'aa');
            halo.addColorStop(0.4, colorHex + '55');
            halo.addColorStop(0.8, colorHex + '15');
            halo.addColorStop(1, 'transparent');
            ctx.fillStyle = halo;
            ctx.beginPath();
            ctx.arc(center, center, radius * 0.96, 0, Math.PI * 2);
            ctx.fill();

            // 2. Outer Thin Neon Targeting Ring
            ctx.strokeStyle = colorHex;
            ctx.lineWidth = 1.6;
            ctx.shadowColor = colorHex;
            ctx.shadowBlur = 6;
            ctx.beginPath();
            ctx.arc(center, center, radius * 0.62, 0, Math.PI * 2);
            ctx.stroke();
            ctx.shadowBlur = 0;

            // 3. Directional Compass Crosshairs (North, South, East, West)
            ctx.strokeStyle = '#ffffff';
            ctx.lineWidth = 1.5;
            const rIn = radius * 0.68;
            const rOut = radius * 0.88;
            ctx.beginPath(); ctx.moveTo(center, center - rIn); ctx.lineTo(center, center - rOut); ctx.stroke();
            ctx.beginPath(); ctx.moveTo(center, center + rIn); ctx.lineTo(center, center + rOut); ctx.stroke();
            ctx.beginPath(); ctx.moveTo(center + rIn, center); ctx.lineTo(center + rOut, center); ctx.stroke();
            ctx.beginPath(); ctx.moveTo(center - rIn, center); ctx.lineTo(center - rOut, center); ctx.stroke();

            // 4. Middle Concentric Ring
            ctx.strokeStyle = 'rgba(255, 255, 255, 0.75)';
            ctx.lineWidth = 1.2;
            ctx.beginPath();
            ctx.arc(center, center, radius * 0.38, 0, Math.PI * 2);
            ctx.stroke();

            // 5. Brilliant White-Hot Luminous Core
            ctx.fillStyle = '#ffffff';
            ctx.shadowColor = colorHex;
            ctx.shadowBlur = 10;
            ctx.beginPath();
            ctx.arc(center, center, radius * 0.22, 0, Math.PI * 2);
            ctx.fill();
            ctx.shadowBlur = 0;
        }

        const dataUrl = canvas.toDataURL();
        iconCache.set(key, dataUrl);
        return dataUrl;
    }

    return createMarkerIcon;
}
