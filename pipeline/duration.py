"""ML #1 — predict how long a disruption will last from its FIRST alert only. Time-based backtest vs baselines."""
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, roc_auc_score

pd.set_option("future.infer_string", False)
ROOT = Path(__file__).resolve().parent.parent
PROC, WEB = ROOT / "data/processed", ROOT / "data/web"
from impact import event_table  # noqa: E402

CAUSES = ["signals", "track", "power", "train_mechanical", "brakes_activated", "medical", "person_on_track",
          "police", "fire_smoke_debris", "crew", "weather", "congestion", "other"]
SEVS = ["minor", "moderate", "major", "suspension"]
STATUS = ["delays", "some-delays", "severe-delays", "part-suspended", "suspended", "reroute", "stops-skipped",
          "express-to-local", "special-schedule", "local-to-express", "cancellations"]
ROUTES = ["1", "2", "3", "4", "5", "6", "7", "A", "B", "C", "D", "E", "F", "G", "J", "L", "M", "N", "Q", "R", "W", "H", "GS", "FS", "SI"]
LOCT = ["at", "between", "segment", "area", "none"]
TEXT_FLAGS = {"txt_both": "both directions", "txt_resumed": "resumed", "txt_after": " after ", "txt_while": " while ",
              "txt_no_service": "no ", "txt_express": "express", "txt_investigat": "investigat"}


def features(df):
    X = pd.DataFrame(index=df.index)
    X["cause"] = (df.cause_first if "cause_first" in df else df.cause).map({c: i for i, c in enumerate(CAUSES)}).fillna(len(CAUSES)).astype(int)
    X["severity"] = df.severity.map({c: i for i, c in enumerate(SEVS)}).fillna(1).astype(int)
    st = df.first_status.fillna("")
    for s in STATUS:
        X["st_" + s] = st.str.contains(s, regex=False).astype(int)
    rts = df.loc_routes.str.split()
    for r in ROUTES:
        X["r_" + r] = rts.map(lambda l: int(r in l))
    X["n_routes"] = rts.map(len)
    X["loc_type"] = df.loc_type.map({c: i for i, c in enumerate(LOCT)}).fillna(4).astype(int)
    X["dir_both"] = df.dir.isin(["both", "unknown"]).astype(int)
    X["hour"] = df.start.dt.hour + df.start.dt.minute / 60
    X["dow"] = df.start.dt.dayofweek
    X["month"] = df.start.dt.month
    txt = df.first_header.fillna("").str.lower()
    for k, p in TEXT_FLAGS.items():
        X[k] = txt.str.contains(p, regex=False).astype(int)
    X["txt_len"] = txt.str.len()
    return X


CAT = ["cause", "severity", "loc_type"]


def slim_tree(n):
    """Keep only what the JS evaluator needs: [feature, threshold|cats, default_left, left, right] or leaf value."""
    if "leaf_value" in n:
        return round(n["leaf_value"], 5)
    thr = n["threshold"]
    if n["decision_type"] == "==":
        thr = [int(x) for x in str(thr).split("||")]
    else:
        thr = round(float(thr), 5)
    return [n["split_feature"], thr, int(n["default_left"]), slim_tree(n["left_child"]), slim_tree(n["right_child"])]


def main():
    ev = event_table()
    ev = ev[ev.unplanned & ~ev.cause.isin(["planned_work"])].copy()
    tr = ev[ev.multi].copy()
    tr["y"] = np.log1p(tr.dur_obs)
    cut = pd.Timestamp("2025-07-01")
    a, b = tr[tr.start < cut], tr[tr.start >= cut]
    Xa, Xb = features(a), features(b)
    params = dict(objective="l1", learning_rate=0.05, num_leaves=15, min_data_in_leaf=40, feature_fraction=0.85,
                  bagging_fraction=0.8, bagging_freq=1, verbose=-1, seed=7)
    m = lgb.train(params, lgb.Dataset(Xa, a.y, categorical_feature=CAT), num_boost_round=300)
    pb = np.expm1(m.predict(Xb))
    # baselines learned on the training period
    med_status = a.groupby("first_status").dur_obs.median()
    base1 = b.first_status.map(med_status).fillna(a.dur_obs.median()).values
    med_cs = a.groupby(["cause", "severity"]).dur_obs.median()
    base2 = pd.Series(list(zip(b.cause, b.severity))).map(med_cs).fillna(a.dur_obs.median()).values
    y = b.dur_obs.values
    long = (y > 45).astype(int)
    res = {
        "test_period": f"{b.start.min():%b %Y} – {b.start.max():%b %Y}",
        "n_train": int(len(a)), "n_test": int(len(b)),
        "mae_model": float(mean_absolute_error(y, pb)),
        "mae_baseline_status_median": float(mean_absolute_error(y, base1)),
        "mae_baseline_cause_severity_median": float(mean_absolute_error(y, base2)),
        "medae_model": float(np.median(np.abs(y - pb))),
        "medae_baseline_status": float(np.median(np.abs(y - base1))),
        "auc_long45_model": float(roc_auc_score(long, pb)),
        "auc_long45_baseline": float(roc_auc_score(long, base2)),
        "median_actual": float(np.median(y)),
    }
    print(json.dumps(res, indent=1))
    imp = pd.Series(m.feature_importance("gain"), index=Xa.columns).sort_values(ascending=False)
    print(imp.head(12).round(0))
    # calibration by decile for the dashboard
    dec = pd.DataFrame({"pred": pb, "act": y}).assign(q=lambda d: pd.qcut(d.pred, 10, labels=False, duplicates="drop"))
    res["deciles"] = dec.groupby("q").agg(pred=("pred", "median"), act=("act", "median")).round(1).to_dict("records")
    res["importance"] = (imp.head(10) / imp.sum()).round(3).to_dict()

    # final model on all labeled history -> predict every unplanned event; export trees for the browser
    Xall = features(tr)
    mf = lgb.train(params, lgb.Dataset(Xall, tr.y, categorical_feature=CAT), num_boost_round=300)
    ev["dur_pred"] = np.expm1(mf.predict(features(ev)))
    ev[["event_id", "dur_pred"]].to_parquet(PROC / "duration_pred.parquet")
    model = mf.dump_model()
    slim = {"features": Xall.columns.tolist(), "cat": CAT, "causes": CAUSES, "sevs": SEVS, "status": STATUS,
            "routes": ROUTES, "loct": LOCT, "text_flags": TEXT_FLAGS, "trees": [slim_tree(t["tree_structure"]) for t in model["tree_info"]],
            "metrics": res}
    (WEB / "duration_model.json").write_text(json.dumps(slim, separators=(",", ":")))
    print("duration model KB", (WEB / "duration_model.json").stat().st_size // 1024)
    # quick self-check rows for the JS evaluator
    chk = features(ev.head(5))
    (PROC / "duration_check.json").write_text(json.dumps({"X": chk.values.tolist(), "y": mf.predict(chk).tolist()}))


if __name__ == "__main__":
    main()
