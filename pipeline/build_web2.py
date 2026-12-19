"""Second half of the dashboard data: incident replays, triage lookups, trips, forecast, validation."""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("future.infer_string", False)
ROOT = Path(__file__).resolve().parent.parent
RAW, PROC, WEB = ROOT / "data/raw", ROOT / "data/processed", ROOT / "data/web"

import build_web  # noqa: E402
from build_web import dump, r0, CAUSE_LABEL  # noqa: E402
from impact import ALIAS, DELAY, KNOCK_ON, NO_LOC_SHARE  # noqa: E402
from locate import terminals, tables  # noqa: E402


def incidents(E, u, sname, sll, cx_of, cxw):
    alerts = pd.read_parquet(RAW / "alerts.parquet")
    alerts["date"] = pd.to_datetime(alerts.date)
    alerts["update_number"] = alerts.update_number.astype(int)
    cur = u[u.year == u.year.max()]
    top = cur.sort_values("rider_hours", ascending=False).head(36)
    # add the largest of each other cause so the replay menu spans causes
    extra = cur[~cur.event_id.isin(top.event_id)].sort_values("rider_hours", ascending=False).drop_duplicates("cause").head(8)
    pick = pd.concat([top, extra])
    cxll = {c: (float(r.lon), float(r.lat)) for c, r in cxw.iterrows()}
    out = []
    for r in pick.itertuples():
        t = 0 if r.start.dayofweek < 5 else (1 if r.start.dayofweek == 5 else 2)
        w = E.window(r.start, r.dur_used)
        routes = [ALIAS.get(x, x) for x in r.loc_routes.split() if x]
        dirs = (0, 1) if r.dir in ("both", "unknown") else (int(r.dir),)
        stops_hit = []
        mask = np.zeros(len(E.pairs), bool)
        for route in routes:
            for d in dirs:
                if r.stop1 and r.loc_type in ("at", "between", "segment"):
                    ss = E.segment_stops(route, d, r.stop1, r.stop2) if r.stop2 else (r.stop1,)
                    stops_hit += list(ss)
                    rows = [E.stop_keys[(route, d, s)] for s in ss if (route, d, s) in E.stop_keys]
                else:
                    rows = [k for (rr, dd, s), k in E.stop_keys.items() if rr == route and dd == d]
                if rows:
                    mask |= np.asarray(E.S[rows].max(axis=0).todense()).ravel() > 0
        flows = E.F[:, t * 24:(t + 1) * 24] @ w * E.scale.get(r.start.normalize(), 1.0)
        flows = np.where(mask, flows, 0)
        idx = np.argsort(-flows)[:90]
        arcs = []
        for i in idx:
            if flows[i] < 0.5:
                break
            o, d = E.pairs.o.iat[i], E.pairs.d.iat[i]
            if o in cxll and d in cxll:
                arcs.append([*cxll[o], *cxll[d], round(float(flows[i]), 1)])
        ups = alerts[alerts.event_id == r.event_id].sort_values("update_number")
        updates = [{"m": round((x.date - r.start).total_seconds() / 60), "s": x.status_label, "h": x.header} for x in ups.itertuples()]
        coords = [sll[s] for s in dict.fromkeys(stops_hit) if s in sll]
        out.append({
            "id": r.event_id, "start": f"{r.start:%Y-%m-%dT%H:%M}", "dur": round(float(r.dur_used)), "routes": routes,
            "cause": r.cause, "cause_label": CAUSE_LABEL.get(r.cause, r.cause), "severity": r.severity, "dir": r.dir,
            "where": sname.get(r.stop1, "") + (f" – {sname.get(r.stop2, '')}" if r.stop2 else ""),
            "loc": coords, "header": r.first_header, "updates": updates[:14], "n_updates": int(r.n_updates),
            "riders": r0(r.riders_line), "direct": r0(r.riders_direct), "rh": r0(r.rider_hours), "arcs": arcs,
            "observed_duration": bool(r.multi),
        })
    dump("incidents.json", out)

    # compact table of every incident this year (for search + Ask Ripple tools)
    t = cur.sort_values("start")
    rows = [[x.event_id, f"{x.start:%Y-%m-%d %H:%M}", x.loc_routes, x.cause, x.severity, sname.get(x.stop1, ""),
             round(float(x.dur_used)), r0(x.riders_line), r0(x.rider_hours)] for x in t.itertuples()]
    dump("incidents_all.json", {"cols": ["id", "start", "routes", "cause", "severity", "where", "dur", "riders", "rh"], "rows": rows})


def triage_tables(E, u, K):
    route_stops, variants, names = tables()
    T = terminals()
    rs = {}
    for r, ss in route_stops.items():
        rs[r] = [[s, names.get(s, s)] for s in sorted(ss)]
    term = {r: {str(d): sorted(e["names"])[:12] for d, e in v.items()} for r, v in T.items()}
    boro = {r: {str(d): e["boro"] for d, e in v.items()} for r, v in T.items()}
    U = {f"{r}|{d}": [round(float(x)) for x in np.asarray(E.U[k]).ravel()] for (r, d), k in E.route_keys.items()}
    S = {f"{r}|{d}|{s}": [round(float(x), 1) for x in np.asarray(E.S[k] @ E.F).ravel()] for (r, d, s), k in E.stop_keys.items()}
    sc = pd.Series(E.scale)
    sc = sc[sc.index >= sc.index.max() - pd.Timedelta(days=56)]
    scale_now = {str(t): round(float(sc[[(0 if i.dayofweek < 5 else 1 if i.dayofweek == 5 else 2) == t for i in sc.index]].mean()), 3) for t in range(3)}
    cur = u[u.year == u.year.max()]
    pct = np.percentile(cur.rider_hours, np.arange(101)).round(1).tolist()
    dump("triage.json", {"route_stops": rs, "terminals": term, "term_boro": boro, "U": U, "S": S, "scale_now": scale_now,
                         "delay": DELAY, "knock_on": KNOCK_ON, "no_loc_share": NO_LOC_SHARE, "k": round(K, 4),
                         "rh_percentiles": pct, "alias": ALIAS})


def trips(E, sll, n=3200, seed=11):
    """Synthetic rider trips for the hero animation, sampled from weekday O-D flows along routed paths."""
    rng = np.random.default_rng(seed)
    edges = pd.read_parquet(PROC / "edges.parquet")
    emin = {(r.route, r.direction_id, r.stop, r.to): float(r.minutes) for r in edges.itertuples()}
    W = E.F[:, :24]
    tot = W.sum(1)
    pick = rng.choice(len(tot), size=n * 2, p=tot / tot.sum())
    out = []
    for pid in pick:
        o, d = E.pairs.o.iat[pid], E.pairs.d.iat[pid]
        p = E.paths.get((o, d))
        if not p or not p[1]:
            continue
        hour = rng.choice(24, p=W[pid] / W[pid].sum())
        t = hour * 3600 + rng.uniform(0, 3600)
        path, ts = [], []
        for route, dr, stops in p[1]:
            for i, s in enumerate(stops):
                if s not in sll:
                    continue
                if i > 0:
                    t += 60 * emin.get((route, dr, stops[i - 1], s), 2.0)
                elif path:
                    t += 240  # transfer
                path.append(list(sll[s])); ts.append(round(t))
        if len(path) >= 2:
            out.append({"p": path, "t": ts, "r": p[1][0][0]})
        if len(out) >= n:
            break
    dump("trips.json", out)


def forecast_out(cxw, u):
    fm = json.loads((PROC / "forecast_metrics.json").read_text())
    f = pd.read_parquet(PROC / "forecast_2026.parquet")
    loc = u[u.stop1.notna()].copy()
    stations = pd.read_parquet(RAW / "stations.parquet")
    cx_of = dict(zip(stations.gtfs_stop_id, stations.complex_id.astype(str)))
    loc["cx"] = loc.stop1.map(cx_of)
    loc["date"] = loc.start.dt.normalize()
    big = loc.sort_values("rider_hours", ascending=False).drop_duplicates(["cx", "date"]).set_index(["cx", "date"])
    an = f[(f.pred > 4000) & (f.pct < -0.25)].copy()
    an = an.sort_values("resid").head(400)
    rows = []
    for r in an.itertuples():
        inc = big.loc[(r.sid, r.date)] if (r.sid, r.date) in big.index else None
        rows.append({"sid": r.sid, "name": cxw.loc[r.sid, "name"] if r.sid in cxw.index else r.sid, "d": f"{r.date:%Y-%m-%d}",
                     "y": r0(r.y), "p": r0(r.pred), "pct": round(float(r.pct), 3),
                     "inc": None if inc is None else {"cause": CAUSE_LABEL.get(inc.cause, inc.cause), "rh": r0(inc.rider_hours), "h": inc.first_header[:160]}})
    matched = sum(1 for x in rows if x["inc"])
    # station series (top 80 by volume): last 120 days actual vs expected
    vol = f.groupby("sid").y.sum().sort_values(ascending=False)
    last = f.date.max()
    ser = {}
    for sid in vol.index[:80]:
        g = f[(f.sid == sid) & (f.date > last - pd.Timedelta(days=120))].sort_values("date")
        ser[sid] = {"name": cxw.loc[sid, "name"] if sid in cxw.index else sid, "routes": cxw.loc[sid, "routes"] if sid in cxw.index else "",
                    "d0": f"{g.date.min():%Y-%m-%d}", "y": [r0(x) for x in g.y], "p": [r0(x) for x in g.pred]}
    prof = pd.read_parquet(PROC / "station_hour_profile.parquet")
    profiles = {sid: {str(t): [round(float(x), 4) for x in g.sort_values("transit_timestamp").share] for t, g in gg.groupby("t")}
                for sid, gg in prof[prof.sid.isin(vol.index[:80])].groupby("sid")}
    dump("forecast.json", {"metrics": {k: v for k, v in fm.items() if not isinstance(v, list)}, "system": fm["system_daily_2026"],
                           "holdout": fm["holdout_daily"], "anomalies": rows[:60], "anomaly_match_rate": round(matched / max(len(rows), 1), 3),
                           "n_anomalies": len(rows), "series": ser, "profiles": profiles})


def validation(u, K):
    cal = json.loads(json.dumps(build_web.calibrate(write=False)[0]))
    fr = pd.read_parquet(PROC / "calibration_frame.parquet") if (PROC / "calibration_frame.parquet").exists() else None
    _, df = build_web.calibrate(write=False)
    df = df[df.month >= "2024-01-01"]
    pts = [[r.line, f"{r.month:%Y-%m}", r0(r.ours * K), r0(r.excess_h), r0(r.pax)] for r in df.itertuples()]
    cm = json.loads((WEB / "cause_model.json").read_text())
    dm = json.loads((WEB / "duration_model.json").read_text())["metrics"]
    conf = pd.read_csv(PROC / "cause_confusion.csv", index_col=0)
    off = [(a, b, int(conf.loc[a, b])) for a in conf.index for b in conf.columns if a != b and conf.loc[a, b] >= 8]
    off.sort(key=lambda x: -x[2])
    dump("validation.json", {"calibration": cal, "points": pts, "classifier": cm["cv"], "n_labeled": cm["n_labeled"],
                             "severity_accuracy": cm["severity_accuracy"], "planned_accuracy": cm["planned_accuracy"],
                             "confusions": off[:6], "duration": dm})


def main():
    E, u, K, sname, sll, cx_of, cxw = build_web.main()
    incidents(E, u, sname, sll, cx_of, cxw)
    triage_tables(E, u, K)
    trips(E, sll)
    forecast_out(cxw, u)
    validation(u, K)


if __name__ == "__main__":
    main()
