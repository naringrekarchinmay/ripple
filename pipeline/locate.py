"""Find where an alert happened: extract station mentions and match them to GTFS stops on the alert's routes."""
from functools import lru_cache
from pathlib import Path
import re

import pandas as pd
from rapidfuzz import fuzz, process

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data/processed"

ALIAS = {"6X": "6", "7X": "7", "FX": "F", "S": "GS", "SR": "H", "SF": "FS", "SIR": "SI", "SI": "SI"}
STOPWORDS = r"(?=\s+(?:while|after|as|due|because|so|until|for|in both|and we|where|when|to allow|following)\b|[.,;:!?(]|$)"
P_BETWEEN = re.compile(r"\bbetween\s+(.+?)\s+and\s+(.+?)" + STOPWORDS, re.I)
P_FROM = re.compile(r"\bfrom\s+(.+?)\s+to\s+(.+?)" + STOPWORDS, re.I)
P_AT = re.compile(r"\b(?:at|near|approaching|leaving|outside|entering)\s+(?:the\s+)?(.+?)" + STOPWORDS, re.I)

ABBR = [(r"\bstreet\b", "st"), (r"\bavenue\b", "av"), (r"\bave\b", "av"), (r"\bboulevard\b", "blvd"),
        (r"\bparkway\b", "pkwy"), (r"\bsquare\b", "sq"), (r"\bplace\b", "pl"), (r"\broad\b", "rd"),
        (r"\bcenter\b", "ctr"), (r"\bjunction\b", "jct"), (r"\bhighway\b", "hwy"), (r"\bsts\b", "st"),
        (r"\b(\d+)(?:st|nd|rd|th)\b", r"\1"), (r"\bstation\b", "")]


def norm(s: str) -> str:
    s = s.lower().replace("–", "-").replace("/", " ")
    for a, b in ABBR:
        s = re.sub(a, b, s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


@lru_cache(None)
def tables():
    stops = pd.read_csv(ROOT / "data/raw/gtfs/stops.txt")
    stops = stops[stops.location_type == 1]
    edges = pd.read_parquet(PROC / "edges.parquet")
    route_stops = {}
    for r, g in edges.groupby("route"):
        route_stops[r] = set(g.stop) | set(g.to)
    variants = {}  # stop_id -> list of normalized name variants
    for sid, name in zip(stops.stop_id, stops.stop_name):
        parts = [name] + [p for p in re.split(r"\s*-\s*", name) if len(p) > 3]
        variants[sid] = sorted({norm(p) for p in parts})
    names = dict(zip(stops.stop_id, stops.stop_name))
    return route_stops, variants, names


@lru_cache(None)
def candidates(routes):
    route_stops, variants, _ = tables()
    ids = set()
    for r in routes:
        ids |= route_stops.get(ALIAS.get(r, r), set())
    if not ids:
        ids = set(variants)
    return {f"{sid}|{i}": v for sid in ids for i, v in enumerate(variants[sid])}


def match(text: str, routes, threshold: int = 82):
    if not text:
        return None
    q = norm(text)
    if not q or len(q) < 3:
        return None
    cand = candidates(tuple(routes))
    best = process.extractOne(q, cand, scorer=fuzz.WRatio)
    if best and best[1] >= threshold:
        return best[2].split("|")[0]
    return None


def extract(header: str):
    """Return (loc_type, loc1_text, loc2_text) using the first matching pattern."""
    h = header.replace("\n", " ") if isinstance(header, str) else ""
    m = P_BETWEEN.search(h)
    if m:
        return "between", m.group(1), m.group(2)
    m = P_AT.search(h)
    if m:
        return "at", m.group(1), ""
    m = P_FROM.search(h)
    if m:
        return "segment", m.group(1), m.group(2)
    return "none", "", ""


def locate(header: str, routes):
    t, a, b = extract(header)
    s1 = match(a, routes) if a else None
    s2 = match(b, routes) if b else None
    if t == "between" and not (s1 and s2):  # "between Queens and Manhattan" etc.
        t = "area" if not (s1 or s2) else "at"
        s1 = s1 or s2
        s2 = None
    if t == "at" and not s1:
        t = "none"
    return t, s1, s2


if __name__ == "__main__":
    tests = [
        ("There is no J train service between Chambers St and Broad St in both directions while we investigate why a train's brakes activated at Broad St.", ["J"]),
        ("Uptown 6 trains are delayed while we request EMS assistance for someone on a train at 33 St.", ["6"]),
        ("Downtown A D trains are running with delays while our track inspection train inspects tracks in Manhattan.", ["A", "D"]),
        ("Southbound A C trains are running on the D line from 59 St to W 4 St-Wash Sq while we address a switch problem at 59 St.", ["A", "C", "D"]),
        ("L trains are delayed in both directions while emergency teams respond to someone who was struck by a train at East 105 St.", ["L"]),
        ("Northbound R trains are running with delays after we investigated a report of someone being disruptive on a train at Atlantic Av-Barclays Ctr.", ["R"]),
    ]
    _, _, names = tables()
    for h, r in tests:
        t, a, b = locate(h, r)
        print(t, names.get(a), names.get(b), "|", h[:70])


BORO = {"manhattan": "M", "bronx": "Bx", "brooklyn": "Bk", "queens": "Q", "staten island": "SI"}
P_BOUND = re.compile(r"([A-Z0-9][\w .'/&-]{1,45}?)-bound", re.I)


@lru_cache(None)
def terminals():
    """route -> dir -> (set of normalized headsign/terminal names, borough counts)."""
    trips = pd.read_csv(ROOT / "data/raw/gtfs/trips.txt")
    st = pd.read_csv(ROOT / "data/raw/gtfs/stop_times.txt", usecols=["trip_id", "stop_id", "stop_sequence"])
    last = st.sort_values("stop_sequence").groupby("trip_id").stop_id.last().str[:-1]
    trips["term"] = trips.trip_id.map(last)
    stations = pd.read_parquet(ROOT / "data/raw/stations.parquet")
    boro = dict(zip(stations.gtfs_stop_id, stations.borough))
    _, variants, names = tables()
    out = {}
    for (r, d), g in trips.groupby(["route_id", "direction_id"]):
        r = ALIAS.get(r, r)
        e = out.setdefault(r, {}).setdefault(int(d), {"names": set(), "boro": {}})
        for hs in g.trip_headsign.dropna().unique():
            e["names"].add(norm(hs))
        for t, n in g.term.value_counts().items():
            for v in variants.get(t, []):
                e["names"].add(v)
            b = boro.get(t)
            e["boro"][b] = e["boro"].get(b, 0) + n
    return out


def direction(header: str, routes):
    h = header.lower() if isinstance(header, str) else ""
    if "both directions" in h:
        return "both"
    if re.search(r"\b(uptown|northbound)\b", h):
        return 0
    if re.search(r"\b(downtown|southbound)\b", h):
        return 1
    m = P_BOUND.search(header if isinstance(header, str) else "")
    if not m:
        return "unknown"
    q = norm(m.group(1))
    T = terminals()
    votes = {0: 0.0, 1: 0.0}
    for r in routes:
        r = ALIAS.get(r, r)
        for d, e in T.get(r, {}).items():
            if q in BORO:
                tot = sum(e["boro"].values()) or 1
                votes[d] += e["boro"].get(BORO[q], 0) / tot
            else:
                s = max((fuzz.WRatio(q, n) for n in e["names"]), default=0)
                votes[d] += s / 100 if s >= 80 else 0
    if votes[0] == votes[1]:
        return "unknown"
    return 0 if votes[0] > votes[1] else 1
