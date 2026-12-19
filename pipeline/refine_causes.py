"""Refine each disruption's cause from its later updates (reporting only; models keep the first-alert cause).

Alerts often post before the cause is known ("investigating why a train's brakes activated") and name it later
("someone was struck by a train"). For events whose first-alert cause is uninformative, the classifier is re-run on
the text of the later updates; a confident, specific answer replaces it. Planned special events (parades, marathons)
named anywhere in the chain are marked planned.
"""
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("future.infer_string", False)
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data/processed"

from classify import load, model  # noqa: E402

VAGUE = {"brakes_activated", "other", "train_mechanical"}
EVENT = r"parade|marathon|championship|new year's eve|street fair|fireworks|concert|un general assembly"


def main():
    df = load()
    m = model().fit(df.x, df.cause.astype(object).values)
    a = pd.read_parquet(ROOT / "data/raw/alerts.parquet")
    a["update_number"] = a.update_number.astype(int)
    a = a.sort_values(["event_id", "update_number"])
    a["t"] = (a.header.fillna("") + " " + a.description.fillna("")).str.replace(r"\s+", " ", regex=True)
    later = a[a.update_number > 0].groupby("event_id").t.agg(lambda s: " ".join(s)[:1500])
    whole = a.groupby("event_id").t.agg(" ".join)
    cls = pd.read_parquet(PROC / "event_classes.parquet")
    cls["cause_final"] = cls.cause
    cand = cls[cls.cause.isin(VAGUE) & cls.event_id.isin(later.index)]
    x = later.loc[cand.event_id].str.lower().astype(object).values
    p = m.predict_proba(x)
    best = np.array(m.classes_)[p.argmax(1)]
    conf = p.max(1)
    take = (conf >= 0.8) & ~np.isin(best, list(VAGUE)) & (best != "planned_work")
    cls.loc[cand.index[take], "cause_final"] = best[take]
    ev_flag = whole.str.lower().str.contains(EVENT, regex=True)
    cls["planned_event"] = cls.event_id.map(ev_flag).fillna(False).astype(bool)
    cls.to_parquet(PROC / "event_classes.parquet")
    changed = cls[cls.cause_final != cls.cause]
    print(f"refined {len(changed)} of {len(cand)} vague causes; planned special events: {cls.planned_event.sum()}")
    print(pd.crosstab(changed.cause, changed.cause_final))


if __name__ == "__main__":
    main()
