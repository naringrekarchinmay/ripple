"""Assemble every dashboard data file from pipeline outputs."""
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("future.infer_string", False)
ROOT = Path(__file__).resolve().parent.parent
RAW, PROC, WEB = ROOT / "data/raw", ROOT / "data/processed", ROOT / "data/web"

from calibrate import main as calibrate  # noqa: E402
from impact import Engine, ALIAS, DELAY, KNOCK_ON, NO_LOC_SHARE  # noqa: E402

CAUSE_LABEL = {
    "signals": "Signals & switches", "train_mechanical": "Train mechanical", "brakes_activated": "Brakes activated",
    "police": "Police activity", "medical": "Sick or injured rider", "person_on_track": "Person on tracks",
    "fire_smoke_debris": "Fire, smoke & debris", "track": "Track work & defects", "power": "Power", "crew": "Crew shortage",
    "weather": "Weather", "congestion": "Crowding & events", "other": "Other",
}


def dump(name, obj):
    (WEB / name).write_text(json.dumps(obj, separators=(",", ":"), default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    print(f"  {name}: {(WEB / name).stat().st_size // 1024} KB")


def r0(x):
    return int(round(float(x)))


def main():
    cal, frame = calibrate(write=False)
    K = 1.0  # raw estimates; the fitted slope is reported, not applied
    u = pd.read_parquet(PROC / "event_impacts_raw.parquet")
    u["rider_hours"] = u.rider_hours_raw * K
    u["year"] = u.start.dt.year
    u.to_parquet(PROC / "event_impacts.parquet")
    stops = pd.read_csv(RAW / "gtfs/stops.txt")
    stops = stops[stops.location_type == 1].set_index("stop_id")
    sname = stops.stop_name.to_dict()
    sll = {k: (round(v.stop_lon, 5), round(v.stop_lat, 5)) for k, v in stops.iterrows()}
    stations = pd.read_parquet(RAW / "stations.parquet")
    cx_of = dict(zip(stations.gtfs_stop_id, stations.complex_id.astype(str)))
    cxw = pd.read_parquet(PROC / "complexes_web.parquet").set_index("id")

    last = u.start.max()
    ytd_end = pd.Timestamp(year=last.year, month=last.month, day=1) + pd.offsets.MonthEnd(0)
    cur = u[u.year == last.year]
    prev = u[(u.year == last.year - 1) & (u.start.dt.dayofyear <= last.dayofyear)]
    top_share = cur.rider_hours.sort_values(ascending=False)
    n10 = max(1, len(top_share) // 10)
    n1 = max(1, len(top_share) // 100)

    # ---------- summary ----------
    def cause_table(df):
        g = df.groupby("cause").agg(n=("event_id", "size"), rh=("rider_hours", "sum"), dur=("dur_used", "median"),
                                    riders=("riders_line", "sum"))
        g["share_n"] = g.n / g.n.sum(); g["share_rh"] = g.rh / g.rh.sum(); g["rh_per"] = g.rh / g.n
        g = g.sort_values("rh", ascending=False)
        return [{"cause": c, "label": CAUSE_LABEL.get(c, c), "n": r0(r.n), "rh": r0(r.rh), "share_n": round(r.share_n, 4),
                 "share_rh": round(r.share_rh, 4), "rh_per": r0(r.rh_per), "dur": round(float(r.dur), 1)} for c, r in g.iterrows()]

    yearly = u.groupby("year").agg(n=("event_id", "size"), rh=("rider_hours", "sum")).reset_index()
    monthly = u.assign(m=u.start.dt.to_period("M").astype(str)).groupby(["m", "cause"]).rider_hours.sum().unstack(fill_value=0)
    monthly = monthly[monthly.index >= "2022-01"]

    # line ranking (rider-hours attributed per route), normalised by line riders
    E = Engine()
    rows = []
    for r in cur.itertuples():
        for k, v in json.loads(r.by_route).items():
            rows.append((k, v * K))
    lr = pd.DataFrame(rows, columns=["route", "rh"]).groupby("route").rh.sum()
    route_daily = {}
    for (route, d), k in E.route_keys.items():
        route_daily[route] = route_daily.get(route, 0) + float(np.asarray(E.U[k]).ravel()[:24].sum())
    lines = [{"route": k, "rh": r0(v), "daily_riders": r0(route_daily.get(k, 0)),
              "rh_per_1k_daily": round(v / max(route_daily.get(k, 1), 1) * 1000, 1),
              "n": int(cur.loc_routes.str.split().map(lambda l, k=k: k in [ALIAS.get(x, x) for x in l]).sum())}
             for k, v in lr.sort_values(ascending=False).items() if k in route_daily]

    # hour x weekday heat (current year)
    hm = cur.assign(h=cur.start.dt.hour, dw=cur.start.dt.dayofweek).groupby(["dw", "h"]).rider_hours.sum()
    heat = [[r0(hm.get((dw, h), 0)) for h in range(24)] for dw in range(7)]
    heat_n = cur.assign(h=cur.start.dt.hour, dw=cur.start.dt.dayofweek).groupby(["dw", "h"]).size()
    heat_count = [[int(heat_n.get((dw, h), 0)) for h in range(24)] for dw in range(7)]

    # station ranking (complex where the incident was located), current year
    cur_loc = cur[cur.stop1.notna()].copy()
    cur_loc["cx"] = cur_loc.stop1.map(cx_of)
    st = cur_loc.groupby("cx").agg(rh=("rider_hours", "sum"), n=("event_id", "size")).sort_values("rh", ascending=False)
    top_causes = cur_loc.groupby(["cx", "cause"]).rider_hours.sum().reset_index().sort_values("rider_hours", ascending=False).drop_duplicates("cx").set_index("cx").cause
    stations_rank = [{"id": c, "name": cxw.loc[c, "name"] if c in cxw.index else c, "routes": cxw.loc[c, "routes"] if c in cxw.index else "",
                      "lon": float(cxw.loc[c, "lon"]) if c in cxw.index else None, "lat": float(cxw.loc[c, "lat"]) if c in cxw.index else None,
                      "rh": r0(r.rh), "n": int(r.n), "top_cause": top_causes.get(c)} for c, r in st.head(40).iterrows()]

    # ---------- segment heat for the map (current year, by hour of day) ----------
    seg = defaultdict(lambda: np.zeros(24))
    route_seq = {}
    for (route, d), es in E.adj.items():
        route_seq[(route, d)] = es
    for r in cur.itertuples():
        h = r.start.hour
        for route, v in json.loads(r.by_route).items():
            es = route_seq.get((route, 0), set()) | {(b, a) for a, b in route_seq.get((route, 1), set())}
            if not es:
                continue
            if r.stop1 and r.loc_type in ("at", "between", "segment"):
                near = {r.stop1} | ({r.stop2} if r.stop2 else set())
                if r.stop2:
                    near |= set(E.segment_stops(route, 0, r.stop1, r.stop2))
                # expand two stops each way
                for _ in range(2):
                    near |= {b for a, b in es if a in near} | {a for a, b in es if b in near}
                hit = [(a, b) for a, b in es if a in near and b in near]
            else:
                hit = list(es)
            if not hit:
                continue
            share = v * K / len(hit)
            for a, b in hit:
                seg[(route,) + tuple(sorted((a, b)))][h] += share
    segments = []
    for (route, a, b), arr in seg.items():
        if a in sll and b in sll and arr.sum() > 0:
            segments.append({"r": route, "p": [sll[a], sll[b]], "h": [r0(x) for x in arr], "t": r0(arr.sum())})
    segments.sort(key=lambda s: -s["t"])

    summary = {
        "as_of": f"{last:%Y-%m-%d}", "year": int(last.year), "calibration_k": round(K, 3),
        "kpi": {
            "rh_ytd": r0(cur.rider_hours.sum()), "rh_prev_ytd": r0(prev.rider_hours.sum()),
            "n_ytd": int(len(cur)), "n_prev_ytd": int(len(prev)),
            "riders_ytd": r0(cur.riders_line.sum()), "riders_prev_ytd": r0(prev.riders_line.sum()),
            "top10_share": round(float(top_share.head(n10).sum() / top_share.sum()), 3),
            "top1_share": round(float(top_share.head(n1).sum() / top_share.sum()), 3),
            "median_rh": r0(cur.rider_hours.median()),
            "through_month": f"{last:%B %Y}", "through_date": f"{last:%b %-d, %Y}",
        },
        "causes": cause_table(cur), "causes_all": cause_table(u[u.year >= 2023]),
        "yearly": [{"year": int(r.year), "n": int(r.n), "rh": r0(r.rh)} for r in yearly.itertuples()],
        "monthly": {"months": monthly.index.tolist(), "causes": {c: [r0(x) for x in monthly[c]] for c in monthly.columns}},
        "lines": lines, "heat": heat, "heat_count": heat_count, "stations": stations_rank,
        "planned_excluded": int((~pd.read_parquet(PROC / "event_classes.parquet").event_id.isin(u.event_id)).sum()),
        "events_total": int(len(u)),
    }
    dump("summary.json", summary)
    dump("segments.json", segments)
    return E, u, K, sname, sll, cx_of, cxw


if __name__ == "__main__":
    main()
