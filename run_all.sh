#!/usr/bin/env bash
# Rebuild Ripple end to end: download MTA open data, label/classify alerts, route riders, train models, write dashboard data.
# Alert labels (data/labels/labels_*.jsonl) come from Claude and are reused if present.
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || { uv venv -q .venv --python 3.12 && uv pip install -q --python .venv duckdb pandas pyarrow numpy lightgbm scikit-learn networkx requests tqdm shapely scipy rapidfuzz; }
source .venv/bin/activate
cd pipeline
python fetch_ref.py                 # alerts, stations, paths, incident metrics, geometry
python fetch_bulk.py od             # O-D flows, October 2025
python fetch_bulk.py hourly         # station-hour ridership 2023-2026
python -c "from soda import fetch_all; fetch_all('sayj-mze2', {}, name='daily_ridership', order=':id')"
python events.py                    # one row per disruption event
python network.py                   # GTFS graph + all-pairs shortest paths
python web_geo.py                   # basemap, route lines, stations
python classify.py                  # cause/severity classifier distilled from Claude labels
python locate_all.py                # station + direction for every event
python duration.py                  # ML: duration from first alert (time-based backtest)
python impact.py                    # rider-impact engine
python sensitivity.py               # does the ranking survive other assumptions?
python forecast.py                  # ML: expected station ridership + anomalies
python build_web2.py                # dashboard data files (calls build_web + calibrate)
python brief.py                     # build-time brief
cd ..
cp -f data/web/*.json dashboard/data/
echo "Done. Serve with: python3 tools/serve.py 8765  (then open http://127.0.0.1:8765)"
