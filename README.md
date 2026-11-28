# Cassini Hackathon

CASSINI Hackathon Romania, 27–29 November 2026 (UPB, Centrul PRECIS). Theme: *EU Space for Peace and Resilience*.

## Problem

Drones attack commercial ships and other targets in the Black Sea, mostly at night (for example the strikes near the Sulina canal on 13–14 November 2026). Merchant ships carry no sensors that could warn them in time.

## Solution: early detection + trajectory prediction

```
1. Sensors      IR + visible cameras on ships / at the coast; position and time from Galileo
2. Detection    computer vision model (YOLO) → bounding box → bearing angles
3. Localisation 2+ sensors → triangulation → 3D position
4. Prediction   IMM-Kalman filter → cone of future positions (confidence regions)
5. Risk         cone × ship positions (AIS) → time to impact; Copernicus context (Sentinel-1, ERA5 clouds)
6. Alert        threatened ships, Coast Guard, ISU
```

## EU space data

- **Galileo / EGNOS:** sensor positioning and time synchronisation, OSNMA against spoofing
- **Copernicus:** Sentinel-1 SAR (vessel picture), ERA5 (cloud base, visibility → which sensors work)

## Challenge

Challenge 2: crisis response and civil resilience (linked to challenge 3).

## Dashboard

The landing page and the operator console are public at https://icarusalert.com (simulated data). Their code is in [`dashboard/`](dashboard/), a copy made for reading (decision 0075).

The site's main repository, where changes are made and from which Lovable publishes, is https://github.com/Voicu-Alex/screenshot-match (private). Change the site there, not in `dashboard/`.
