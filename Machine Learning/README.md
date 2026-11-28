# Black Sea Watch - hidden ships, GNSS jamming and hotspots seen from space

*CASSINI Hackathon #12 - Challenge 3: countering transnational crime and terrorism with space data*

The Black Sea is both a war zone and a smuggling route. This project uses **free EU satellite data**
(Copernicus Sentinel-1 radar, Sentinel-2 optical) plus open sources (news events from the GDELT database, navigation warnings,
aircraft GNSS reports, Global Fishing Watch ship data) to answer three questions:

1. **Where is it dangerous?** - drones, attacks on ships, sea mines, smuggling.
2. **Where should we look next week?** - a forecast of incidents and of GNSS (GPS / Galileo) jamming.
3. **Which ships are hiding, and where are the satellites blind?** - ships that switch off their identification
   signal, and areas where military transmitters blind the satellite radar.

---

## Next week's forecast: 27 Nov - 3 Dec 2026

![Where to look next week](docs/img/next_week_forecast_map.png)

**How to read this map**
- The sea is cut into **hexagons of about 1,800 km2** (roughly 45 km across). Every area gets the same size of cell,
  so places can be compared fairly.
- **Blue hexagon = high risk of an incident next week.** "Incident" means a drone or missile attack on ships or ports,
  an attack on a vessel, a drifting sea mine, sabotage of cables or pipelines, or smuggling - events found in news,
  official navigation warnings and conflict data.
- **Orange hexagon = high risk of a GNSS jamming spike next week** - see the box below.
- **The number is the rank**: 1 = highest risk of that colour. Only the top 10 of each colour are drawn.
- **Place names** are the nearest port, cape or town, to help you find the hexagon. Several orange hexagons are in open
  sea tens of km away from the named place (distances in the table).
- **Light-blue shape** = Black Sea and Sea of Azov. **Dashed outer line** = the edge of the area we analyse (the sea
  plus a ~30 km coastal strip). **Dashed inner lines** = the 8 zones used for the statistics (names explained at the end).
- The forecast uses everything known up to 26 Nov 2026.

> **What is a "GNSS jamming spike"?**
> - **GNSS** = satellite navigation: GPS (US), **Galileo** (EU), GLONASS, BeiDou. Ships, aircraft and drones compute
>   their position from these signals. **EGNOS** is the European system that corrects GPS/Galileo and warns when a
>   position cannot be trusted.
> - **Jamming** = a transmitter on the ground drowns the very weak satellite signal in radio noise, so receivers lose
>   their position or compute a wrong one. **Spoofing** is worse: a fake signal makes the receiver believe it is
>   somewhere else. Both are used heavily in this war, especially against drones that navigate by GPS.
> - **How we measure it:** aircraft automatically broadcast (ADS-B) how accurate their own position is. The GPSJam
>   service counts, every day and for every hexagon, the share of aircraft reporting a bad position.
> - **A spike** = next week **at least 10 %** of the aircraft in that hexagon are affected **and** that is **at least
>   5 percentage points above** the hexagon's own average of the last 4 weeks - a sudden rise, not the usual level.
>   Usually 15 % -> next week 25 %: **spike**. Always 30 %: **not a spike** - that is *chronic* jamming, shown on the
>   yearly map further down. Usually 2 % -> 6 %: **not a spike** (below 10 %).
> - **Why it matters:** ships and offshore platforms (Neptun Deep is #2) can get a wrong position; AIS positions come
>   from GPS, so jammed or spoofed GPS also means false AIS positions; spikes often come with drone defence or military
>   operations. With the forecast you can warn ships and operators to use backup navigation, and send EGNOS/Galileo
>   integrity checks where they matter. Galileo's signal authentication (OSNMA) helps against spoofing.

| Rank | Highest risk of an incident (drones, attacks...) | Highest risk of a GNSS jamming spike |
|---|---|---|
| 1 | Odesa | Bilhorod-Dnistrovskyi (Dniester estuary) |
| 2 | Novorossiysk | Neptun Deep gas field (Romanian offshore) |
| 3 | Izmail (Danube) | open sea ~50 km south-west of Sevastopol |
| 4 | Sochi | open sea ~65 km south of Sfantu Gheorghe (Danube Delta) |
| 5 | Tuapse | open sea ~90 km north-west of Cape Tarkhankut |
| 6 | Kerch Strait | off Sukhumi (Abkhazia) |
| 7 | Vylkove (Danube mouth) | open sea ~40 km south of Gelendzhik |
| 8 | Sea of Azov near Berdiansk | open sea ~90 km south-west of Neptun Deep |
| 9 | Nesebar | Georgian / Abkhaz coast near Ochamchire |
| 10 | Bosphorus approaches | open sea ~130 km south-west of Sevastopol |

**How much to trust it** (tested on the 8 most recent weeks, which were never used for training or tuning):
- **GNSS jamming spikes: about 4 out of 10** flagged areas really had a spike the next week. Pure chance gives about
  1 in 7, the best simple rule about 3 in 10. *(An earlier version of this page said 7 in 10. That number was
  inflated by a counting mistake - the last week of data had only 4 days - and is now fixed.)*
- **Incidents: about 1 in 5** flagged areas had an incident the next week, and **1 in 2 of the top 5** (pure chance:
  1 in 50). Here a simple rule - "where incidents happened before" - is as good as the model, so the incident list
  uses that rule. It tells you where activity keeps recurring, not where the next attack will be.
- The CSV file gives each area a **risk score** (only for ordering - it is not a probability) and an **expected hit
  rate**: how often areas at that rank really had the event in the test weeks.

Full list (20 areas per threat, with coordinates): `data/outputs/next_week_watchlist.csv`.

---

## Where we used machine learning and computer vision - and what came out

| Tool | What it does, in plain words | Data it learns from | Result |
|---|---|---|---|
| **1. Forecast model** (machine learning) | Splits the sea into ~370 hexagons of ~1,800 km2 and learns, from one year of weekly history, which areas tend to have trouble the following week. | News events, navigation warnings, aircraft GNSS reports, ship behaviour from Global Fishing Watch | GNSS jamming spikes: right ~4 in 10 times (chance ~1 in 7, best simple rule ~3 in 10). Incidents: a simple "where it happened before" rule is as good (~1 in 5), so the incident list uses it. |
| **2. Ship detector** (computer vision) | Finds ships in Sentinel-1 **radar** images - works through clouds and at night. | 825 example ships in Black Sea radar images, labelled with Global Fishing Watch detections | Finds the ships in **97 %** of test images from months it never saw, **0** false alarms on empty sea. Misses most very small boats. |
| **3. Hidden-ship check** (computer vision + AIS) | Compares the ships the radar *sees* with the ships that *announce themselves* over AIS. | Detector output + Global Fishing Watch AIS positions | Week of 20-26 Nov: Sevastopol **0 of 14** detections broadcasting AIS, Odesa **0 of 5**, Novorossiysk **3 of 20** - vs Constanta anchorage **24 of 25**. |
| **4. Radar-jamming map** (satellite image analysis) | Finds where the satellite radar itself is blinded by military transmitters (electronic warfare). | 365 daily Sentinel-1 images of the whole sea | Kerch Strait blinded on **49 %** of days, eastern sea 11 %, Crimea/Azov 9 %, Romania and Bulgaria ~0-1 %. Blind areas repeat week after week (60 % of the time). |

![Ships seen by our radar detector vs AIS](docs/img/dark_vessels_gallery.png)

**How to read these images**
- Each panel is a **10 x 10 km piece of sea seen by the Sentinel-1 radar** on the date and time printed at the bottom.
  Radar works at night and through clouds.
- **Shades of grey** = how strongly the surface reflects the radar: calm sea is dark, rough sea is lighter, **ships
  (metal) are small bright spots**. The **flat light-grey areas are land**, masked out with a Sentinel-2 land/water
  map so that buildings and quays are never counted as ships.
- **Circles** = ships found by our detector (computer vision):
  **orange = no AIS signal from that spot within +-1 hour** (a silent, "dark" ship);
  **blue = the ship is broadcasting AIS**.
- **Panel title** = totals for the whole week (all satellite passes), e.g. "14 detections over 6 passes, 14 without
  AIS". A ship anchored all week is counted once per pass. The image shows one of those passes.
- **Constanta and northern Bosphorus anchorages are controls** - places where ships normally broadcast AIS. Constanta
  (24 of 25 matched) shows the method works. At the Bosphorus only 3 ships were seen in 2 usable passes and none
  matched - too few to judge; ships moving in the traffic lane are easily missed by hourly AIS positions.
- **The Kerch panel is almost white**: the radar was blinded by radio interference (next map). In 3 of 4 passes that
  week no ship could be detected there at all.

![Where the satellite radar is blinded](docs/img/rfi_frequency_map.png)

**How to read this map**
- Sentinel-1 is a radar: it sends microwave pulses and listens for the echo. Military radars and jammers transmitting
  on similar frequencies flood its receiver, and the image shows **bright stripes or white patches**. There, the image
  is useless - ships cannot be seen.
- For **every day of one year** we looked at the whole sea at ~1 km detail. A hexagon counts as "blinded" on a day when
  at least 5 % of its sea area shows this abnormal brightness (normal open sea is very dark in this radar channel).
- **Colour = share of days with interference**: pale violet = rarely, dark violet = often (darkest: Kerch Strait,
  about half of all days). **Empty hexagons** = interference (almost) never seen. Land is excluded with a Sentinel-2
  land/water map.
- **Why it matters:** it shows where electronic-warfare equipment is active; it marks **blind spots of satellite
  monitoring** - exactly where a ship could hide; and it is **predictable**: a hexagon blinded this week is blinded
  again next week in 60 % of cases (vs 11 % normally).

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

**How to read this map** (one year, two panels on the same hexagons)
- **Left, blue - incidents.** How many incidents happened in each hexagon over the year, weighted by severity
  (an attack counts more than a minor event). Darker blue = more incidents.
- **Right, orange - chronic GNSS jamming** on a 0-100 score that combines *how often* and *how strongly*: for example,
  jammed on half of the days with 30 % of aircraft affected each time gives 15. Darker orange = worse.
- **Hatched grey hexagons (right)** = not enough flights to measure (airspace over Crimea and the east is closed). This
  means **"unknown", not "no jamming"**.
- **Circled numbers** = the top-10 hotspots when incidents and jamming are combined.
- Dashed lines and zone names as on the forecast map.

## Words used on the maps

| Word | Meaning |
|---|---|
| **GNSS** | Satellite navigation (GPS, Galileo, GLONASS, BeiDou). |
| **Galileo / EGNOS** | The EU's own navigation satellites / the EU system that corrects GPS and Galileo and warns when they are unreliable. |
| **Jamming** | Radio noise that blocks satellite-navigation signals. |
| **Spoofing** | A fake navigation signal that makes a receiver show a wrong position. |
| **Jamming spike** | A sudden rise in jamming in one hexagon: >= 10 % of aircraft affected and >= 5 points above its last-4-weeks average. |
| **AIS** | The radio "ID card" of a ship: name, position, speed, course, broadcast automatically. |
| **Dark / silent ship** | A ship seen by radar while no AIS signal comes from its position. |
| **Sentinel-1** | EU (Copernicus) radar satellite - sees ships day and night, through clouds. |
| **Sentinel-2** | EU optical satellite - a camera; clouds block it. Used here for land/water maps. |
| **Radio interference (RFI)** | Strong transmitters on the ground that blind the Sentinel-1 radar. |
| **Hexagon** | One cell of the grid covering the sea, about 1,800 km2 (~45 km across). |
| **Incident** | Drone or missile attack, attack on a vessel, sea mine, sabotage, smuggling. |

**The 8 zones:** *odesa snake island* = waters from Odesa to Snake Island (Ukraine's export corridor);
*danube delta border* = the Danube Delta and the Romania-Ukraine river border (Izmail, Reni, Sulina);
*constanta ro eez* = Constanta and Romania's offshore economic zone, incl. the Neptun Deep gas field;
*bulgaria coast eez* = Bulgarian coast and offshore zone (Kaliakra, Varna, Burgas);
*crimea kerch* = Crimea's coast, the Kerch Strait and the Sea of Azov;
*eastern black sea* = Russian and Georgian ports from Novorossiysk to Batumi;
*bosphorus north* = the sea approaches to the Bosphorus (Istanbul Strait);
*central offshore* = the open central sea and the Turkish (Anatolian) coast.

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
- **The ship detector was trained on data prepared before a fix**: for a ship seen in the morning, the evening image
  of the same day was sometimes used. Every label still sits on a real ship, but some ships were lost, so the training
  set is smaller than it could be. Rebuilding it and retraining is the next step.
- **ACLED** (verified conflict data) is supported but needs an account; this run used news (GDELT) and official
  navigation warnings only.

---

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env      # optional free keys: Global Fishing Watch, Copernicus Data Space
python run_pipeline.py --days 365          # collect data, rank zones, train the forecast, write the report
python -m src.cv.detect --top-hotspots 10  # scan recent Sentinel-1 passes for ships with / without AIS
python docs/make_figures.py --gallery      # rebuild the images on this page from the outputs
```

Results land in `data/outputs/` (`summary_report.md`, `next_week_watchlist.csv`, `zone_stats.csv`, maps).
How everything works - data sources, formulas, model training on Kaggle, file formats - is in
[docs/TECHNICAL.md](docs/TECHNICAL.md).
