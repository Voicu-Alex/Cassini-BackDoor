#!/bin/sh
# Copies the data files this console reads from the main repository into public/data.
# Usage: scripts/sync-data.sh [path to the Cassini repository]
set -e
SRC="${1:-../Cassini-Hackathon}"
DST="$(dirname "$0")/../public/data"
cp "$SRC/tracker/out/replay/replay.json" "$SRC/tracker/out/replay/replay_sea.json" "$DST/"
cp "$SRC/module_a/out/sites.geojson" "$SRC/module_a/out/spillover.geojson" \
  "$SRC/module_a/out/zones_of_interest.geojson" "$SRC/module_a/out/nodes_plan.geojson" \
  "$SRC/module_a/out/nodes_map.json" "$SRC/module_a/out/why.json" \
  "$SRC/module_a/out/sea_nodes.geojson" "$DST/"
for f in next_week_watchlist.csv h3_hotspots.csv sar_vessel_scan.csv; do
  cp "$SRC/Machine Learning/data/outputs/$f" "$DST/"
done
ls -l "$DST"
