"""Rider-impact engine: who was on the broken part of the network, for how long.

flows  F[pair, t*24+h]   riders per day-hour (Oct 2025 O-D estimates), t in {weekday, saturday, sunday}
usage  sparse matrices pair -> (route,dir) and pair -> (route,dir,stop) from routed shortest paths
event  riders on the line-direction during the event window, split into riders whose trip passes the
       incident location ("direct") and the rest of the line ("knock-on"), times delay per rider.
"""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import pickle

import numpy as np
import pandas as pd
import scipy.sparse as sp

pd.set_option("future.infer_string", False)
ROOT = Path(__file__).resolve().parent.parent
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
DAYTYPES = ["weekday", "saturday", "sunday"]
ALIAS = {"6X": "6", "7X": "7", "FX": "F", "S": "GS"}
DELAY = {"minor": 2.0, "moderate": 5.0, "major": 10.0, "suspension": 15.0}   # minutes per direct rider (pre-calibration)
KNOCK_ON = 0.3        # share of the direct delay felt by riders elsewhere on the same line-direction
NO_LOC_SHARE = 0.5    # delay share for all line riders when the alert names no location
TAIL_MIN = 10         # clearance after the last update


def daytype_of(ts):
    return np.where(ts.dt.dayofweek < 5, 0, np.where(ts.dt.dayofweek == 5, 1, 2))


def load_flows():
    od = pd.read_parquet(RAW / "od_2025_10.parquet")
    od["o"] = od.origin_station_complex_id.astype(str)
    od["d"] = od.destination_station_complex_id.astype(str)
    dow = od.day_of_week.astype(str)
    od["t"] = np.where(dow == "Saturday", 1, np.where(dow == "Sunday", 2, 0))
    # average over the weekday DOWs (each DOW row is already a per-day average)
    g = od.groupby(["o", "d", "t", "hour_of_day"]).estimated_average_ridership.sum().reset_index()
    g.loc[g.t == 0, "estimated_average_ridership"] /= 5
    g["col"] = g.t * 24 + g.hour_of_day
    pairs = g[["o", "d"]].drop_duplicates().reset_index(drop=True)
    pairs["pid"] = np.arange(len(pairs))
    g = g.merge(pairs, on=["o", "d"])
    F = np.zeros((len(pairs), 72), dtype=np.float32)
    np.add.at(F, (g.pid.values, g.col.values), g.estimated_average_ridership.values)
    return pairs, F


def build_usage(pairs, paths):
    route_keys, stop_keys = {}, {}
    r_rows, r_cols, s_rows, s_cols = [], [], [], []
    missing = 0
    for pid, o, d in zip(pairs.pid, pairs.o, pairs.d):
        p = paths.get((o, d))
        if p is None:
            missing += 1
            continue
        for route, dr, stops in p[1]:
            rk = route_keys.setdefault((route, dr), len(route_keys))
            r_rows.append(rk); r_cols.append(pid)
            for s in stops:
                sk = stop_keys.setdefault((route, dr, s), len(stop_keys))
                s_rows.append(sk); s_cols.append(pid)
    n = len(pairs)
    R = sp.csr_matrix((np.ones(len(r_rows), np.float32), (r_rows, r_cols)), shape=(len(route_keys), n))
    S = sp.csr_matrix((np.ones(len(s_rows), np.float32), (s_rows, s_cols)), shape=(len(stop_keys), n))
    R.data[:] = 1; S.data[:] = 1
    R.sum_duplicates(); S.sum_duplicates(); R.data[:] = 1; S.data[:] = 1
    print(f"  usage: {len(route_keys)} route-dirs, {len(stop_keys)} route-dir-stops, {missing} unrouted pairs")
    return route_keys, stop_keys, R, S


class Engine:
    def __init__(self):
        with open(PROC / "paths.pkl", "rb") as f:
            self.paths = pickle.load(f)
        self.pairs, self.F = load_flows()
        self.route_keys, self.stop_keys, self.R, self.S = build_usage(self.pairs, self.paths)
        self.U = (self.R @ self.F)                     # riders per route-dir per day-hour
        edges = pd.read_parquet(PROC / "edges.parquet")
        self.adj = defaultdict(set)
        for r in edges.itertuples():
            self.adj[(r.route, r.direction_id)].add((r.stop, r.to))
        self.scale = self._scale_table()

    def _scale_table(self):
        """Systemwide subway ridership on each date relative to Oct-2025 mean for the same day type."""
        d = pd.read_parquet(RAW / "daily_ridership.parquet")
        d = d[d["mode"] == "Subway"].copy()
        d["date"] = pd.to_datetime(d["date"]).dt.normalize()
        d["count"] = d["count"].astype(float)
        d["t"] = daytype_of(d["date"])
        ref = d[(d.date >= "2025-10-01") & (d.date < "2025-11-01")].groupby("t")["count"].mean()
        d["scale"] = d["count"] / d.t.map(ref)
        return dict(zip(d.date, d.scale.clip(0.05, 2.0)))

    @lru_cache(maxsize=200000)
    def stop_set_riders(self, route, dr, stops):
        """Riders (72-vector) whose trip passes any of `stops` while riding route/dir (union, no double count)."""
        rows = [self.stop_keys[(route, dr, s)] for s in stops if (route, dr, s) in self.stop_keys]
        if not rows:
            return np.zeros(72, np.float32)
        mask = np.asarray(self.S[rows].max(axis=0).todense()).ravel() > 0
        return self.F[mask].sum(0)

    def route_riders(self, route, dr):
        k = self.route_keys.get((route, dr))
        return np.zeros(72, np.float32) if k is None else np.asarray(self.U[k]).ravel()

    def segment_stops(self, route, dr, a, b):
        """Stops on route/dir between a and b inclusive (BFS on route edges, either orientation)."""
        adj = defaultdict(list)
        for u, v in self.adj[(route, dr)]:
            adj[u].append(v)
        for src, dst in ((a, b), (b, a)):
            prev, q = {src: None}, [src]
            while q:
                u = q.pop(0)
                if u == dst:
                    out = [u]
                    while prev[out[-1]] is not None:
                        out.append(prev[out[-1]])
                    return tuple(sorted(out))
                for v in adj[u]:
                    if v not in prev:
                        prev[v] = u; q.append(v)
        return (a, b)

    def window(self, start, minutes):
        """Overlap (hours) of the event with each hour-of-day, as a 24-vector (wraps past midnight)."""
        w = np.zeros(24)
        t0 = start.hour + start.minute / 60
        rem = minutes / 60
        h = t0
        while rem > 1e-9:
            hh = int(h) % 24
            step = min(rem, np.floor(h) + 1 - h)
            w[hh] += step
            rem -= step
            h += step
        return w

    def impact(self, routes, dirs, loc_type, s1, s2, start, minutes, severity):
        t = 0 if start.dayofweek < 5 else (1 if start.dayofweek == 5 else 2)
        w = self.window(start, minutes)
        sc = self.scale.get(start.normalize(), 1.0)
        delay = DELAY.get(severity, 5.0)
        line = direct = 0.0
        rh = 0.0
        by_route = {}
        for r in dict.fromkeys(ALIAS.get(x, x) for x in routes):
            rh0 = rh
            for d in dirs:
                L = self.route_riders(r, d)[t * 24:(t + 1) * 24]
                if loc_type in ("at", "between", "segment") and s1:
                    stops = self.segment_stops(r, d, s1, s2) if (s2 and loc_type in ("between", "segment")) else (s1,)
                    D = self.stop_set_riders(r, d, stops)[t * 24:(t + 1) * 24]
                    Lw, Dw = float(L @ w), float(D @ w)
                    rh += (Dw * delay + max(Lw - Dw, 0) * KNOCK_ON * delay) / 60
                else:
                    Lw = float(L @ w); Dw = 0.0
                    rh += Lw * NO_LOC_SHARE * delay / 60
                line += Lw; direct += Dw
            by_route[r] = by_route.get(r, 0) + sc * (rh - rh0)
        return sc * line, sc * direct, sc * rh, by_route


def event_table():
    ev = pd.read_parquet(PROC / "events.parquet")
    loc = pd.read_parquet(PROC / "event_locations.parquet")
    cls = pd.read_parquet(PROC / "event_classes.parquet")
    ev = ev.merge(loc, on="event_id").merge(cls, on="event_id")
    # models use the first-alert cause; reporting uses the cause refined from later updates (refine_causes.py)
    ev["cause_first"] = ev["cause"]
    if "cause_final" in ev:
        ev["cause"] = ev["cause_final"]
    nroutes = ev.loc_routes.str.split().map(len)
    ev["info_notice"] = (nroutes >= 10) & ~ev.cause.isin(["weather"]) & ev.severity.isin(["minor", "moderate"])
    pe = ev["planned_event"] if "planned_event" in ev else False
    ev["unplanned"] = ~(ev.planned | ev.planned_status | (ev.cause == "planned_work") | ev.info_notice | pe)
    ev["multi"] = ev.n_updates > 1
    # escalation: worst status the disruption reached across all its updates
    rank = {"minor": 0, "moderate": 1, "major": 2, "suspension": 3}
    def worst(row):
        s = set(row.statuses)
        lvl = rank.get(row.severity, 1)
        if "suspended" in s and len(row.loc_routes.split()) <= 2 and row.loc_type in ("none", "area"):
            lvl = max(lvl, 3)
        if s & {"suspended", "part-suspended", "severe-delays"}:
            lvl = max(lvl, 2)
        return ["minor", "moderate", "major", "suspension"][lvl]
    ev["severity_max"] = ev.apply(worst, axis=1)
    cap = np.select([ev.severity_max == "suspension", ev.severity_max == "major"], [24 * 60, 12 * 60], 4 * 60)
    ev["dur_obs"] = np.where(ev.multi, np.minimum(ev.duration_min + TAIL_MIN, cap), np.nan)
    return ev


if __name__ == "__main__":
    import time
    t0 = time.time()
    E = Engine()
    print(f"engine ready {time.time()-t0:.0f}s; weekday riders/day in flows: {E.F[:, :24].sum()/1e6:.2f}M")
    ev = event_table()
    # single-update events: duration predicted by the first-alert duration model (duration.py)
    dp = pd.read_parquet(PROC / "duration_pred.parquet")
    ev = ev.merge(dp, on="event_id", how="left")
    ev["dur_used"] = ev.dur_obs.fillna(ev.dur_pred).fillna(15)
    u = ev[ev.unplanned].copy()
    res = []
    for i, r in enumerate(u.itertuples()):
        routes = [x for x in r.loc_routes.split() if x]
        dirs = (0, 1) if r.dir in ("both", "unknown") else (int(r.dir),)
        res.append(E.impact(routes, dirs, r.loc_type, r.stop1, r.stop2, r.start, r.dur_used, r.severity_max))
        if i % 20000 == 0:
            print(f"  {i}/{len(u)} {time.time()-t0:.0f}s", flush=True)
    import json
    u[["riders_line", "riders_direct", "rider_hours_raw"]] = np.array([x[:3] for x in res])
    u["by_route"] = [json.dumps({k: round(v, 2) for k, v in x[3].items()}) for x in res]
    u.to_parquet(PROC / "event_impacts_raw.parquet")
    print(u.groupby(u.start.dt.year).rider_hours_raw.sum().round(-3))
    print(u.groupby("cause").rider_hours_raw.agg(["count", "sum", "mean"]).sort_values("sum", ascending=False).round(0))
    print(f"done {time.time()-t0:.0f}s")
