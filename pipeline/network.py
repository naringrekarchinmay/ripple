"""Subway network from GTFS: route-platform graph, OD shortest paths, segment loads."""
from pathlib import Path
import heapq
import pickle

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
G = ROOT / "data/raw/gtfs"
PROC = ROOT / "data/processed"
ROUTE_ALIAS = {"6X": "6", "7X": "7", "FX": "F"}  # express variants ride the same route
BOARD_WALK = 1.0     # min from street/complex to platform
TRANSFER_WALK = 2.5  # extra minutes for an in-complex transfer


def tmin(s):
    h, m, x = s.split(":")
    return int(h) * 60 + int(m) + int(x) / 60


def build_edges():
    trips = pd.read_csv(G / "trips.txt")
    trips = trips[trips.service_id == "Weekday"]
    st = pd.read_csv(G / "stop_times.txt")
    st = st[st.trip_id.isin(trips.trip_id)]
    st["t"] = st.arrival_time.map(tmin)
    st["stop"] = st.stop_id.str[:-1]  # parent station (drop N/S suffix)
    st = st.merge(trips[["trip_id", "route_id", "direction_id"]], on="trip_id")
    st["route"] = st.route_id.replace(ROUTE_ALIAS)
    st = st.sort_values(["trip_id", "stop_sequence"])
    nxt = st.groupby("trip_id").shift(-1)
    e = st.assign(to=nxt["stop"], dt=nxt["t"] - st["t"]).dropna(subset=["to"])
    e["hour"] = (e["t"] // 60 % 24).astype(int)
    edges = (e.groupby(["route", "direction_id", "stop", "to"])
              .agg(minutes=("dt", "median"), trips=("trip_id", "nunique")).reset_index())
    # trips per hour by route/direction at each stop (for headway / wait)
    freq = (st.assign(hour=(st.t // 60 % 24).astype(int))
              .groupby(["route", "direction_id", "stop", "hour"]).trip_id.nunique()
              .rename("tph").reset_index())
    # route stop order (most common full pattern) for display + segment lookup
    return edges, freq, st


def build_graph(edges, freq, stations):
    """Nodes: ('S', complex) and ('P', route, dir, stop). Costs in minutes (AM peak waits)."""
    cx = dict(zip(stations.gtfs_stop_id, stations.complex_id.astype(str)))
    peak = freq[freq.hour.between(7, 9)].groupby(["route", "direction_id", "stop"]).tph.mean()
    adj = {}

    def add(u, v, w, kind, meta=None):
        adj.setdefault(u, []).append((v, w, kind, meta))

    for r in edges.itertuples():
        add(("P", r.route, r.direction_id, r.stop), ("P", r.route, r.direction_id, r.to), max(r.minutes, 0.5), "ride", None)
    plats = set(adj) | {v for l in adj.values() for v, *_ in l}
    for p in plats:
        _, route, d, stop = p
        c = cx.get(stop)
        if c is None:
            continue
        tph = peak.get((route, d, stop), 4.0)
        wait = float(np.clip(30.0 / max(tph, 0.5), 1.5, 15))
        add(("S", c), p, BOARD_WALK + wait, "board", None)
        add(p, ("X", c), 0.0, "alight", None)
    for c in set(cx.values()):
        add(("X", c), ("S", c), TRANSFER_WALK, "transfer", None)  # re-board via complex
    return adj


def dijkstra(adj, src):
    dist, prev = {src: 0.0}, {}
    pq = [(0.0, src)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, w, kind, _ in adj.get(u, ()):
            nd = d + w
            if nd < dist.get(v, 1e18):
                dist[v], prev[v] = nd, u
                heapq.heappush(pq, (nd, v))
    return dist, prev


def legs_from(prev, dst_node):
    """Return list of ride legs (route, dir, [stops...]) along shortest path."""
    path, u = [], dst_node
    while u in prev:
        path.append(u)
        u = prev[u]
    path.reverse()
    legs, cur = [], None
    for n in path:
        if n[0] == "P":
            key = (n[1], n[2])
            if cur and cur[0] == key and cur[2]:
                cur[1].append(n[3])
            else:
                cur = [key, [n[3]], True]
                legs.append(cur)
        else:
            if cur:
                cur[2] = False
            cur = None
    return [(k[0], k[1], tuple(stops)) for k, stops, _ in legs if len(stops) > 1]


def all_paths(adj, complexes):
    out = {}
    for i, o in enumerate(complexes):
        dist, prev = dijkstra(adj, ("S", o))
        for d in complexes:
            if d == o:
                continue
            node = ("X", d)
            if node in dist:
                out[(o, d)] = (dist[node], legs_from(prev, node))
        if i % 100 == 0:
            print(f"  paths from {i}/{len(complexes)}", flush=True)
    return out


if __name__ == "__main__":
    stations = pd.read_parquet(ROOT / "data/raw/stations.parquet")
    edges, freq, st = build_edges()
    edges.to_parquet(PROC / "edges.parquet")
    freq.to_parquet(PROC / "freq.parquet")
    adj = build_graph(edges, freq, stations)
    print("nodes", len(adj), "edges", sum(map(len, adj.values())))
    cplx = sorted(set(stations.complex_id.astype(str)))
    paths = all_paths(adj, cplx)
    print("od pairs", len(paths))
    with open(PROC / "paths.pkl", "wb") as f:
        pickle.dump(paths, f)
    with open(PROC / "graph.pkl", "wb") as f:
        pickle.dump(adj, f)
    # sanity
    name = dict(zip(stations.complex_id.astype(str), stations.stop_name))
    for o, d in [("611", "628"), ("1", "617"), ("617", "620")]:
        if (o, d) in paths:
            t, legs = paths[(o, d)]
            print(name.get(o), "->", name.get(d), f"{t:.1f} min", [(r, dr, len(s)) for r, dr, s in legs])
