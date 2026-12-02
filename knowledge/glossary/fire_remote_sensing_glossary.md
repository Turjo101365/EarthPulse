---
source: EarthPulse glossary compiled from NASA FIRMS, LANCE and MODIS/VIIRS product documentation
title: Fire Remote Sensing Glossary
category: glossary
date: 2026-12-02
---

# Fire Remote Sensing Glossary

## FRP
Fire Radiative Power (FRP) is the rate of radiant heat energy released by an actively burning fire, measured in megawatts (MW). It is derived from the 4 micrometre mid-infrared radiance of the fire pixel compared with its non-fire background. Integrating FRP over time gives Fire Radiative Energy, which is proportional to the biomass burned.

## MODIS
MODIS (Moderate Resolution Imaging Spectroradiometer) is a NASA sensor on the Terra and Aqua satellites. Its active fire product detects fires in pixels of about 1 km at nadir and has a continuous record since 2000, which makes it the long-term reference for fire statistics.

## VIIRS
VIIRS (Visible Infrared Imaging Radiometer Suite) is a sensor on the Suomi-NPP, NOAA-20 and NOAA-21 satellites. Its 375 m I-band active fire product uses pixels about seven times smaller in area than MODIS, so it detects smaller and cooler fires and gives sharper fire perimeters.

## Hotspot
A hotspot is a satellite pixel flagged as containing a thermal anomaly hotter than its surroundings. Most hotspots are vegetation fires, but gas flares, industrial heat sources and volcanoes can also appear, so a hotspot is a detection rather than a confirmed fire on the ground.

## FIRMS
FIRMS (Fire Information for Resource Management System) is the NASA system that distributes MODIS and VIIRS active fire detections in near real time, usually within about three hours of a satellite overpass, as maps, files and web services.

## NRT
Near-real-time (NRT) data are detections processed quickly for monitoring. They are later replaced by standard science-quality products, which can take roughly two to five months, so research should use the standard products.

## Harmonization
Harmonization means combining MODIS and VIIRS detections into one consistent record. Because one MODIS pixel usually contains several VIIRS pixels and the satellites pass at different times, EarthPulse links VIIRS pixels to the MODIS footprint that contains them within a time window and keeps the source IDs of every original detection.

## H3
H3 is a hierarchical hexagonal grid that divides the Earth into cells at 16 resolutions. Hexagons have equidistant neighbours, which makes them well suited to counting fire activity, ranking risk zones and finding anomalies per area.

## DBSCAN
DBSCAN is a density-based clustering algorithm that groups points lying within a set distance of each other. EarthPulse uses it with a 0.75 km radius to group VIIRS pixels from the same overpass into one fire event.

## MCD14ML
MCD14ML is the MODIS Collection 6.1 monthly active fire location product, combining Terra and Aqua detections at 1 km with FRP, confidence and acquisition time for each fire pixel.

## VNP14IMGML
VNP14IMGML is the Suomi-NPP VIIRS 375 m monthly active fire location product. VJ114IMG and VJ214IMG are the equivalent products from NOAA-20 and NOAA-21.

## MCD64A1
MCD64A1 is the MODIS 500 m monthly burned area product. It maps land that has burned by detecting persistent changes in surface reflectance, which is different from active fire products that record fires burning at overpass time. VNP64A1 is the VIIRS equivalent.

## Burned area
Burned area is the land surface that has burned, mapped from changes in surface reflectance over days to weeks. It differs from active fire detections, which only record fires burning when a satellite passes.

## Terra and Aqua
Terra and Aqua are NASA satellites carrying MODIS. Terra crosses the equator at about 10:30 local time in the morning and Aqua was designed for about 13:30 in the afternoon, so together they view most places up to four times a day.

## Spatial block holdout
Spatial block holdout is a model evaluation method that splits the map into geographic blocks and keeps whole blocks for testing. It prevents nearby, almost identical observations from appearing in both training and test data, which would otherwise inflate accuracy.

## PR-AUC
PR-AUC is the area under the precision-recall curve. It is preferred over ROC-AUC when the positive class is rare, as with fire events, because it focuses on how well the rare class is found without false alarms.

## Isolation Forest
Isolation Forest is an anomaly detection method that isolates unusual records with random splits; records that need few splits are anomalies. EarthPulse uses it to flag unusual fire activity per area and day.

## Reinforcement learning
Reinforcement learning trains an agent to choose actions that maximise reward in an environment. EarthPulse uses DQN and PPO agents to choose which fire cluster each response team should go to in a simulated scenario.
