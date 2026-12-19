"""Collapse alert updates into one row per disruption event."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
PROC.mkdir(parents=True, exist_ok=True)

PLANNED = {"weekday-schedule", "weekend-schedule", "sunday-schedule", "saturday-schedule",
           "no-scheduled-service", "boarding-change", "special-notice", "station-notice",
           "planned-work", "information-outage"}


def build():
    a = pd.read_parquet(ROOT / "data/raw/alerts.parquet")
    a["date"] = pd.to_datetime(a["date"])
    a["update_number"] = a["update_number"].astype(int)
    a = a.sort_values(["event_id", "update_number", "date"])
    a["labels"] = a["status_label"].fillna("").str.split(r"\s*\|\s*")
    a["routes"] = a["affected"].fillna("").str.split(r"\s*\|\s*")
    g = a.groupby("event_id", sort=False)
    ev = pd.DataFrame({
        "start": g["date"].min(),
        "last_update": g["date"].max(),
        "n_updates": g.size(),
        "first_status": g["status_label"].first(),
        "first_header": g["header"].first(),
        "first_description": g["description"].first(),
        "last_header": g["header"].last(),
        "statuses": g["labels"].agg(lambda s: sorted({x for l in s for x in l if x})),
        "routes": g["routes"].agg(lambda s: sorted({x for l in s for x in l if x})),
        "first_routes": g["routes"].first(),
    }).reset_index()
    ev["duration_min"] = (ev["last_update"] - ev["start"]).dt.total_seconds() / 60
    first = ev["first_status"].fillna("").str.split(r"\s*\|\s*")
    ev["planned_status"] = first.map(lambda l: all(x in PLANNED for x in l if x) and any(l))
    ev["text"] = (ev["first_header"].fillna("") + " " + ev["first_description"].fillna("").str.slice(0, 300)).str.strip()
    ev.to_parquet(PROC / "events.parquet")
    return ev


if __name__ == "__main__":
    ev = build()
    print(ev.shape)
    print(ev.planned_status.value_counts())
    print(ev.duration_min.describe(percentiles=[.1, .25, .5, .75, .9, .99]))
    print((ev.n_updates == 1).mean())
