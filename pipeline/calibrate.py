"""Calibrate/validate rider-hours against MTA Customer Journey-Focused Metrics (excess platform + train time)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("future.infer_string", False)
ROOT = Path(__file__).resolve().parent.parent
PROC, RAW, WEB = ROOT / "data/processed", ROOT / "data/raw", ROOT / "data/web"
LINE = {"J": "JZ", "Z": "JZ", "GS": "S 42nd", "S": "S 42nd", "FS": "S Fkln", "H": "S Rock",
        "6X": "6", "7X": "7", "FX": "F"}


def ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ beta
    r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return beta, r2, pred


def main(col="rider_hours_raw", src="event_impacts_raw.parquet", write=True):
    u = pd.read_parquet(PROC / src)
    u["month"] = u.start.dt.to_period("M").dt.to_timestamp()
    rows = []
    scale = u[col] / u["rider_hours_raw"].replace(0, np.nan)
    for r, k in zip(u[["month", "by_route"]].itertuples(index=False), scale.fillna(0)):
        for l, v in json.loads(r.by_route).items():
            rows.append((r.month, LINE.get(l, l), v * k))
    ours = pd.DataFrame(rows, columns=["month", "line", "ours"]).groupby(["month", "line"]).ours.sum()

    j = pd.read_parquet(RAW / "journey_metrics.parquet")
    for c in ["num_passengers", "total_apt", "total_att"]:
        j[c] = j[c].astype(float)
    j["month"] = pd.to_datetime(j.month)
    m = j.groupby(["month", "line"]).agg(pax=("num_passengers", "sum"), apt=("total_apt", "sum"), att=("total_att", "sum"))
    m["excess_h"] = (m.apt + m.att) / 60
    df = m.join(ours, how="left").fillna({"ours": 0}).reset_index()
    df = df[(df.month >= "2020-06-01") & (df.month <= "2026-11-01")]
    # line fixed effects + passengers (baseline irregularity) + our incident rider-hours
    lines = pd.get_dummies(df.line, dtype=float)
    Xb = np.column_stack([lines.values, df.pax.values])
    Xf = np.column_stack([Xb, df.ours.values])
    y = df.excess_h.values
    _, r2b, _ = ols(Xb, y)
    beta, r2f, pred = ols(Xf, y)
    corr = np.corrcoef(df.ours, df.excess_h)[0, 1]
    # within-line monthly correlation (demeaned) — does our signal track MTA's month-to-month swings?
    dm = df.assign(o=df.ours - df.groupby("line").ours.transform("mean"),
                   e=(df.excess_h / df.pax) - (df.excess_h / df.pax).groupby(df.line).transform("mean"),
                   o2=(df.ours / df.pax) - (df.ours / df.pax).groupby(df.line).transform("mean"))
    within = np.corrcoef(dm.o2, dm.e)[0, 1]
    def fe(d, a, b):
        x, y = d[a].copy(), d[b].copy()
        for _ in range(10):
            for k in ("line", "month"):
                x = x - x.groupby(d[k]).transform("mean"); y = y - y.groupby(d[k]).transform("mean")
        return float(np.corrcoef(x, y)[0, 1])
    d23 = dm[(dm.month >= "2023-01-01") & (dm.pax > 1e5)].assign(op=lambda t: t.ours / t.pax, ep=lambda t: t.excess_h / t.pax)
    strict = fe(d23, "op", "ep")
    out = {"corr_two_way_2023": strict, "n_two_way_2023": int(len(d23)), "coef_ours": float(beta[-1]), "r2_baseline": float(r2b), "r2_with_ripple": float(r2f),
           "corr_raw": float(corr), "corr_within_line_per_rider": float(within), "n_line_months": int(len(df))}
    print(json.dumps(out, indent=1))
    if write:
        df.assign(pred=pred).to_parquet(PROC / "calibration_frame.parquet")
    return out, df


if __name__ == "__main__":
    main()
