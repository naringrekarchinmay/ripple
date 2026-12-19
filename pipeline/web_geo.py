"""Static geometry for the dashboard: basemap, route lines, stations, segment geometry."""
import json
from pathlib import Path

import pandas as pd
from shapely.geometry import LineString, shape, mapping

ROOT = Path(__file__).resolve().parent.parent
RAW, PROC, WEB = ROOT / "data/raw", ROOT / "data/processed", ROOT / "data/web"
WEB.mkdir(parents=True, exist_ok=True)


def rnd(geom, nd=5):
    def r(c):
        if isinstance(c[0], (float, int)):
            return [round(c[0], nd), round(c[1], nd)]
        return [r(x) for x in c]
    g = mapping(geom)
    return {"type": g["type"], "coordinates": r(g["coordinates"])}


def basemap():
    gj = json.loads((RAW / "boroughs.geojson").read_text())
    feats = []
    for f in gj["features"]:
        g = shape(f["geometry"]).simplify(0.00025, preserve_topology=True)
        feats.append({"type": "Feature", "properties": {"name": f["properties"]["boroname"]}, "geometry": rnd(g)})
    (WEB / "basemap.json").write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))


def routes():
    r = pd.read_csv(RAW / "gtfs/routes.txt")
    color = {row.route_id: "#" + str(row.route_color if isinstance(row.route_color, str) else "808183") for row in r.itertuples()}
    trips = pd.read_csv(RAW / "gtfs/trips.txt")
    trips = trips[trips.service_id == "Weekday"]
    shapes = pd.read_csv(RAW / "gtfs/shapes.txt")
    n = shapes.groupby("shape_id").size()
    out = []
    for rid, g in trips.groupby("route_id"):
        if rid in ("6X", "7X", "FX"):
            continue
        # most common shapes in direction 0, keep the longest of the top 3 to cover branches
        top = g[g.direction_id == 0].shape_id.value_counts().index[:4]
        seen = []
        for sid in top:
            pts = shapes[shapes.shape_id == sid].sort_values("shape_pt_sequence")[["shape_pt_lon", "shape_pt_lat"]].values
            if len(pts) < 2:
                continue
            ls = LineString(pts).simplify(0.00008)
            if any(ls.hausdorff_distance(s) < 0.002 for s in seen):
                continue
            seen.append(ls)
            out.append({"route": rid, "color": color.get(rid, "#808183"), "path": rnd(ls)["coordinates"]})
    (WEB / "routes.json").write_text(json.dumps(out, separators=(",", ":")))
    return color


def stations():
    s = pd.read_parquet(RAW / "stations.parquet")
    s["lat"], s["lon"] = s.gtfs_latitude.astype(float), s.gtfs_longitude.astype(float)
    g = s.groupby("complex_id")
    cx = pd.DataFrame({
        "name": g.stop_name.agg(lambda x: max(x, key=len) if len(set(x)) == 1 else " / ".join(sorted(set(x)))[:60]),
        "lat": g.lat.mean().round(5), "lon": g.lon.mean().round(5),
        "routes": g.daytime_routes.agg(lambda x: " ".join(sorted({r for v in x for r in str(v).split()}))),
        "borough": g.borough.first(),
        "stops": g.gtfs_stop_id.agg(list),
    }).reset_index().rename(columns={"complex_id": "id"})
    cx.to_parquet(PROC / "complexes_web.parquet")
    (WEB / "stations.json").write_text(cx.drop(columns="stops").to_json(orient="records"))
    return cx


if __name__ == "__main__":
    basemap(); routes(); stations()
    for f in WEB.glob("*.json"):
        print(f.name, f.stat().st_size // 1024, "KB")
