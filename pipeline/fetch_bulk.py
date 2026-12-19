"""Parallel CSV paging for big datasets (OD flows, hourly ridership)."""
import io
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from soda import RAW, S

PAGE = 200_000


def page(ds, select, where, off, group=None):
    p = {"$select": select, "$where": where, "$limit": PAGE, "$offset": off, "$order": ":id" if not group else group}
    if group:
        p["$group"] = group
    for a in range(8):
        try:
            r = S.get(f"https://data.ny.gov/resource/{ds}.csv", params=p, timeout=900)
            if r.status_code == 200:
                return pd.read_csv(io.StringIO(r.text))
            err = r.text[:200]
        except Exception as e:
            err = str(e)
        print(f"  retry {off} {err}", flush=True)
        time.sleep(5 * (a + 1))
    raise RuntimeError(off)


def bulk(ds, select, where, total, name, group=None, workers=6):
    out = RAW / f"{name}.parquet"
    if out.exists():
        print("cached", name)
        return
    offs = list(range(0, total, PAGE))
    t0, parts = time.time(), []
    with ThreadPoolExecutor(workers) as ex:
        for i, df in enumerate(ex.map(lambda o: page(ds, select, where, o, group), offs)):
            parts.append(df)
            print(f"  {name} page {i+1}/{len(offs)} ({time.time()-t0:.0f}s)", flush=True)
    df = pd.concat(parts, ignore_index=True)
    df.to_parquet(out)
    print(name, df.shape, f"{time.time()-t0:.0f}s")


if __name__ == "__main__":
    which = sys.argv[1]
    if which == "od":
        # OD estimates: Oct 2025, avg riders per (origin, dest, day_of_week, hour)
        bulk("y2qv-fytt",
             "origin_station_complex_id,destination_station_complex_id,day_of_week,hour_of_day,estimated_average_ridership",
             "month=10", 10_400_000, "od_2025_10")


def hourly(start="2023-01-02", end="2026-12-19"):
    """Station-complex hourly entries, summed over payment/fare classes, fetched week by week."""
    out = RAW / "hourly.parquet"
    if out.exists():
        print("cached hourly"); return
    weeks = pd.date_range(start, end, freq="7D")
    def one(w0):
        w1 = w0 + pd.Timedelta(days=7)
        ds = "wujg-7c2s" if w0.year < 2025 else "5wq4-mkjj"
        where = f"transit_timestamp>='{w0:%Y-%m-%d}' AND transit_timestamp<'{min(w1, pd.Timestamp('2025-01-01')) if w0.year < 2025 else w1:%Y-%m-%d}'"
        df = page(ds, "station_complex_id,transit_timestamp,sum(ridership) as r", where, 0,
                  group="station_complex_id,transit_timestamp")
        if w0.year < 2025 and w1 > pd.Timestamp("2025-01-01"):
            df2 = page("5wq4-mkjj", "station_complex_id,transit_timestamp,sum(ridership) as r",
                       f"transit_timestamp>='2025-01-01' AND transit_timestamp<'{w1:%Y-%m-%d}'", 0,
                       group="station_complex_id,transit_timestamp")
            df = pd.concat([df, df2])
        return df
    t0, parts = time.time(), []
    with ThreadPoolExecutor(4) as ex:
        for i, df in enumerate(ex.map(one, weeks)):
            parts.append(df)
            if i % 10 == 0:
                print(f"  hourly week {i+1}/{len(weeks)} ({time.time()-t0:.0f}s)", flush=True)
    df = pd.concat(parts, ignore_index=True)
    df["transit_timestamp"] = pd.to_datetime(df["transit_timestamp"])
    df.to_parquet(out)
    print("hourly", df.shape)


if __name__ == "__main__" and sys.argv[1] == "hourly":
    hourly()
