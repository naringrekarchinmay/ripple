// Pure model code shared by the page and the parity test: TF-IDF + logistic regression, LightGBM trees,
// station/direction parsing and the rider-exposure arithmetic. No DOM access here.

// ---------- text classifier (mirrors sklearn TfidfVectorizer(ngram 1-2, sublinear_tf) + LogisticRegression) ----------
const TOKEN = /\b\w\w+\b/gu;
export function tfidf(x, idf) {
  const toks = (x.toLowerCase().match(TOKEN) || []);
  const grams = [...toks];
  for (let i = 0; i + 1 < toks.length; i++) grams.push(toks[i] + ' ' + toks[i + 1]);
  const tf = new Map();
  for (const g of grams) if (g in idf) tf.set(g, (tf.get(g) || 0) + 1);
  let norm = 0;
  const w = new Map();
  for (const [g, c] of tf) { const v = (1 + Math.log(c)) * idf[g]; w.set(g, v); norm += v * v; }
  norm = Math.sqrt(norm) || 1;
  for (const [g, v] of w) w.set(g, v / norm);
  return w;
}
export function classify(x, m) {
  const w = tfidf(x, m.idf);
  const z = m.intercept.slice();
  for (const [g, v] of w) { const c = m.coef[g]; if (c) for (let k = 0; k < z.length; k++) z[k] += c[k] * v; }
  const mx = Math.max(...z), e = z.map(v => Math.exp(v - mx)), s = e.reduce((a, b) => a + b, 0);
  const p = e.map(v => v / s);
  const i = p.indexOf(Math.max(...p));
  return { label: m.classes[i], p: p[i], probs: Object.fromEntries(m.classes.map((c, k) => [c, p[k]])) };
}

// ---------- LightGBM tree ensemble (slimmed dump: [feature, threshold|cats, default_left, left, right] | leaf) ----------
export function gbm(trees, X) {
  let s = 0;
  for (const t of trees) {
    let n = t;
    while (Array.isArray(n)) {
      const [f, thr, dl, l, r] = n, v = X[f];
      let left;
      if (v === null || v === undefined || Number.isNaN(v)) left = !!dl;
      else if (Array.isArray(thr)) left = thr.includes(Math.round(v));
      else left = v <= thr;
      n = left ? l : r;
    }
    s += n;
  }
  return s;
}

export function durationFeatures(m, a) {
  // a: {cause, severity, status, routes[], loc_type, dir, date(Date), text}
  const X = [];
  const push = v => X.push(v);
  const idx = (arr, v, dflt) => { const i = arr.indexOf(v); return i < 0 ? dflt : i; };
  push(idx(m.causes, a.cause, m.causes.length));
  push(idx(m.sevs, a.severity, 1));
  for (const s of m.status) push(a.status.some(x => x.includes(s)) ? 1 : 0);   // substring, as pandas str.contains
  for (const r of m.routes) push(a.routes.includes(r) ? 1 : 0);
  push(a.routes.length);
  push(idx(m.loct, a.loc_type, 4));
  push(a.dir === 'both' || a.dir === 'unknown' ? 1 : 0);
  const d = a.date;
  push(d.getHours() + d.getMinutes() / 60);
  push((d.getDay() + 6) % 7);
  push(d.getMonth() + 1);
  const txt = a.text.toLowerCase();
  for (const p of Object.values(m.text_flags)) push(txt.includes(p) ? 1 : 0);
  push(txt.length);
  return X;
}
export const predictDuration = (m, a) => Math.max(3, Math.expm1(gbm(m.trees, durationFeatures(m, a))));

// ---------- station + direction parsing (mirrors pipeline/locate.py) ----------
const ABBR = [[/\bstreet\b/g, 'st'], [/\bavenue\b/g, 'av'], [/\bave\b/g, 'av'], [/\bboulevard\b/g, 'blvd'], [/\bparkway\b/g, 'pkwy'],
  [/\bsquare\b/g, 'sq'], [/\bplace\b/g, 'pl'], [/\broad\b/g, 'rd'], [/\bcenter\b/g, 'ctr'], [/\bjunction\b/g, 'jct'], [/\bhighway\b/g, 'hwy'],
  [/\bsts\b/g, 'st'], [/\b(\d+)(?:st|nd|rd|th)\b/g, '$1'], [/\bstation\b/g, '']];
export function norm(s) {
  s = s.toLowerCase().replace(/–/g, '-').replace(/\//g, ' ');
  for (const [a, b] of ABBR) s = s.replace(a, b);
  return s.replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
}
const GENERIC = new Set(['st', 'av', 'sq', 'pl', 'rd', 'blvd', 'pkwy', 'ctr', 'jct', 'hwy', 'the', 'of', 'and']);
const STOP = String.raw`(?=\s+(?:while|after|as|due|because|so|until|for|in both|and we|where|when|to allow|following)\b|[.,;:!?(]|$)`;
const P_BETWEEN = new RegExp(String.raw`\bbetween\s+(.+?)\s+and\s+(.+?)` + STOP, 'i');
const P_FROM = new RegExp(String.raw`\bfrom\s+(.+?)\s+to\s+(.+?)` + STOP, 'i');
const P_AT = new RegExp(String.raw`\b(?:at|near|approaching|leaving|outside|entering|bypassing|bypass|skipping|skip)\s+(?:the\s+)?(.+?)` + STOP, 'gi');
const P_CLAUSE = /\b(?:while|after|due to|because of|following)\b(.*)/i;

export const ALIAS = { '6X': '6', '7X': '7', FX: 'F', S: 'GS', SR: 'H', SF: 'FS', SIR: 'SI' };
const ROUTE_RE = /\b(6X|7X|FX|SIR|[1-7]|[ABCDEFGJLMNQRWZ]|S)\b/g;
export function routesIn(text) {
  // routes are named before "train(s)" / "service" / "line", e.g. "Uptown 4 5 trains", "No E F service"
  const out = [];
  const re = /((?:\b(?:6X|7X|FX|SIR|[1-7]|[ABCDEFGJLMNQRWZ]|S)\b[\s,/&and]*)+)\s*(?:trains?|service|line|shuttle)/g;
  let m;
  while ((m = re.exec(text))) for (const r of m[1].match(ROUTE_RE) || []) out.push(ALIAS[r] || r);
  return [...new Set(out)];
}

export function makeMatcher(routeStops) {
  const variantsOf = new Map();
  for (const list of Object.values(routeStops)) for (const [sid, name] of list) {
    if (variantsOf.has(sid)) continue;
    const parts = [name, ...name.split(/\s*-\s*/).filter(p => p.length > 3)];
    variantsOf.set(sid, { name, v: [...new Set(parts.map(norm))] });
  }
  return function match(text, routes) {
    if (!text) return null;
    const q = norm(text.split(/\s+(?:and|then|or)\s+/)[0]);
    if (!q || q.length < 2) return null;
    const ids = new Set();
    for (const r of routes) for (const [sid] of routeStops[r] || []) ids.add(sid);
    const pool = ids.size ? [...ids] : [...variantsOf.keys()];
    const qn = new Set(q.match(/\d+/g) || []), qw = new Set(q.split(' ').filter(w => !GENERIC.has(w) && !/^\d+$/.test(w)));
    let best = null, bs = 0;
    for (const sid of pool) {
      const e = variantsOf.get(sid); if (!e) continue;
      for (const v of e.v) {
        if (v === q) return sid;
        const vn = new Set(v.match(/\d+/g) || []);
        if ([...qn].some(n => !vn.has(n))) continue;
        const vw = new Set(v.split(' ').filter(w => !GENERIC.has(w) && !/^\d+$/.test(w)));
        const shared = [...qw].filter(w => vw.has(w)).length;
        if (!shared && !(qw.size === 0 && qn.size)) continue;
        const score = (shared + qn.size) / (Math.max(qw.size, vw.size) + qn.size || 1);
        if (score > bs) { bs = score; best = sid; }
      }
    }
    return bs >= 0.5 ? best : null;
  };
}

function patterns(h) {
  let m = P_BETWEEN.exec(h); if (m) return ['between', m[1], m[2]];
  P_AT.lastIndex = 0; m = P_AT.exec(h); if (m) return ['at', m[1], ''];
  return null;
}
export function locate(header, routes, match) {
  const h = (header || '').replace(/\n/g, ' ');
  const cands = [];
  const c = P_CLAUSE.exec(h); if (c) { const g = patterns(c[1]); if (g) cands.push(g); }
  let m = P_BETWEEN.exec(h); if (m) cands.push(['between', m[1], m[2]]);
  P_AT.lastIndex = 0; while ((m = P_AT.exec(h))) cands.push(['at', m[1], '']);
  m = P_FROM.exec(h); if (m) cands.push(['segment', m[1], m[2]]);
  for (const [t, a, b] of cands) {
    const s1 = a ? match(a, routes) : null, s2 = b ? match(b, routes) : null;
    if (t === 'between' || t === 'segment') { if (s1 && s2) return [t, s1, s2]; if (s1 || s2) return ['at', s1 || s2, null]; continue; }
    if (s1) return ['at', s1, null];
  }
  return ['none', null, null];
}

const BORO = { manhattan: 'M', bronx: 'Bx', brooklyn: 'Bk', queens: 'Q', 'staten island': 'SI' };
export function direction(header, routes, terminals, termBoro) {
  const h = (header || '').toLowerCase();
  if (h.includes('both directions')) return 'both';
  if (/\b(uptown|northbound)\b/.test(h)) return 0;
  if (/\b(downtown|southbound)\b/.test(h)) return 1;
  const m = /([a-z0-9][\w .'/&-]{1,45}?)-bound/i.exec(header || '');
  if (!m) return 'unknown';
  const q = norm(m[1]);
  const votes = [0, 0];
  for (const r of routes) {
    for (const d of ['0', '1']) {
      if (BORO[q]) { const b = termBoro[r]?.[d] || {}; const tot = Object.values(b).reduce((x, y) => x + y, 0) || 1; votes[+d] += (b[BORO[q]] || 0) / tot; }
      else if ((terminals[r]?.[d] || []).some(n => n.includes(q) || q.includes(n))) votes[+d] += 1;
    }
  }
  return votes[0] === votes[1] ? 'unknown' : votes[0] > votes[1] ? 0 : 1;
}

// ---------- rider exposure (mirrors pipeline/impact.py Engine.impact) ----------
export function windowHours(date, minutes) {
  const w = new Array(24).fill(0);
  let h = date.getHours() + date.getMinutes() / 60, rem = minutes / 60;
  while (rem > 1e-9) { const hh = Math.floor(h) % 24, step = Math.min(rem, Math.floor(h) + 1 - h); w[hh] += step; rem -= step; h += step; }
  return w;
}
export function exposure(T, a) {
  // a: {routes, dirs, loc_type, s1, s2, date, minutes, severity}
  const t = a.date.getDay() === 0 ? 2 : a.date.getDay() === 6 ? 1 : 0;
  const w = windowHours(a.date, a.minutes), sc = T.scale_now[String(t)] || 1, delay = T.delay[a.severity] ?? 5;
  let line = 0, direct = 0, rh = 0;
  for (const r of a.routes) for (const d of a.dirs) {
    const L = (T.U[`${r}|${d}`] || []).slice(t * 24, t * 24 + 24);
    if (!L.length) continue;
    const Lw = L.reduce((s, v, i) => s + v * w[i], 0);
    let Dw = 0;
    if (a.s1 && a.loc_type !== 'none') {
      const stops = [a.s1, a.s2].filter(Boolean);
      for (const s of stops) {
        const S = (T.S[`${r}|${d}|${s}`] || []).slice(t * 24, t * 24 + 24);
        Dw = Math.max(Dw, S.reduce((x, v, i) => x + v * w[i], 0));
      }
      rh += (Dw * delay + Math.max(Lw - Dw, 0) * T.knock_on * delay) / 60;
    } else rh += Lw * T.no_loc_share * delay / 60;
    line += Lw; direct += Dw;
  }
  return { riders: sc * line, direct: sc * direct, rh: sc * rh * T.k };
}
export function percentile(T, rh) {
  const p = T.rh_percentiles; let i = 0;
  while (i < p.length - 1 && p[i + 1] <= rh) i++;
  return i;
}
