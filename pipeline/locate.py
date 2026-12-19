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
P_AT = re.compile(r"\b(?:at|near|approaching|leaving|outside|entering|bypassing|bypass|skipping|skip)\s+(?:the\s+)?(.+?)" + STOPWORDS, re.I)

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


NUM = re.compile(r"\d+")
GENERIC = {"st", "av", "sq", "pl", "rd", "blvd", "pkwy", "ctr", "jct", "hwy", "the", "of", "and"}


def match(text: str, routes, threshold: int = 86):
    """Station id for a station mention, constrained to the alert's routes.
    Exact normalized name first; then fuzzy, but numbers in the mention must appear in the candidate
    and at least one distinctive word must be shared (prevents 'Jamaica-179 St' -> 'Smith-9 Sts')."""
    if not text:
        return None
    q = norm(re.split(r"\s+(?:and|then|or)\s+", text)[0])
    if not q or len(q) < 2:
        return None
    cand = candidates(tuple(routes))
    exact = [k for k, v in cand.items() if v == q]
    if exact:
        return exact[0].split("|")[0]
    qn = set(NUM.findall(q))
    qw = {w for w in q.split() if w not in GENERIC and not w.isdigit()}
    def ok(v):
        vn = set(NUM.findall(v))
        if qn and not qn <= vn:
            return False
        vw = {w for w in v.split() if w not in GENERIC and not w.isdigit()}
        return bool(qw & vw) or (not qw and qn and qn <= vn)
    pool = {k: v for k, v in cand.items() if ok(v)}
    if not pool:
        return None
    best = process.extractOne(q, pool, scorer=fuzz.token_set_ratio)
    if best and best[1] >= threshold:
        return best[2].split("|")[0]
    return None


P_CLAUSE = re.compile(r"\b(?:while|after|due to|because of|following)\b(.*)", re.I)


def _patterns(h):
    m = P_BETWEEN.search(h)
    if m:
        return "between", m.group(1), m.group(2)
    m = P_AT.search(h)
    if m:
        return "at", m.group(1), ""
    return None


def extract(header: str):
    """(loc_type, loc1_text, loc2_text): the incident clause ('while/after ... at X') wins over the service span."""
    h = header.replace("\n", " ") if isinstance(header, str) else ""
    c = P_CLAUSE.search(h)
    if c:
        got = _patterns(c.group(1))
        if got:
            return got
    got = _patterns(h)
    if got:
        return got
    m = P_FROM.search(h)
    if m:
        return "segment", m.group(1), m.group(2)
    return "none", "", ""


def candidates_text(header):
    """Location readings in priority order: incident clause, whole header, service span."""
    h = header.replace("\n", " ") if isinstance(header, str) else ""
    out = []
    c = P_CLAUSE.search(h)
    if c:
        g = _patterns(c.group(1))
        if g:
            if g[0] == "between" and g[2]:
                g = (g[0], g[1], re.split(r"\s+and\s+", g[2])[-1])
            out.append(g)
    for p, t in ((P_BETWEEN, "between"), (P_AT, "at")):
        for m in p.finditer(h):
            b = m.group(2) if t == "between" else ""
            out.append((t, m.group(1), re.split(r"\s+and\s+", b)[-1] if b else ""))
    m = P_FROM.search(h)
    if m:
        out.append(("segment", m.group(1), m.group(2)))
    return out


def locate(header: str, routes):
    area = False
    for t, a, b in candidates_text(header):
        s1 = match(a, routes) if a else None
        s2 = match(b, routes) if b else None
        if t in ("between", "segment"):
            if s1 and s2:
                return t, s1, s2
            if s1 or s2:
                return "at", s1 or s2, None
            area = area or t == "between"
            continue
        if s1:
            return "at", s1, None
    return ("area" if area else "none"), None, None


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
