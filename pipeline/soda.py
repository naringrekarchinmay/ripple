"""Minimal Socrata (data.ny.gov) client: paged SoQL queries -> parquet."""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import requests

BASE = "https://data.ny.gov/resource"
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
S = requests.Session()


def query(dataset: str, params: dict, timeout: int = 600, retries: int = 5) -> list[dict]:
    url = f"{BASE}/{dataset}.json"
    for attempt in range(retries):
        try:
            r = S.get(url, params=params, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            msg = r.text[:300]
        except requests.RequestException as e:  # network hiccup
            msg = str(e)
        wait = 5 * (attempt + 1)
        print(f"  retry {attempt+1} {dataset} in {wait}s: {msg}")
        time.sleep(wait)
    raise RuntimeError(f"failed {dataset} {params}")


def fetch_all(dataset: str, params: dict | None = None, page: int = 50000,
              order: str | None = None, name: str | None = None, force: bool = False) -> pd.DataFrame:
    """Page through a SoQL query and cache the result as parquet."""
    name = name or dataset
    out = RAW / f"{name}.parquet"
    if out.exists() and not force:
        return pd.read_parquet(out)
    params = dict(params or {})
    if order:
        params["$order"] = order
    rows, off = [], 0
    t0 = time.time()
    while True:
        p = {**params, "$limit": page, "$offset": off}
        chunk = query(dataset, p)
        rows.extend(chunk)
        off += len(chunk)
        print(f"  {name}: {off:,} rows ({time.time()-t0:.0f}s)", flush=True)
        if len(chunk) < page:
            break
    df = pd.DataFrame(rows)
    for c in df.columns:  # drop nested geo objects
        if df[c].map(lambda v: isinstance(v, (dict, list))).any():
            df = df.drop(columns=c)
    df.to_parquet(out)
    return df
