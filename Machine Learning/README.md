# Black Sea Watch - hidden ships, GNSS jamming and hotspots seen from space

*CASSINI Hackathon #12 - Challenge 3: countering transnational crime and terrorism with space data*

The Black Sea is both a war zone and a smuggling route. This project uses **free EU satellite data**
(Copernicus Sentinel-1 radar, Sentinel-2 optical) plus open sources (news events, navigation warnings,
aircraft GNSS reports, Global Fishing Watch ship data) to answer three questions:

1. **Where is it dangerous?** - drones, attacks on ships, sea mines, smuggling.
2. **Where should we look next week?** - a forecast of incidents and of GNSS (GPS / Galileo) jamming.
3. **Which ships are hiding, and where are the satellites blind?** - ships that switch off their identification
   signal, and areas where military transmitters blind the satellite radar.

---

## Next week's forecast: 30 Nov - 6 Dec 2026

![Where to look next week](docs/img/next_week_forecast_map.png)

| Rank | Highest risk of an incident (drones, attacks...) | Highest risk of a GNSS jamming spike |
|---|---|---|
| 1 | Odesa | Bilhorod-Dnistrovskyi (Dniester estuary) |
| 2 | Izmail (Danube) | Neptun Deep gas field (Romanian offshore) |
| 3 | Kerch Strait | Cape Tarkhankut (west Crimea) |
| 4 | Chilia (Danube) | open sea ~80 km off Constanta |
| 5 | Vylkove (Danube mouth) | open sea ~70 km off Gelendzhik |
| 6 | Tuapse | Galati / lower Danube |
| 7 | Cape Kaliakra | open sea ~50 km off Sevastopol |
| 8 | Sulina | Tulcea |
| 9 | Nesebar | Sea of Azov, ~60 km off Berdiansk |
| 10 | Sochi | open sea ~130 km south-east of Neptun Deep |

**How much to trust it** (tested on 8 recent weeks the model had never seen):
- **GNSS jamming: about 7 out of 10** flagged areas really had a jamming spike the next week
  (a simple "same as last week" guess gets about 3 out of 10).
- **Incidents: about 1 out of 6** flagged areas had an incident (pure chance would be about 1 in 50). This is as good
  as "where something happened in the last month" - it tells you where activity keeps recurring, not where the next
  attack will be.

Full list (20 areas per threat, with coordinates): `data/outputs/next_week_watchlist.csv`.

---

## Where we used machine learning and computer vision - and what came out

| Tool | What it does, in plain words | Data it learns from | Result |
|---|---|---|---|
| **1. Forecast model** (machine learning) | Splits the sea into ~370 hexagons of ~1,800 km2 and learns, from one year of weekly history, which areas tend to have trouble the following week. | News events, navigation warnings, aircraft GNSS reports, ship behaviour from Global Fishing Watch | GNSS jamming forecast right ~7 in 10 times (vs ~3 in 10 for a simple rule). Incidents: ~1 in 6, same as the "last month" rule. |
| **2. Ship detector** (computer vision) | Finds ships in Sentinel-1 **radar** images - works through clouds and at night. | 825 example ships in Black Sea radar images, labelled with Global Fishing Watch detections | Finds the ships in **97 %** of test images from months it never saw, **0** false alarms on empty sea. Misses most very small boats. |
| **3. Hidden-ship check** (computer vision + AIS) | Compares the ships the radar *sees* with the ships that *announce themselves* over AIS. | Detector output + Global Fishing Watch AIS positions | Week of 20-26 Nov: Sevastopol **0 of 17** ships broadcasting, Odesa **0 of 5**, Novorossiysk **4 of 25** - vs Constanta anchorage **26 of 27**. |
| **4. Radar-jamming map** (satellite image analysis) | Finds where the satellite radar itself is blinded by military transmitters (electronic warfare). | 365 daily Sentinel-1 images of the whole sea | Kerch Strait blinded on **49 %** of days, eastern sea 11 %, Crimea/Azov 9 %, Romania and Bulgaria ~0-1 %. Blind areas repeat week after week (58 % of the time). |

![Ships seen by our radar detector vs AIS](docs/img/dark_vessels_gallery.png)

*Each panel is 10 x 10 km of Sentinel-1 radar. Orange circle = ship seen by the radar but not broadcasting AIS;
blue = ship broadcasting AIS. The Kerch panel is white because the radar was blinded by interference.*

![Where the satellite radar is blinded](docs/img/rfi_frequency_map.png)

---

## Main findings (one year: Dec 2025 - Nov 2026)

- **Most affected area: the Odesa - Snake Island corridor** (179 incidents, mostly drones), followed by Crimea/Kerch
  and the Danube Delta border.
- **Half of all ships seen by radar don't broadcast AIS** (34,644 of 68,584). Near Crimea and Odesa it is
  8 in 10; in Romanian and Bulgarian waters 2 in 10 or fewer.
- **GNSS jamming is chronic** along a band from Odesa down to the Romanian offshore gas fields (Neptun Deep) -
  a direct concern for Galileo/EGNOS-based navigation.
- **The Russian-controlled east blinds satellite radar** much more often than anywhere else.
- **What to do with it:** where ships hide or satellites are blind, add other sensors - Kineis satellite-IoT
  buoys, patrols, high-resolution imagery. The forecast map says where to put them first.

![Incidents and GNSS jamming over one year](docs/img/hotspots_map.png)

## What "a ship without AIS" means

AIS is a radio transponder through which a ship broadcasts its name, position and course; large and passenger ships
must use it. Radar sees a ship whether or not it cooperates, so **seen by radar but silent on AIS = worth checking**.
It is not automatically illegal: small boats are exempt, warships rarely broadcast (Sevastopol), ships entering
Ukrainian ports switch AIS off for safety (Odesa). The rest - sanctions-evading tankers, smuggling, illegal fishing -
is what this challenge is about.

## Honest limits

- **Incident locations come partly from news**, so they show where events are reported, not their exact position.
- **The ship detector learned clearly visible ships**; very small boats need more labelled examples.
- **AIS has one position per ship per hour**, so fast-moving ships can wrongly appear as "hidden". Anchored ships are
  reliable.
- **GNSS jamming is measured from aircraft (GPSJam)**; there are few flights over Crimea and the east, so jamming
  there is under-measured.

---

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env      # optional free keys: Global Fishing Watch, Copernicus Data Space
python run_pipeline.py --days 365          # collect data, rank zones, train the forecast, write the report
python -m src.cv.detect --top-hotspots 10  # scan recent Sentinel-1 passes for ships with / without AIS
```

Results land in `data/outputs/` (`summary_report.md`, `next_week_watchlist.csv`, `zone_stats.csv`, maps).
How everything works - data sources, formulas, model training on Kaggle, file formats - is in
[docs/TECHNICAL.md](docs/TECHNICAL.md).
