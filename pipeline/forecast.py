"""ML #3 — station-day ridership forecaster (7-day-ahead), backtested vs seasonal-naive baselines; anomalies."""
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

pd.set_option("future.infer_string", False)
ROOT = Path(__file__).resolve().parent.parent
RAW, PROC, WEB = ROOT / "data/raw", ROOT / "data/processed", ROOT / "data/web"

HOLIDAYS = pd.to_datetime([
    "2023-01-02", "2023-01-16", "2023-02-20", "2023-05-29", "2023-06-19", "2023-07-04", "2023-09-04", "2023-10-09", "2023-11-10", "2023-11-23", "2023-11-24", "2023-12-25",
    "2024-01-01", "2024-01-15", "2024-02-19", "2024-05-27", "2024-06-19", "2024-07-04", "2024-09-02", "2024-10-14", "2024-11-11", "2024-11-28", "2024-11-29", "2024-12-25",
    "2025-01-01", "2025-01-20", "2025-02-17", "2025-05-26", "2025-06-19", "2025-07-04", "2025-09-01", "2025-10-13", "2025-11-11", "2025-11-27", "2025-11-28", "2025-12-25",
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07", "2026-10-12", "2026-11-11", "2026-11-26", "2026-11-27", "2026-12-25",
])


def wape(y, p):
    return float(np.abs(y - p).sum() / np.abs(y).sum())


def build():
    h = pd.read_parquet(RAW / "hourly.parquet")
    h = h[~h.station_complex_id.astype(str).str.startswith("TRAM")]
    h["date"] = h.transit_timestamp.dt.normalize()
    h["sid"] = h.station_complex_id.astype(str)
    d = h.groupby(["sid", "date"]).r.sum().rename("y").reset_index()
    # complete grid (missing station-days = 0 entries are real closures or data gaps; keep NaN to skip)
    full = pd.MultiIndex.from_product([d.sid.unique(), pd.date_range(d.date.min(), d.date.max())], names=["sid", "date"])
    d = d.set_index(["sid", "date"]).reindex(full).reset_index()
    # hourly profile per station x daytype (last 12 months) for the dashboard
    recent = h[h.date >= h.date.max() - pd.Timedelta(days=365)].copy()
    recent["t"] = np.where(recent.date.dt.dayofweek < 5, 0, np.where(recent.date.dt.dayofweek == 5, 1, 2))
    prof = recent.groupby(["sid", "t", recent.transit_timestamp.dt.hour]).r.sum()
    prof = (prof / prof.groupby(level=[0, 1]).transform("sum")).rename("share").reset_index()
    prof.to_parquet(PROC / "station_hour_profile.parquet")
    w = json.loads((RAW / "weather.json").read_text())["daily"]
    wx = pd.DataFrame(w).rename(columns={"time": "date"})
    wx["date"] = pd.to_datetime(wx.date)
    return d, wx


def feats(d, wx):
    d = d.sort_values(["sid", "date"]).copy()
    g = d.groupby("sid").y
    for k in (7, 14, 21, 28, 364):
        d[f"lag{k}"] = g.shift(k)
    d["sn4"] = d[["lag7", "lag14", "lag21", "lag28"]].mean(1)       # seasonal naive (4 same weekdays)
    d["roll28"] = g.transform(lambda s: s.shift(7).rolling(28, min_periods=14).mean())
    d["dow"] = d.date.dt.dayofweek
    d["doy"] = d.date.dt.dayofyear
    d["month"] = d.date.dt.month
    d["hol"] = d.date.isin(HOLIDAYS).astype(int)
    d["hol_adj"] = (d.date - pd.Timedelta(days=1)).isin(HOLIDAYS).astype(int) | (d.date + pd.Timedelta(days=1)).isin(HOLIDAYS).astype(int)
    d["xmas"] = ((d.date.dt.month == 12) & (d.date.dt.day >= 22)) | ((d.date.dt.month == 1) & (d.date.dt.day <= 2))
    d["xmas"] = d.xmas.astype(int)
    d = d.merge(wx, on="date", how="left")
    d["sid_cat"] = d.sid.astype("category")
    return d


F = ["sid_cat", "lag7", "lag14", "lag21", "lag28", "lag364", "sn4", "roll28", "dow", "doy", "month", "hol", "hol_adj", "xmas",
     "precipitation_sum", "snowfall_sum", "temperature_2m_max", "temperature_2m_min"]


def main():
    d, wx = build()
    d = feats(d, wx)
    d = d[d.lag28.notna() & d.y.notna()]
    cut = d.date.max() - pd.Timedelta(days=91)
    tr, te = d[d.date <= cut], d[d.date > cut]
    params = dict(objective="l1", learning_rate=0.05, num_leaves=63, min_data_in_leaf=50, feature_fraction=0.9, verbose=-1, seed=3)
    # target as ratio to roll28 makes one model fit all station sizes
    def fit(df):
        y = df.y / df.roll28.clip(lower=50)
        return lgb.train(params, lgb.Dataset(df[F], y, categorical_feature=["sid_cat"]), 500)
    m = fit(tr)
    p = m.predict(te[F]) * te.roll28.clip(lower=50)
    res = {
        "holdout": f"{te.date.min():%b %d, %Y} – {te.date.max():%b %d, %Y}",
        "wape_model": wape(te.y, p), "wape_same_day_last_week": wape(te.y, te.lag7.fillna(te.sn4)),
        "wape_seasonal_naive_4wk": wape(te.y, te.sn4), "n_station_days": int(len(te)), "n_stations": int(te.sid.nunique()),
    }
    sys_te = te.assign(p=p).groupby("date")[["y", "p", "lag7"]].sum()
    res["wape_system_model"] = wape(sys_te.y, sys_te.p)
    res["wape_system_lastweek"] = wape(sys_te.y, sys_te.lag7)
    print(json.dumps(res, indent=1))

    # in-sample-free residuals for all of 2026: rolling-origin = model trained up to 2025-12-31
    m26 = fit(d[d.date < "2026-01-01"])
    d26 = d[d.date >= "2026-01-01"].copy()
    d26["pred"] = m26.predict(d26[F]) * d26.roll28.clip(lower=50)
    d26["resid"] = d26.y - d26.pred
    d26["pct"] = d26.resid / d26.pred.clip(lower=200)
    d26.to_parquet(PROC / "forecast_2026.parquet")
    sysd = d26.groupby("date")[["y", "pred"]].sum().reset_index()
    sysd["y"] = sysd.y.round(); sysd["pred"] = sysd.pred.round()
    res["system_daily_2026"] = [{"d": f"{r.date:%Y-%m-%d}", "y": int(r.y), "p": int(r.pred)} for r in sysd.itertuples()]
    res["holdout_daily"] = [{"d": f"{i:%Y-%m-%d}", "y": int(r.y), "p": int(r.p), "lw": int(r.lag7)} for i, r in sys_te.iterrows()]
    (PROC / "forecast_metrics.json").write_text(json.dumps(res))
    # next-week forecast for each station (for the dashboard): use last known lags
    return res


if __name__ == "__main__":
    main()
