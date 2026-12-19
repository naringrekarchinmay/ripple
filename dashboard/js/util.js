// Shared helpers: data loading, formatting, colour, small SVG utilities.
export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];

const cache = new Map();
export function load(name) {
  if (!cache.has(name)) {
    const get = (n) => fetch(`data/${name}`).then(r => { if (!r.ok) throw new Error(name); return r.json(); })
      .catch(e => n > 0 ? new Promise(res => setTimeout(res, 400 * (4 - n))).then(() => get(n - 1)) : Promise.reject(e));
    cache.set(name, get(3));
  }
  return cache.get(name);
}

export const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const fmt = n => Math.round(n).toLocaleString('en-US');
export function short(n, d = 1) {
  const a = Math.abs(n);
  if (a >= 1e6) return (n / 1e6).toFixed(a >= 1e8 ? 0 : d) + 'M';
  if (a >= 1e4) return Math.round(n / 1e3) + 'k';
  if (a >= 1e3) return (n / 1e3).toFixed(1).replace(/\.0$/, '') + 'k';
  return String(Math.round(n));
}
export const pct = (x, d = 0) => (x * 100).toFixed(d) + '%';
export const signed = (x, d = 0) => (x >= 0 ? '+' : '−') + Math.abs(x * 100).toFixed(d) + '%';
export const hourLabel = h => h === 0 ? '12 am' : h < 12 ? `${h} am` : h === 12 ? '12 pm' : `${h - 12} pm`;
export function dur(m) {
  m = Math.round(m);
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60), r = m % 60;
  return r ? `${h} h ${r} min` : `${h} h`;
}

let probe;
// Resolve a custom property (which may use light-dark()) to a concrete rgb() string.
export function css(v) {
  if (!probe) { probe = document.createElement('span'); probe.style.display = 'none'; document.body.appendChild(probe); }
  probe.style.color = `var(${v})`;
  return getComputedStyle(probe).color;
}
export function rgb(hex) {
  const c = document.createElement('canvas').getContext('2d');
  c.fillStyle = hex; const h = c.fillStyle;
  if (h.startsWith('#')) return [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const m = h.match(/\d+(\.\d+)?/g); return m ? m.slice(0, 3).map(Number) : [0, 0, 0];
}
export const isDark = () => {
  const t = document.documentElement.dataset.theme;
  return t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
};
// sequential heat ramp amber -> vermilion -> crimson, t in [0,1]
export function heat(t) {
  const stops = isDark()
    ? [[74, 52, 16], [201, 138, 0], [240, 85, 42], [216, 38, 79]]
    : [[255, 225, 166], [255, 176, 0], [242, 71, 28], [158, 11, 59]];
  t = Math.max(0, Math.min(1, t)) * (stops.length - 1);
  const i = Math.min(Math.floor(t), stops.length - 2), f = t - i;
  return stops[i].map((v, k) => Math.round(v + (stops[i + 1][k] - v) * f));
}
export const heatCss = t => `rgb(${heat(t).join(',')})`;

// Route bullet colours from the published GTFS (functional line identity only).
export const ROUTE_COLOR = {
  '1': '#D82233', '2': '#D82233', '3': '#D82233', '4': '#009952', '5': '#009952', '6': '#009952', '7': '#9A38A1',
  A: '#0062CF', C: '#0062CF', E: '#0062CF', B: '#EB6800', D: '#EB6800', F: '#EB6800', M: '#EB6800', G: '#799534',
  J: '#8E5C33', Z: '#8E5C33', L: '#7C858C', N: '#F6BC26', Q: '#F6BC26', R: '#F6BC26', W: '#F6BC26',
  GS: '#7C858C', FS: '#7C858C', H: '#7C858C', SI: '#08179C', S: '#7C858C'
};
const DARK_TEXT = new Set(['N', 'Q', 'R', 'W', 'L']);
export const ROUTE_LABEL = { GS: 'S', FS: 'S', H: 'S', SI: 'SIR' };
export function bullet(r) {
  const c = ROUTE_COLOR[r] || '#808183';
  return `<span class="bullet${DARK_TEXT.has(r) ? ' dark' : ''}" style="background:${c}" title="${esc(r)}">${esc(ROUTE_LABEL[r] || r)}</span>`;
}
export const bullets = rs => `<span class="bullets">${[...new Set(rs)].map(bullet).join('')}</span>`;

export const CAUSE_COLOR = {
  signals: 'var(--verm)', brakes_activated: 'var(--ink-2)', train_mechanical: 'var(--ink-2)', medical: 'var(--ink-3)',
  police: 'var(--ink-3)', other: 'var(--ink-3)', fire_smoke_debris: 'var(--ink-3)', track: 'var(--ink-3)',
  person_on_track: 'var(--ink-3)', weather: 'var(--ink-3)', power: 'var(--ink-3)', crew: 'var(--ink-3)'
};
export const CAUSE_LABEL = {
  signals: 'Signals & switches', train_mechanical: 'Train mechanical', brakes_activated: 'Brakes activated',
  police: 'Police activity', medical: 'Sick or injured rider', person_on_track: 'Person on tracks',
  fire_smoke_debris: 'Fire, smoke & debris', track: 'Track work & defects', power: 'Power', crew: 'Crew shortage',
  weather: 'Weather', other: 'Other'
};

// SVG helpers
export const NS = 'http://www.w3.org/2000/svg';
export function lin(d0, d1, r0, r1) { const k = (r1 - r0) / ((d1 - d0) || 1); const f = v => r0 + (v - d0) * k; f.inv = y => d0 + (y - r0) / k; return f; }
export function ticks(max, n = 4) {
  const raw = max / n, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map(s => s * mag).find(s => s >= raw);
  const out = []; for (let v = 0; v <= max + 1e-9; v += step) out.push(v); return out;
}
export function observe(el, draw) {
  let w = 0;
  const ro = new ResizeObserver(() => { const nw = el.clientWidth || el.parentElement.clientWidth; if (nw && Math.abs(nw - w) > 2) { w = nw; draw(nw); } });
  ro.observe(el.parentElement);
  return ro;
}

const tipEl = () => document.getElementById('tip');
export function tip(html, ev) {
  const t = tipEl(); if (!t) return;
  if (!html) { t.classList.remove('on'); return; }
  t.innerHTML = html; t.classList.add('on');
  const x = Math.min(ev.clientX + 14, innerWidth - t.offsetWidth - 8), y = Math.min(ev.clientY + 14, innerHeight - t.offsetHeight - 8);
  t.style.left = x + 'px'; t.style.top = y + 'px';
}

export const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
