# 0009: A radar detection is "dark" when no AIS position lies within ±1 h and ±0.015°; blinded passes are logged, not counted as empty

- Date: 2026-11-28
- Who: flavius
- Status: accepted, extended by 0029
- Supersedes: —
- Affects: CONTRACTS (`sar_vessel_scan.csv`, `sar_scan_tiles.csv`), Modules D and E
- Source: `Machine Learning/src/cv/detect.py`, `docs/TECHNICAL.md` §3 and §4 (commits 44895a9 to 338d0fa)

## Context
- Global Fishing Watch (GFW) reports no intentional AIS-gap event in the Black Sea over the year. A vessel that hides can only be found by comparing radar with AIS.
- Around the Kerch Strait the Sentinel-1 image is often saturated by ground emitters. A saturated pass shows no ships at all.

## Decision
- AIS positions come from GFW hourly presence. A detection is matched when an AIS position lies within ±1 hour and within 0.015° in both latitude and longitude, about 1.5 km.
- Each pass is requested for its own acquisition time (±5 minutes), never as a whole-day mosaic.
- Each pass gets a status:
  - `rfi_suspected` when the median VV backscatter over open sea is above −5 dB
  - `no_data` when less than half of the tile has data, or more than 90 % of the sea is at the noise floor
  - `ok` otherwise
- Land is removed with a Sentinel-2 water mask widened by 30 m.

## Alternatives considered
- GFW AIS-gap events: there are none for this sea.
- Whole-day requests: they returned the evening pass for a morning acquisition, which double-counted vessels and checked AIS 12 hours off.

## Consequences
- Matching is reliable for anchored and slow vessels. A fast vessel in a shipping lane can be flagged wrongly, because AIS presence has one position per vessel per hour.
- A dark vessel is not automatically illegal: small boats are exempt from AIS, warships rarely broadcast, and ships entering Ukrainian ports switch AIS off.
- Whoever reads the detections has to read `sar_scan_tiles.csv` with them. A pass that is not `ok` says nothing about vessels.
