---
source: EarthPulse engineering notes (backend/app/harmonizer/matching.py)
title: EarthPulse Footprint-Aware MODIS-VIIRS Matcher
category: harmonization
dataset: FIRMS_GLOBAL
satellite: MODIS, VIIRS
date: 2026-12-02
---

# EarthPulse Footprint-Aware MODIS-VIIRS Matcher

## Why position alone is not enough
A MODIS active-fire pixel is about 1 km wide at nadir and grows to roughly 2 by 4.8 km at the swath edge. A VIIRS I-band pixel is about 375 m wide and grows to about 0.8 km at the edge. One MODIS fire pixel therefore usually contains several VIIRS fire pixels, and the two sensors fly on different satellites with different overpass times. Matching detections only by nearby latitude and longitude double-counts fires and mixes unrelated detections.

## Matching rule
A VIIRS pixel is linked to a MODIS pixel when the distance between them is at most half the MODIS pixel diagonal plus half the VIIRS pixel diagonal plus a 0.4 km geolocation error, and when the acquisition times differ by at most the time window. Each VIIRS pixel is assigned to its best-scoring admissible MODIS pixel. The score combines normalized distance, normalized time gap and agreement of the two confidence values. Unmatched VIIRS pixels from the same overpass are grouped with DBSCAN (0.75 km) into VIIRS-only events; unmatched MODIS pixels become MODIS-only events.

## Default time window of 120 minutes
Aqua, Suomi-NPP, NOAA-20 and NOAA-21 were designed for an afternoon orbit near 13:30 local time, but Aqua's orbit has drifted. On the FIRMS near-real-time feeds analysed in December 2026, the median time gap between spatially matching Aqua and VIIRS pixels was about 105 minutes, so a 60-minute window missed most real co-observations. EarthPulse therefore uses a 120-minute window by default. Terra crosses near 10:30 local time and is rarely co-observed with VIIRS.

## Provenance
Original observations are never modified or deleted. Every harmonized event keeps the IDs of its source MODIS and VIIRS detections (modis_ids, viirs_ids), the matcher version and the maximum match distance and time gap, so the matching can be re-run with new parameters.

## FRP calibration
Fire Radiative Power is expressed in MODIS-equivalent units because MODIS has the long baseline since 2000. A log-log least-squares fit, log(FRP_MODIS) = a + b log(sum of matched VIIRS FRP), is fitted on matched pairs each run and used to convert VIIRS-only events.

## Evaluation
Match rates are reported only for co-observed detections, meaning both sensors imaged the same 0.5 degree area within the time window, because a sensor cannot confirm a fire it did not observe. On the 24-hour feed of 1 to 2 December 2026, 35.6 percent of co-observed MODIS pixels were matched, with 3.6 VIIRS pixels per matched MODIS pixel and a mean distance of 0.89 km. On a controlled benchmark with simulated VIIRS pixels placed inside and around real MODIS footprints, the matcher reached precision 0.996, recall 0.998 and F1 0.997. The benchmark validates the algorithm; it is not a measure of real-world agreement between the sensors.

## Fire activity calendar
Harmonized events are counted per day, per month and per hour of day, split into MODIS plus VIIRS, MODIS-only and VIIRS-only events. Keeping the split visible makes the calendar consistent when the sensor mix changes, for example during the transition from MODIS to VIIRS.
