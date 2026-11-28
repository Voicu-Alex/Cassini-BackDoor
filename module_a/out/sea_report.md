# Module A: maritime nodes (decision 0069)

Written by `module_a/place_sea.py`. **Synthetic:** Module C's sensor model and simulated attacks; no sea measurement exists. Legality and moorings are not modelled (decision 0069).

- Sea-facing sites: 27 (Tier 1 or critical, with an attack that starts over the sea, 15 km out), plus 9 sea assets (platforms and the anchorage, attacked from every side; decision 0070). Sea-side attacks: 2217 (direction × altitude).
- Candidates: the 8 platform decks (always used) and 7143 open-water points on a 1 km grid, ≥ 300 m off the coast.
- Design sea: Shahed-class curve with the background 10 dB louder (wind and waves on a buoy). Reach at 500 m altitude, frame in ≥ 50 % of seconds: 1010 m.
- Design sweep (each sea-side attack must be heard well enough by k nodes, land nodes first):
  - k = 2: 148 buoys, 31 of 36 sites pass
  - k = 3: 215 buoys, 36 of 36 sites pass
- **Kept: k = 3, 215 buoys.** Sea-side attacks no layout can cover k times: 0.

Red team (place_nodes.py's, 5 draws), **sea-side attacks only**, confirmed ≥ 60 s before impact. Pass (the land bar of decision 0053): ≥ 95 % per site in the design sea, and ≥ 90 % with any one buoy lost (N-1, 500 m; land nodes are not dropped).

| Site | Name | Sea dirs | Loud sea: land only | Loud sea: + buoys | Normal sea: + buoys | N-1 (loud, 500 m) | Pass |
|---|---|---|---|---|---|---|---|
| S-029 | Depozit Nord 1 Oil Terminal | 16 | 98.3% | 100.0% | 100.0% | 100.0% | yes |
| S-030 | Grup Servicii Petroliere | 17 | 36.9% | 100.0% | 100.0% | 100.0% | yes |
| S-031 | Secția Platforma Port 3 Oil Terminal | 18 | 11.9% | 100.0% | 100.0% | 100.0% | yes |
| S-032 | fuel storage near 2 Mai | 11 | 12.1% | 100.0% | 100.0% | 100.0% | yes |
| S-033 | fuel storage near Constanța | 14 | 100.0% | 100.0% | 100.0% | 100.0% | yes |
| S-034 | fuel storage near Constanța | 14 | 100.0% | 100.0% | 100.0% | 100.0% | yes |
| S-035 | fuel storage near Constanța | 16 | 99.6% | 100.0% | 100.0% | 100.0% | yes |
| S-036 | fuel storage near Constanța | 17 | 30.2% | 100.0% | 100.0% | 100.0% | yes |
| S-037 | fuel storage near Constanța | 17 | 30.2% | 100.0% | 100.0% | 100.0% | yes |
| S-038 | fuel storage near Constanța | 17 | 30.6% | 100.0% | 100.0% | 100.0% | yes |
| S-039 | fuel storage near Constanța | 17 | 29.0% | 100.0% | 100.0% | 100.0% | yes |
| S-040 | fuel storage near Lazu | 16 | 58.8% | 100.0% | 100.0% | 100.0% | yes |
| S-041 | fuel storage near Lazu | 16 | 53.3% | 100.0% | 100.0% | 100.0% | yes |
| S-042 | fuel storage near Luminița | 16 | 23.3% | 100.0% | 100.0% | 100.0% | yes |
| S-043 | fuel storage near Sanatoriul Agigea | 17 | 22.0% | 100.0% | 100.0% | 100.0% | yes |
| S-084 | Damen Shipyards Mangalia | 10 | 35.3% | 100.0% | 100.0% | 100.0% | yes |
| S-086 | Marina Eforie | 18 | 7.0% | 100.0% | 100.0% | 100.0% | yes |
| S-090 | Portul Constanța | 17 | 22.0% | 100.0% | 100.0% | 100.0% | yes |
| S-091 | Portul Constanța Sud - Agigea | 18 | 0.0% | 100.0% | 100.0% | 100.0% | yes |
| S-095 | Portul Midia | 16 | 34.6% | 100.0% | 100.0% | 100.0% | yes |
| S-097 | Portul Tomis | 18 | 10.4% | 100.0% | 100.0% | 100.0% | yes |
| S-098 | Portul Tomis | 18 | 11.5% | 100.0% | 100.0% | 100.0% | yes |
| S-101 | Quay C | 10 | 18.0% | 100.0% | 100.0% | 100.0% | yes |
| S-107 | port near Mamaia | 15 | 56.4% | 100.0% | 100.0% | 100.0% | yes |
| S-108 | port near Mamaia | 15 | 44.9% | 100.0% | 100.0% | 100.0% | yes |
| S-110 | port near Sulina | 17 | 21.6% | 100.0% | 100.0% | 100.0% | yes |
| S-114 | Rompetrol Rafinare | 14 | 49.5% | 100.0% | 100.0% | 100.0% | yes |
| X-NEP | Neptun Deep production platform (approx., at the Pelican South field) | 36 | 0.0% | 100.0% | 100.0% | 100.0% | yes |
| X-ANA | Ana platform, Midia Gas Development (approx.) | 36 | 0.0% | 100.0% | 100.0% | 100.0% | yes |
| X-ANC | Constanța anchorage (approx.) | 26 | 0.0% | 100.0% | 100.0% | 100.0% | yes |
| X-P1 | PGSU 6 | 36 | 0.0% | 100.0% | 100.0% | 100.0% | yes |
| X-P2 | PGSU 7 | 36 | 0.0% | 100.0% | 100.0% | 100.0% | yes |
| X-P3 | PGSU 3 | 36 | 0.0% | 100.0% | 100.0% | 100.0% | yes |
| X-P4 | PGSU-4 | 36 | 0.0% | 100.0% | 100.0% | 100.0% | yes |
| X-P5 | PFSS-8 | 36 | 0.0% | 100.0% | 100.0% | 100.0% | yes |
| X-P6 | PFSS-U Fixed satelite platform | 36 | 0.0% | 100.0% | 100.0% | 100.0% | yes |

## Sea assets (decision 0070)

| Id | Name | Kind | Position | Source |
|---|---|---|---|---|
| X-NEP | Neptun Deep production platform (approx., at the Pelican South field) | platform | 44.034, 30.533 | Global Energy Monitor / Ports Directory, Pelican South field point |
| X-DOM | Domino subsea wells, Neptun Deep (approx.) | subsea | 43.881, 30.717 | Global Energy Monitor, Domino field point |
| X-ANA | Ana platform, Midia Gas Development (approx.) | platform | 44.0717, 29.9699 | Global Energy Monitor, Ana field point |
| X-ANC | Constanța anchorage (approx.) | anchorage | 44.1393, 28.7794 | MarineLink, CONSTANTA ANCH |
| X-P1 | PGSU 6 | platform | 44.5324, 29.46809 | OSM way/354237576 |
| X-P2 | PGSU 7 | platform | 44.54603, 29.44679 | OSM way/354237769 |
| X-P3 | PGSU 3 | platform | 44.52725, 29.54868 | OSM way/354237846 |
| X-P4 | PGSU-4 | platform | 44.53398, 29.54705 | OSM way/985361806 |
| X-P5 | PFSS-8 | platform | 44.60002, 29.35952 | OSM way/1071846201 |
| X-P6 | PFSS-U Fixed satelite platform | platform | 44.48107, 29.64534 | OSM way/1071846628 |

**36 of 36 sea-facing sites and assets pass.** Gerbera-class decoys and drone boats (underwater sound) are not modelled: no curve for them was measured at sea.

## Buoys

| Node | Mount | Lat | Lon | Offshore | Hears attacks on |
|---|---|---|---|---|---|
| SN-01 | platform | 44.034 | 30.533 | 120.6 km |  |
| SN-02 | platform | 44.0717 | 29.9699 | 94.9 km |  |
| SN-03 | platform | 44.5324 | 29.46809 | 31.3 km | PGSU 7, PGSU 3, PGSU-4, PFSS-8, PFSS-U Fixed satelite platform |
| SN-04 | platform | 44.54603 | 29.44679 | 29.2 km | PGSU 6, PGSU 3, PGSU-4, PFSS-8 |
| SN-05 | platform | 44.52725 | 29.54868 | 34.6 km | PGSU 6, PGSU 7, PFSS-U Fixed satelite platform |
| SN-06 | platform | 44.53398 | 29.54705 | 33.9 km | PGSU 6, PGSU 7, PFSS-U Fixed satelite platform |
| SN-07 | platform | 44.60002 | 29.35952 | 20.7 km | PGSU 6, PGSU 7 |
| SN-08 | platform | 44.48107 | 29.64534 | 42.6 km | PGSU 6, PGSU 3, PGSU-4 |
| SN-09 | moored_buoy | 44.14959 | 28.69092 | 2.7 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-10 | moored_buoy | 44.14059 | 28.69066 | 2.8 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-11 | moored_buoy | 44.15859 | 28.69118 | 2.6 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-12 | moored_buoy | 44.12277 | 28.67766 | 1.9 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-13 | moored_buoy | 44.17659 | 28.69169 | 2.4 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-14 | moored_buoy | 44.11377 | 28.6774 | 2.0 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-15 | moored_buoy | 44.09559 | 28.68938 | 3.2 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-16 | moored_buoy | 44.18559 | 28.69195 | 2.2 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-17 | moored_buoy | 44.22121 | 28.71801 | 3.6 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-18 | moored_buoy | 44.54869 | 29.50815 | 31.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 ... |
| SN-19 | moored_buoy | 44.11226 | 28.77733 | 10.0 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-20 | moored_buoy | 44.06878 | 28.67613 | 2.4 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-21 | moored_buoy | 44.22158 | 28.69298 | 1.6 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-22 | moored_buoy | 44.51299 | 29.49404 | 34.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 ... |
| SN-23 | moored_buoy | 44.1764 | 28.7042 | 3.4 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-24 | moored_buoy | 44.56695 | 29.49635 | 28.8 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 ... |
| SN-25 | moored_buoy | 44.5664 | 29.52151 | 29.8 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 ... |
| SN-26 | moored_buoy | 44.25739 | 28.70654 | 2.0 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-27 | moored_buoy | 44.32039 | 28.70836 | 1.0 km | fuel storage near Luminița, Portul Midia, port near Mamaia, port near Mamaia, Rompetrol Rafinare |
| SN-28 | moored_buoy | 44.32939 | 28.70862 | 0.9 km | fuel storage near Luminița, Portul Midia, port near Mamaia, port near Mamaia, Rompetrol Rafinare |
| SN-29 | moored_buoy | 44.50427 | 29.48109 | 34.5 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 ... |
| SN-30 | moored_buoy | 44.30239 | 28.70784 | 1.3 km | fuel storage near Constanța, fuel storage near Luminița, Portul Midia, Portul Tomis, Portul Tomis ... |
| SN-31 | moored_buoy | 44.49527 | 29.48071 | 35.4 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 ... |
| SN-32 | moored_buoy | 44.05978 | 28.67588 | 2.5 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-33 | moored_buoy | 44.55628 | 29.57144 | 32.5 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-34 | moored_buoy | 43.7995 | 28.61886 | 2.3 km | fuel storage near 2 Mai, Damen Shipyards Mangalia, Quay C |
| SN-35 | moored_buoy | 43.8175 | 28.61935 | 2.0 km | fuel storage near 2 Mai, Damen Shipyards Mangalia, Quay C |
| SN-36 | moored_buoy | 44.06841 | 28.7011 | 4.4 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-37 | moored_buoy | 44.50289 | 29.54393 | 36.9 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-38 | moored_buoy | 43.79932 | 28.63129 | 3.3 km | fuel storage near 2 Mai, Damen Shipyards Mangalia, Quay C |
| SN-39 | moored_buoy | 44.51408 | 29.44376 | 32.2 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-40 | moored_buoy | 44.52873 | 29.59539 | 36.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-41 | moored_buoy | 44.56777 | 29.4586 | 27.4 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-42 | moored_buoy | 44.14767 | 28.8159 | 12.7 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-43 | moored_buoy | 44.26601 | 28.73184 | 3.9 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-44 | moored_buoy | 44.53287 | 29.40679 | 29.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-45 | moored_buoy | 44.49389 | 29.54354 | 37.8 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-46 | moored_buoy | 44.54672 | 29.59619 | 34.4 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-47 | moored_buoy | 44.52361 | 29.41899 | 30.4 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-48 | moored_buoy | 44.03278 | 28.67512 | 2.8 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-49 | moored_buoy | 44.3382 | 28.72142 | 1.6 km | fuel storage near Luminița, Portul Midia, port near Mamaia, port near Mamaia, Rompetrol Rafinare |
| SN-50 | moored_buoy | 44.60265 | 29.51048 | 25.8 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-51 | moored_buoy | 44.54186 | 29.40716 | 28.2 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-52 | moored_buoy | 43.79032 | 28.63104 | 3.4 km | fuel storage near 2 Mai, Damen Shipyards Mangalia, Quay C |
| SN-53 | moored_buoy | 44.09427 | 28.77679 | 10.2 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-54 | moored_buoy | 44.47506 | 29.58044 | 41.0 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-55 | moored_buoy | 44.52003 | 29.58242 | 36.5 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-56 | moored_buoy | 44.55657 | 29.55886 | 32.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-57 | moored_buoy | 44.46521 | 29.61772 | 43.2 km | PGSU 6, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-58 | moored_buoy | 44.56804 | 29.44602 | 26.9 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-59 | moored_buoy | 44.16606 | 28.79145 | 10.4 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-60 | moored_buoy | 43.81768 | 28.60692 | 1.0 km | fuel storage near 2 Mai, Damen Shipyards Mangalia, Quay C |
| SN-61 | moored_buoy | 44.23977 | 28.68098 | 0.4 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-62 | moored_buoy | 44.5093 | 29.65743 | 40.2 km | PGSU 6, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-63 | moored_buoy | 44.56499 | 29.58441 | 32.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-64 | moored_buoy | 44.57704 | 29.4464 | 26.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-65 | moored_buoy | 44.45057 | 29.46624 | 39.4 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-66 | moored_buoy | 44.45621 | 29.61731 | 44.1 km | PGSU 6, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-67 | moored_buoy | 44.51434 | 29.43119 | 31.8 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-68 | moored_buoy | 44.08659 | 28.68913 | 3.3 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-69 | moored_buoy | 44.49417 | 29.53097 | 37.3 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-70 | moored_buoy | 44.57016 | 29.34536 | 23.2 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-71 | moored_buoy | 44.56116 | 29.34499 | 24.1 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-72 | moored_buoy | 44.61408 | 29.39754 | 20.7 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-73 | moored_buoy | 44.62438 | 29.33493 | 17.4 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-74 | moored_buoy | 44.34719 | 28.72169 | 1.2 km | fuel storage near Luminița, Portul Midia, port near Mamaia, Rompetrol Rafinare |
| SN-75 | moored_buoy | 44.54586 | 29.63392 | 35.8 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-76 | moored_buoy | 44.58383 | 29.54746 | 29.0 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 ... |
| SN-77 | moored_buoy | 44.60665 | 29.32162 | 18.7 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-78 | moored_buoy | 44.45505 | 29.66754 | 46.0 km | PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-79 | moored_buoy | 44.03296 | 28.66264 | 1.8 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-80 | moored_buoy | 44.12087 | 28.80258 | 11.9 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-81 | moored_buoy | 44.58866 | 29.32091 | 20.5 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-82 | moored_buoy | 43.8265 | 28.61959 | 1.9 km | fuel storage near 2 Mai, Damen Shipyards Mangalia, Quay C |
| SN-83 | moored_buoy | 44.16587 | 28.80396 | 11.4 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-84 | moored_buoy | 44.22083 | 28.74304 | 5.6 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-85 | moored_buoy | 44.35619 | 28.72195 | 0.9 km | fuel storage near Luminița, Portul Midia, port near Mamaia, Rompetrol Rafinare |
| SN-86 | moored_buoy | 44.47274 | 29.68092 | 44.7 km | PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-87 | moored_buoy | 44.15687 | 28.80368 | 11.6 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-88 | moored_buoy | 44.6236 | 29.37272 | 18.8 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-89 | moored_buoy | 44.62334 | 29.38531 | 19.3 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-90 | moored_buoy | 44.04196 | 28.66289 | 1.7 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-91 | moored_buoy | 44.00918 | 30.50817 | 121.7 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-92 | moored_buoy | 44.00879 | 30.52063 | 122.3 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-93 | moored_buoy | 44.00841 | 30.53308 | 122.9 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-94 | moored_buoy | 44.00802 | 30.54553 | 123.5 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-95 | moored_buoy | 44.01854 | 30.49625 | 120.3 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-96 | moored_buoy | 44.04301 | 29.94852 | 97.0 km | Ana platform, Midia Gas Development (approx.) |
| SN-97 | moored_buoy | 44.04236 | 29.97345 | 98.0 km | Ana platform, Midia Gas Development (approx.) |
| SN-98 | moored_buoy | 44.04204 | 29.98591 | 98.4 km | Ana platform, Midia Gas Development (approx.) |
| SN-99 | moored_buoy | 44.02753 | 30.49678 | 119.5 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-100 | moored_buoy | 44.05103 | 29.98637 | 97.5 km | Ana platform, Midia Gas Development (approx.) |
| SN-101 | moored_buoy | 44.03652 | 30.49731 | 118.7 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-102 | moored_buoy | 44.0342 | 30.57205 | 122.5 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-103 | moored_buoy | 44.05969 | 29.99929 | 97.1 km | Ana platform, Midia Gas Development (approx.) |
| SN-104 | moored_buoy | 44.0455 | 30.49784 | 117.9 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-105 | moored_buoy | 44.07063 | 29.92492 | 93.4 km | Ana platform, Midia Gas Development (approx.) |
| SN-106 | moored_buoy | 44.06836 | 30.01221 | 96.7 km | Ana platform, Midia Gas Development (approx.) |
| SN-107 | moored_buoy | 44.05256 | 30.56067 | 120.3 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-108 | moored_buoy | 44.07735 | 30.01267 | 95.8 km | Ana platform, Midia Gas Development (approx.) |
| SN-109 | moored_buoy | 44.06271 | 30.52382 | 117.6 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-110 | moored_buoy | 44.06233 | 30.53629 | 118.3 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-111 | moored_buoy | 44.08829 | 29.93828 | 92.1 km | Ana platform, Midia Gas Development (approx.) |
| SN-112 | moored_buoy | 44.08667 | 30.00065 | 94.5 km | Ana platform, Midia Gas Development (approx.) |
| SN-113 | moored_buoy | 44.09728 | 29.93872 | 91.2 km | Ana platform, Midia Gas Development (approx.) |
| SN-114 | moored_buoy | 44.09696 | 29.9512 | 91.7 km | Ana platform, Midia Gas Development (approx.) |
| SN-115 | moored_buoy | 44.09631 | 29.97615 | 92.7 km | Ana platform, Midia Gas Development (approx.) |
| SN-116 | moored_buoy | 44.09599 | 29.98863 | 93.1 km | Ana platform, Midia Gas Development (approx.) |
| SN-117 | moored_buoy | 44.12967 | 28.81535 | 12.8 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-118 | moored_buoy | 44.45592 | 29.62987 | 44.6 km | PGSU 6, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-119 | moored_buoy | 44.45534 | 29.65498 | 45.5 km | PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-120 | moored_buoy | 44.46375 | 29.68051 | 45.6 km | PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-121 | moored_buoy | 44.48174 | 29.68133 | 43.8 km | PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-122 | moored_buoy | 44.49073 | 29.68174 | 43.0 km | PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-123 | moored_buoy | 44.53418 | 29.34391 | 26.7 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-124 | moored_buoy | 44.59766 | 29.32126 | 19.6 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-125 | moored_buoy | 44.62413 | 29.34753 | 17.9 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-126 | moored_buoy | 44.62908 | 29.53683 | 24.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-127 | moored_buoy | 44.01662 | 30.55852 | 123.4 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-128 | moored_buoy | 44.02522 | 30.57151 | 123.3 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-129 | moored_buoy | 44.05232 | 29.9365 | 95.7 km | Ana platform, Midia Gas Development (approx.) |
| SN-130 | moored_buoy | 44.06132 | 29.93694 | 94.8 km | Ana platform, Midia Gas Development (approx.) |
| SN-131 | moored_buoy | 44.04319 | 30.57259 | 121.7 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-132 | moored_buoy | 44.05411 | 30.51083 | 117.8 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-133 | moored_buoy | 44.06194 | 30.54875 | 118.9 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-134 | moored_buoy | 44.12067 | 28.81508 | 12.9 km | Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-135 | moored_buoy | 44.50508 | 29.44338 | 33.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-136 | moored_buoy | 44.50002 | 29.66959 | 41.6 km | PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-137 | moored_buoy | 44.05827 | 28.77571 | 10.5 km | Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-138 | moored_buoy | 44.25758 | 28.69401 | 1.1 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-139 | moored_buoy | 44.51829 | 29.65784 | 39.4 km | PGSU 6, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-140 | moored_buoy | 44.57967 | 29.32055 | 21.4 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-141 | moored_buoy | 44.62387 | 29.36012 | 18.4 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-142 | moored_buoy | 45.13787 | 29.72464 | 0.3 km | port near Sulina |
| SN-143 | moored_buoy | 45.14655 | 29.73778 | 1.0 km | port near Sulina |
| SN-144 | moored_buoy | 45.12887 | 29.72422 | 0.6 km | port near Sulina |
| SN-145 | moored_buoy | 44.61565 | 29.32198 | 17.8 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-146 | moored_buoy | 45.16454 | 29.73864 | 0.7 km | port near Sulina |
| SN-147 | moored_buoy | 44.07994 | 29.91289 | 92.1 km | Ana platform, Midia Gas Development (approx.) |
| SN-148 | moored_buoy | 44.44664 | 29.64202 | 46.0 km | PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-149 | moored_buoy | 45.1022 | 29.71023 | 0.4 km | port near Sulina |
| SN-150 | moored_buoy | 45.17353 | 29.73907 | 0.7 km | port near Sulina |
| SN-151 | moored_buoy | 45.18252 | 29.7395 | 0.8 km | port near Sulina |
| SN-152 | moored_buoy | 44.1053 | 29.97661 | 91.8 km | Ana platform, Midia Gas Development (approx.) |
| SN-153 | moored_buoy | 44.13867 | 28.81563 | 12.7 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-154 | moored_buoy | 44.61435 | 29.38495 | 20.2 km | PGSU 6, PGSU 7, PGSU-4, PFSS-8 |
| SN-155 | moored_buoy | 44.00763 | 30.55798 | 124.2 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-156 | moored_buoy | 44.03402 | 29.94807 | 97.9 km | Ana platform, Midia Gas Development (approx.) |
| SN-157 | moored_buoy | 44.05449 | 30.49837 | 117.1 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-158 | moored_buoy | 44.30201 | 28.7329 | 3.3 km | fuel storage near Luminița, Portul Midia, Portul Tomis, Portul Tomis, port near Mamaia ... |
| SN-159 | moored_buoy | 43.76167 | 28.74207 | 12.7 km | fuel storage near 2 Mai, Damen Shipyards Mangalia, Quay C |
| SN-160 | moored_buoy | 44.03241 | 28.70007 | 4.8 km | Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-161 | moored_buoy | 45.11089 | 29.72336 | 1.1 km | port near Sulina |
| SN-162 | moored_buoy | 44.07548 | 28.82618 | 14.3 km | Secția Platforma Port 3 Oil Terminal, fuel storage near Sanatoriul Agigea, Marina Eforie, Portul Constanța Sud - Agigea, Constanța anchorage (approx.) |
| SN-163 | moored_buoy | 44.08634 | 30.01312 | 95.0 km | Ana platform, Midia Gas Development (approx.) |
| SN-164 | moored_buoy | 44.18425 | 28.77949 | 9.2 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-165 | moored_buoy | 44.36519 | 28.72221 | 0.5 km | fuel storage near Luminița, Portul Midia, Rompetrol Rafinare |
| SN-166 | moored_buoy | 44.49942 | 29.69472 | 42.5 km | PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-167 | moored_buoy | 45.2005 | 29.74037 | 0.8 km | port near Sulina |
| SN-168 | moored_buoy | 44.04358 | 30.56013 | 121.1 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-169 | moored_buoy | 44.46883 | 29.45444 | 37.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-170 | moored_buoy | 44.49715 | 29.39274 | 32.1 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-171 | moored_buoy | 44.55456 | 29.6469 | 35.4 km | PGSU 6, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-172 | moored_buoy | 45.06654 | 29.69585 | 0.4 km | port near Sulina |
| SN-173 | moored_buoy | 43.94314 | 28.64768 | 2.1 km | Marina Eforie |
| SN-174 | moored_buoy | 44.05937 | 30.01176 | 97.6 km | Ana platform, Midia Gas Development (approx.) |
| SN-175 | moored_buoy | 44.58576 | 29.45936 | 25.7 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-176 | moored_buoy | 44.20245 | 28.76753 | 7.9 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-177 | moored_buoy | 44.58467 | 29.5097 | 27.5 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-178 | moored_buoy | 43.93432 | 28.63497 | 1.2 km | fuel storage near 2 Mai, Damen Shipyards Mangalia, Marina Eforie |
| SN-179 | moored_buoy | 44.01623 | 30.57097 | 124.0 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-180 | moored_buoy | 44.50946 | 29.22969 | 25.1 km | PFSS-8 |
| SN-181 | moored_buoy | 44.61539 | 29.33457 | 18.3 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-182 | moored_buoy | 45.08422 | 29.70938 | 0.9 km | port near Sulina |
| SN-183 | moored_buoy | 45.14625 | 29.75048 | 2.0 km | port near Sulina |
| SN-184 | moored_buoy | 45.20949 | 29.7408 | 0.8 km | port near Sulina |
| SN-185 | moored_buoy | 43.74423 | 28.70431 | 9.9 km | Damen Shipyards Mangalia, Quay C |
| SN-186 | moored_buoy | 43.8085 | 28.6191 | 2.2 km | fuel storage near 2 Mai, Damen Shipyards Mangalia, Quay C |
| SN-187 | moored_buoy | 44.01327 | 28.77437 | 10.9 km | fuel storage near Sanatoriul Agigea, Marina Eforie, Portul Constanța Sud - Agigea, Constanța anchorage (approx.) |
| SN-188 | moored_buoy | 44.05334 | 30.53575 | 119.0 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-189 | moored_buoy | 44.09664 | 29.96368 | 92.2 km | Ana platform, Midia Gas Development (approx.) |
| SN-190 | moored_buoy | 44.13847 | 28.82812 | 13.7 km | Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-191 | moored_buoy | 44.41378 | 29.50238 | 44.3 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-192 | moored_buoy | 43.94296 | 28.66013 | 3.1 km | Marina Eforie |
| SN-193 | moored_buoy | 43.99082 | 30.51956 | 123.9 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-194 | moored_buoy | 44.04333 | 29.93605 | 96.5 km | Ana platform, Midia Gas Development (approx.) |
| SN-195 | moored_buoy | 44.02829 | 30.47187 | 118.3 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-196 | moored_buoy | 44.09522 | 28.71436 | 5.2 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-197 | moored_buoy | 44.05295 | 30.54821 | 119.7 km | Neptun Deep production platform (approx., at the Pelican South field) |
| SN-198 | moored_buoy | 44.22177 | 28.68047 | 0.7 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-199 | moored_buoy | 44.31082 | 28.7457 | 4.1 km | fuel storage near Luminița, Portul Midia, port near Mamaia, port near Mamaia, Rompetrol Rafinare |
| SN-200 | moored_buoy | 44.39355 | 29.60196 | 49.8 km | PGSU 3, PFSS-U Fixed satelite platform |
| SN-201 | moored_buoy | 44.41514 | 29.43963 | 42.0 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4 |
| SN-202 | moored_buoy | 44.44547 | 29.69224 | 47.8 km | PGSU 3, PGSU-4, PFSS-U Fixed satelite platform |
| SN-203 | moored_buoy | 44.63286 | 29.36049 | 17.5 km | PGSU 6, PGSU 7, PFSS-8 |
| SN-204 | moored_buoy | 43.80832 | 28.63153 | 3.2 km | fuel storage near 2 Mai, Damen Shipyards Mangalia, Quay C |
| SN-205 | moored_buoy | 44.02109 | 28.84947 | 16.8 km | Constanța anchorage (approx.) |
| SN-206 | moored_buoy | 43.99376 | 30.1082 | 107.5 km | Ana platform, Midia Gas Development (approx.) |
| SN-207 | moored_buoy | 44.06507 | 29.7873 | 89.1 km | Ana platform, Midia Gas Development (approx.) |
| SN-208 | moored_buoy | 44.14787 | 28.80341 | 11.7 km | Depozit Nord 1 Oil Terminal, Grup Servicii Petroliere, Secția Platforma Port 3 Oil Terminal, fuel storage near Constanța, fuel storage near Constanța ... |
| SN-209 | moored_buoy | 44.383 | 28.73529 | 0.6 km | fuel storage near Luminița, Portul Midia, Rompetrol Rafinare |
| SN-210 | moored_buoy | 44.39326 | 29.6145 | 50.3 km | PGSU 3, PFSS-U Fixed satelite platform |
| SN-211 | moored_buoy | 44.46143 | 29.37871 | 35.2 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-212 | moored_buoy | 44.46117 | 29.39127 | 35.6 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-213 | moored_buoy | 44.55878 | 29.45822 | 28.3 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 |
| SN-214 | moored_buoy | 44.55685 | 29.54628 | 31.6 km | PGSU 6, PGSU 7, PGSU 3, PGSU-4, PFSS-8 ... |
| SN-215 | moored_buoy | 45.02187 | 29.68105 | 0.7 km | port near Sulina |
| SN-216 | subsea_template | 43.881 | 30.717 | 143.1 km | Domino subsea wells, Neptun Deep (approx.) |
