"""Apply location + direction parsing to every event."""
import time
import pandas as pd
from locate import locate, direction, tables

PROC = "../data/processed/"
ev = pd.read_parquet(PROC + "events.parquet")
t0 = time.time()
out = []
for i, r in enumerate(ev.itertuples()):
    routes = tuple(x for x in r.first_routes if x) or tuple(r.routes)
    t, s1, s2 = locate(r.first_header, routes)
    d = direction(r.first_header, routes)
    out.append((r.event_id, t, s1, s2, str(d), " ".join(routes)))
    if i % 20000 == 0:
        print(i, f"{time.time()-t0:.0f}s", flush=True)
loc = pd.DataFrame(out, columns=["event_id", "loc_type", "stop1", "stop2", "dir", "loc_routes"])
loc.to_parquet(PROC + "event_locations.parquet")
print(loc.loc_type.value_counts(normalize=True).round(3))
print(loc.dir.value_counts(normalize=True).round(3))
