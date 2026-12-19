"""Fetch reference + event datasets (small/medium)."""
import json

from soda import RAW, S, fetch_all

JOBS = [
    ("39hk-dx4f", {}, "stations"),
    ("4ta5-wz5s", {}, "complexes"),
    ("tdmq-asac", {}, "paths"),
    ("7kct-peq7", {"$where": "agency='NYCT Subway'"}, "alerts"),
    ("ereg-mcvp", {}, "major_incidents"),
    ("9zbp-wz3y", {}, "trains_delayed"),
    ("g937-7k7c", {}, "delay_incidents"),
    ("r7qk-6tcy", {}, "journey_metrics"),
    ("f6rf-2a3t", {}, "terminal_otp"),
    ("nh7m-at3e", {"$where": "agency='NYCT Subway' OR agency='New York City Transit'"}, "feedback"),
]

for ds, params, name in JOBS:
    try:
        df = fetch_all(ds, params, name=name, order=":id")
        print(name, df.shape)
    except Exception as e:
        print("FAILED", name, e)

# geometry layers as GeoJSON
for ds, name in [("s692-irgq", "service_lines"), ("39hk-dx4f", "stations_geo")]:
    out = RAW / f"{name}.geojson"
    if not out.exists():
        r = S.get(f"https://data.ny.gov/resource/{ds}.geojson", params={"$limit": 50000}, timeout=600)
        out.write_text(r.text)
        print(name, len(json.loads(r.text)["features"]), "features")
