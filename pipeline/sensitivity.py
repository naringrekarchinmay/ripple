"""Does the cause ranking survive different delay assumptions? Re-run the engine under alternative constants."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("future.infer_string", False)
import impact  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROC, WEB = ROOT / "data/processed", ROOT / "data/web"

SCEN = [
    ("Base case", {}),
    ("Delays −50%", {"DELAY": {k: v * 0.5 for k, v in impact.DELAY.items()}}),
    ("Delays +50%", {"DELAY": {k: v * 1.5 for k, v in impact.DELAY.items()}}),
    ("No knock-on delay", {"KNOCK_ON": 0.0}),
    ("Heavy knock-on (0.5)", {"KNOCK_ON": 0.5}),
    ("Flat delay (5 min all)", {"DELAY": {k: 5.0 for k in impact.DELAY}}),
    ("Unlocated alerts ×0.25", {"NO_LOC_SHARE": 0.25}),
]


def main():
    E = impact.Engine()
    u = pd.read_parquet(PROC / "event_impacts_raw.parquet")
    u = u[u.start.dt.year == u.start.dt.year.max()]
    base = {k: getattr(impact, k) for k in ("DELAY", "KNOCK_ON", "NO_LOC_SHARE")}
    out = []
    for name, patch in SCEN:
        for k, v in base.items():
            setattr(impact, k, v)
        for k, v in patch.items():
            setattr(impact, k, v)
        rh = []
        for r in u.itertuples():
            routes = [x for x in r.loc_routes.split() if x]
            dirs = (0, 1) if r.dir in ("both", "unknown") else (int(r.dir),)
            rh.append(E.impact(routes, dirs, r.loc_type, r.stop1, r.stop2, r.start, r.dur_used, r.severity_max)[2])
        s = pd.Series(rh, index=u.index).groupby(u.cause).sum()
        share = (s / s.sum()).sort_values(ascending=False)
        top10 = np.sort(rh)[::-1]
        out.append({"scenario": name, "total": int(s.sum()), "shares": share.round(4).to_dict(),
                    "rank": share.index.tolist(), "top10_share": round(float(top10[: len(top10) // 10].sum() / top10.sum()), 3)})
        print(f"{name:26s} total={s.sum()/1e6:5.2f}M  #1={share.index[0]} {share.iloc[0]:.1%}  top10%={out[-1]['top10_share']:.1%}  order={share.index[:4].tolist()}")
    for k, v in base.items():
        setattr(impact, k, v)
    (WEB / "sensitivity.json").write_text(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__":
    main()
