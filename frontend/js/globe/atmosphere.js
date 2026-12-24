/** The blue haze around the planet and the dark space behind it. */
export function setUpAtmosphere(viewer, globe, skyAtmosphere) {
    // Authentic Rayleigh (blue sky) & Mie scattering halo
    globe.atmosphereRayleighCoefficient = new Cesium.Cartesian3(5.5e-6, 13.0e-6, 22.4e-6);
    globe.atmosphereMieCoefficient = new Cesium.Cartesian3(21e-6, 21e-6, 21e-6);
    globe.atmosphereRayleighScaleHeight = 8500.0;
    globe.atmosphereMieScaleHeight = 1200.0;
    globe.atmosphereMieAnomaly = 0.85;

    // Atmospheric glow horizon
    skyAtmosphere.show = true;
    skyAtmosphere.atmosphereLightIntensity = 10.0;
    skyAtmosphere.saturationShift = 0.12;
    skyAtmosphere.brightnessShift = 0.05;

    // Deep space background
    viewer.scene.backgroundColor = Cesium.Color.fromCssColorString('#020409');
}
