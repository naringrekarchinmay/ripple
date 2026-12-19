"""Score the rule-based location + direction parser against Claude's labels."""
import json
from pathlib import Path

import pandas as pd

pd.set_option("future.infer_string", False)
from locate import locate, direction, match, tables  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "data/labels"


def run(verbose=False):
    rows = []
    for f in sorted(LAB.glob("labels_*.jsonl")):
        rows += [json.loads(l) for l in open(f) if l.strip()]
    lab = pd.DataFrame(rows).drop_duplicates("id")
    ev = pd.read_parquet(ROOT / "data/processed/events.parquet")[["event_id", "first_header", "first_routes", "routes"]]
    df = lab.merge(ev, left_on="id", right_on="event_id")
    _, _, names = tables()
    res = {"n": 0, "loc_eval": 0, "loc_hit": 0, "loc_found_rate": 0, "dir_eval": 0, "dir_hit": 0}
    bad = []
    for r in df.itertuples():
        routes = tuple(x for x in r.first_routes if x) or tuple(r.routes)
        t, s1, s2 = locate(r.first_header, routes)
        res["n"] += 1
        # location: compare to Claude's loc1 matched with the same matcher (station identity, not spelling)
        if r.loc_type in ("at", "near", "between", "segment") and r.loc1:
            gold = {match(r.loc1, routes)} | ({match(r.loc2, routes)} if r.loc2 else set())
            gold.discard(None)
            if gold:
                res["loc_eval"] += 1
                got = {s1, s2} - {None}
                if got & gold:
                    res["loc_hit"] += 1
                elif len(bad) < 25:
                    bad.append((r.first_header[:110], r.loc1, r.loc2, names.get(s1), names.get(s2)))
        d = direction(r.first_header, routes)
        gd = r.direction
        if gd in ("north", "south", "both"):
            res["dir_eval"] += 1
            pred = {0: "north", 1: "south", "both": "both", "unknown": "both"}[d]
            res["dir_hit"] += int(pred == gd)
    res["loc_accuracy"] = round(res["loc_hit"] / max(res["loc_eval"], 1), 3)
    res["dir_accuracy"] = round(res["dir_hit"] / max(res["dir_eval"], 1), 3)
    if verbose:
        for b in bad:
            print(b)
    return res


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), indent=1))
