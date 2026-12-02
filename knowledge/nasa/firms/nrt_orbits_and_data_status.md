---
source: NASA FIRMS documentation and EarthPulse feed observations
title: FIRMS Near-Real-Time Data, Overpass Times and Satellite Status
category: data_sources
dataset: FIRMS_GLOBAL
satellite: Terra, Aqua, Suomi-NPP, NOAA-20, NOAA-21
date: 2026-12-02
---

# FIRMS Near-Real-Time Data, Overpass Times and Satellite Status

## Near-real-time versus standard products
FIRMS distributes near-real-time (NRT) active fire detections within about three hours of a satellite overpass. NRT records are later replaced by standard, science-quality products, which can take roughly two to five months. Live monitoring should use NRT data, while research and long-term statistics should use the standard products. EarthPulse labels each record with its processing version and observation status.

## Overpass times
Terra crosses the equator at about 10:30 local time in the morning and 22:30 at night. Aqua, Suomi-NPP, NOAA-20 and NOAA-21 were designed for about 13:30 in the afternoon and 01:30 at night. Every sun-synchronous satellite images a place once by day and once by night, so day and night shares describe detections from all satellites, not a split between platforms. Hour-of-day fire calendars show bands at these overpass times, which reflect when satellites look, not when fires start.

## Satellite status seen in the feeds
In early December 2026 the FIRMS 24-hour feeds contained MODIS data from Terra and Aqua and VIIRS data from NOAA-20 and NOAA-21, while the Suomi-NPP VIIRS feed was empty. Aqua's orbit has drifted later than its original 13:30 crossing, which increases the time gap to the VIIRS satellites.

## What a hotspot is
A hotspot is a thermal anomaly detected from orbit. Most are vegetation fires, but gas flares, industrial heat sources and volcanoes also appear. A detection should not be described as a confirmed fire on the ground without other evidence.

## Burned area is a different product
Active fire products (for example MCD14ML and VNP14IMGML) record fires burning at overpass time. Burned area products (MCD64A1 and VNP64A1) map land that has burned, using changes in surface reflectance, and are monthly.
