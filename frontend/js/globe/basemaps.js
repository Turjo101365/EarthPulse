/** The satellite, map and night backgrounds of the globe. */
export function createBasemaps() {
    const webMercator = new Cesium.WebMercatorTilingScheme();

    const basemapProviders = {
        // 🌎 Google Earth Ultra-HD True Satellite (Sub-meter photorealistic satellite imagery)
        google_earth: new Cesium.UrlTemplateImageryProvider({
            url: 'https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}',
            tilingScheme: webMercator,
            maximumLevel: 21,
            credit: '© Google Earth Satellite'
        }),

        // 🏷️ Google Earth Hybrid (Satellite Imagery + Geographic Borders, Roads & Cities)
        google_hybrid: new Cesium.UrlTemplateImageryProvider({
            url: 'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
            tilingScheme: webMercator,
            maximumLevel: 21,
            credit: '© Google Earth Hybrid'
        }),

        // 🛰️ Ultra-High-Resolution Real Satellite (Esri / Maxar)
        satellite: new Cesium.UrlTemplateImageryProvider({
            url: 'https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            tilingScheme: webMercator,
            maximumLevel: 19,
            credit: 'Esri, Maxar, Earthstar Geographics'
        }),

        // 🌍 NASA Blue Marble (Deep ocean bathymetry, topography relief)
        bluemarble: new Cesium.UrlTemplateImageryProvider({
            url: 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg',
            tilingScheme: webMercator,
            maximumLevel: 8,
            credit: 'NASA GIBS Blue Marble'
        }),

        // ☁️ Real Daily NASA Satellite with Dynamic Cloud Formations
        clouds: new Cesium.UrlTemplateImageryProvider({
            url: 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/MODIS_Terra_CorrectedReflectance_TrueColor/default/2024-05-01/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg',
            tilingScheme: webMercator,
            maximumLevel: 9,
            credit: 'NASA GIBS MODIS Terra Real-time Clouds & Reflectance'
        }),

        // 🌃 NASA Black Marble (Glowing Earth at Night / City Lights)
        night: new Cesium.UrlTemplateImageryProvider({
            url: 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/VIIRS_CityLights_2012/default/2012-04-18/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpg',
            tilingScheme: webMercator,
            maximumLevel: 8,
            credit: 'NASA GIBS VIIRS Night City Lights'
        })
    };

    return { webMercator, basemapProviders };
}
