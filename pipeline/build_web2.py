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
        routes = list(dict.fromkeys(ALIAS.get(x, x) for x in r.loc_routes.split() if x))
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


def forecast_out(cxw, u, E=None):
    fm = json.loads((PROC / "forecast_metrics.json").read_text())
    f = pd.read_parquet(PROC / "forecast_2026.parquet")
    stations = pd.read_parquet(RAW / "stations.parquet")
    cx_of = dict(zip(stations.gtfs_stop_id, stations.complex_id.astype(str)))
    # every 2026 event (planned and unplanned) -> complexes it touched
    from impact import event_table
    ev = event_table()
    ev = ev[(ev.start >= "2025-12-28") & ev.stop1.notna()].copy()
    rh = u.set_index("event_id").rider_hours
    touch = {}
    for r in ev.itertuples():
        routes = [ALIAS.get(x, x) for x in r.loc_routes.split() if x]
        ss = {r.stop1}
        if r.stop2 and E is not None:
            for rt in routes[:3]:
                ss |= set(E.segment_stops(rt, 0, r.stop1, r.stop2))
        kind = "planned" if not r.unplanned else "incident"
        for s in ss:
            c = cx_of.get(s)
            if c:
                touch.setdefault(c, []).append((r.start.normalize(), kind, r.cause, float(rh.get(r.event_id, 0)), r.first_header))
    sysd = f.groupby("date")[["y", "pred"]].sum()
    f["sys_pct"] = f.date.map((sysd.y - sysd.pred) / sysd.pred)
    f["local"] = f.pct - f.sys_pct
    an = f[(f.pred > 4000) & (f.local < -0.2)].copy()
    an = an.assign(lost=-(an.local * an.pred)).sort_values("lost", ascending=False)
    rows, counts = [], {"planned": 0, "incident": 0, "recurring_weekend": 0, "none": 0}
    wk = an[an.date.dt.dayofweek >= 5]
    rec = set()
    for sid, g in wk.groupby("sid"):
        ds = sorted(g.date)
        for i, d0 in enumerate(ds):
            if sum(1 for d in ds if pd.Timedelta(0) <= d - d0 <= pd.Timedelta(days=42)) >= 3:
                rec |= {(sid, d) for d in ds if pd.Timedelta(0) <= d - d0 <= pd.Timedelta(days=42)}
    for r in an.itertuples():
        cands = [t for t in touch.get(r.sid, []) if pd.Timedelta(days=-2) <= (r.date - t[0]) <= pd.Timedelta(days=0)]
        best = None
        if cands:
            planned = [c for c in cands if c[1] == "planned"]
            best = max(cands, key=lambda c: c[3]) if not planned else planned[0]
        kind = best[1] if best else ("recurring_weekend" if (r.sid, r.date) in rec else "none")
        counts[kind] += 1
        if len(rows) < 60:
            rows.append({"sid": r.sid, "name": cxw.loc[r.sid, "name"] if r.sid in cxw.index else r.sid, "d": f"{r.date:%Y-%m-%d}",
                         "y": r0(r.y), "p": r0(r.pred), "pct": round(float(r.pct), 3), "local": round(float(r.local), 3),
                         "kind": kind, "inc": {"cause": "Likely planned closure", "h": "Recurring weekend shortfall at this station, the pattern of planned weekend work, which does not appear in the alerts dataset."} if kind == "recurring_weekend" else None if not best else {"cause": "Planned work" if kind == "planned" else CAUSE_LABEL.get(best[2], best[2]),
                                                                       "h": (best[4] or "")[:170]}})
    tot = max(sum(counts.values()), 1)
    explained = {k: round(v / tot, 3) for k, v in counts.items()}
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
                           "holdout": fm["holdout_daily"], "anomalies": rows, "explained": explained, "n_anomalies": tot, "series": ser, "profiles": profiles})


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
    from score_locate import run as score_locate
    cur = u[u.year == u.year.max()]
    imputed = float(cur[~cur.multi].rider_hours.sum() / cur.rider_hours.sum())
    dump("validation.json", {"locate": score_locate(), "imputed_share": round(imputed, 3), "calibration": cal, "points": pts, "classifier": cm["cv"], "n_labeled": cm["n_labeled"],
                             "severity_accuracy": cm["severity_accuracy"], "planned_accuracy": cm["planned_accuracy"],
                             "confusions": off[:6], "duration": dm})


def main():
    E, u, K, sname, sll, cx_of, cxw = build_web.main()
    incidents(E, u, sname, sll, cx_of, cxw)
    triage_tables(E, u, K)
    trips(E, sll)
    forecast_out(cxw, u, E)
    validation(u, K)


if __name__ == "__main__":
    main()
