// Incident replay: isolate the disrupted lines, draw the trips that ran through the trouble, play the alerts.
import { load, $, esc, fmt, short, dur, bullets, rgb, heat, reduced } from './util.js';
import { palette } from './map.js';

const D = window.deck;

export async function replay() {
  const [incs, basemap, routes] = await Promise.all([load('incidents.json'), load('basemap.json'), load('routes.json')]);
  const list = $('#ilist'), el = $('#replayMap');
  incs.sort((a, b) => b.rh - a.rh);
  list.innerHTML = incs.map((x, i) => `<button type="button" role="option" data-i="${i}" id="incident-${esc(x.id)}">
    <span class="w">${esc(shortWhere(x))}</span><span class="rh">${short(x.rh)}<small>rider-hrs</small></span>
    <span class="d">${fmtDate(x.start)} · ${esc(x.cause_label)} · ${bullets(x.routes)}</span></button>`).join('');

  let colors = palette(), cur = null, t = 0, playing = false, last = 0, visible = false;
  const deckgl = new D.Deck({
    parent: el, views: new D.MapView({ repeat: false }), initialViewState: { longitude: -73.93, latitude: 40.72, zoom: 10.4 },
    controller: { scrollZoom: false, dragRotate: false, touchRotate: false, keyboard: false },
    getCursor: ({ isDragging }) => isDragging ? 'grabbing' : 'grab', layers: []
  });

  // spread geometry for the selected incident: distance of every affected-route vertex and trip end from the incident
  let S = null;
  const M = (p, q) => { const k = Math.cos(q[1] * Math.PI / 180); return Math.hypot((p[0] - q[0]) * 111320 * k, (p[1] - q[1]) * 110540); };
  function prep(x) {
    const on = new Set(x.routes);
    const paths = routes.filter(r => on.has(r.route));
    const c = x.loc[0] || (paths[0] ? paths[0].path[Math.floor(paths[0].path.length / 2)] : [-73.98, 40.75]);
    const lines = paths.map(r => ({ color: rgb(r.color), pts: r.path, d: r.path.map(p => M(p, c)) }));
    const ends = new Map();
    for (const a of x.arcs) for (const p of [[a[0], a[1]], [a[2], a[3]]]) { const k = p.join(','); ends.set(k, (ends.get(k) || 0) + a[4] / 2); }
    const dots = [...ends].map(([k, v]) => { const p = k.split(',').map(Number); return { p, v, d: M(p, c) }; });
    const maxD = Math.min(26000, Math.max(3000, ...lines.flatMap(l => l.d).filter(v => v < 26000), ...dots.map(o => o.d)));
    return { c, lines, dots, maxD, vmax: Math.max(1, ...dots.map(o => o.v)) };
  }
  function fitTo(x) {
    const s = S;
    const pts = [...s.lines.flatMap(l => l.pts.filter((p, i) => l.d[i] <= s.maxD)), ...s.dots.map(o => o.p), s.c];
    const lo = pts.map(p => p[0]), la = pts.map(p => p[1]);
    const w = el.clientWidth || 800, h = el.clientHeight || 500, top = (info.offsetHeight || 90) + 36;
    const vp = new D.WebMercatorViewport({ width: w, height: h }).fitBounds([[Math.min(...lo), Math.min(...la)], [Math.max(...lo), Math.max(...la)]], { padding: { top, bottom: 20, left: 20, right: 20 } });
    return { longitude: vp.longitude, latitude: vp.latitude, zoom: Math.min(vp.zoom - 0.2, 13.2), bearing: 0, transitionDuration: reduced() ? 0 : 900 };
  }
  function runs(l, d) {
    // contiguous runs of a route path that lie within distance d of the incident
    const out = []; let cur = [];
    l.pts.forEach((p, i) => { if (l.d[i] <= d) cur.push(p); else { if (cur.length > 1) out.push(cur); cur = []; } });
    if (cur.length > 1) out.push(cur);
    return out;
  }

  function layers() {
    if (!cur || !S) return [];
    const f = cur.dur ? Math.min(1, t / cur.dur) : 1;
    const g = Math.min(1, f / 0.4) ** 0.7;                 // delays travel down the line early in the disruption
    const d = S.maxD * g;
    const on = new Set(cur.routes);
    const lit = S.lines.flatMap(l => runs(l, d).map(p => ({ p, c: l.color })));
    const dots = S.dots.filter(o => o.d <= d);
    const ring = (performance.now() / 2200) % 1;
    return [
      new D.GeoJsonLayer({ id: 'r-land', data: basemap, filled: true, stroked: true, getFillColor: colors.land, getLineColor: colors.coast, lineWidthMinPixels: 1 }),
      new D.PathLayer({ id: 'r-routes', data: routes, getPath: r => r.path, widthUnits: 'pixels', jointRounded: true,
        getColor: r => on.has(r.route) ? [...rgb(r.color), 150] : [...rgb(r.color), colors.dark ? 40 : 50],
        getWidth: r => on.has(r.route) ? 2 : 1, updateTriggers: { getColor: [cur.id, colors.dark], getWidth: cur.id } }),
      new D.PathLayer({ id: 'r-glow', data: lit, getPath: o => o.p, widthUnits: 'pixels', getWidth: 12, jointRounded: true, capRounded: true,
        getColor: [...colors.verm, colors.dark ? 90 : 70] }),
      new D.PathLayer({ id: 'r-lit', data: lit, getPath: o => o.p, widthUnits: 'pixels', getWidth: 3.5, jointRounded: true, getColor: o => [...o.c, 255] }),
      new D.ScatterplotLayer({ id: 'r-front', data: d < S.maxD * 0.999 ? [0, 1] : [1], getPosition: () => S.c, radiusUnits: 'meters', stroked: true, filled: false, lineWidthMinPixels: 1.5,
        getRadius: i => i === 0 ? d : 300 + S.maxD * 0.25 * ring, getLineColor: i => [...colors.verm, i === 0 ? 200 : Math.round(180 * (1 - ring))], updateTriggers: { getRadius: [d, ring], getLineColor: ring } }),
      new D.ScatterplotLayer({ id: 'r-ends', data: dots, getPosition: o => o.p, radiusUnits: 'pixels', getRadius: o => 2 + 8 * Math.sqrt(o.v / S.vmax),
        getFillColor: o => [...heat(0.35 + 0.65 * Math.sqrt(o.v / S.vmax)), 210], stroked: true, getLineColor: colors.land, lineWidthMinPixels: 0.8, updateTriggers: { getFillColor: colors.dark } }),
      new D.PathLayer({ id: 'r-seg', data: cur.loc.length > 1 ? [cur.loc] : [], getPath: p => p, getColor: [...colors.verm, 235], getWidth: 7, widthUnits: 'pixels', capRounded: true, jointRounded: true }),
      new D.ScatterplotLayer({ id: 'r-loc', data: [S.c], getPosition: p => p, radiusUnits: 'pixels', getRadius: 7, getFillColor: colors.verm, getLineColor: colors.land, stroked: true, lineWidthMinPixels: 2 })
    ];
  }

  const info = $('#rinfo'), clock = $('#rClock'), fill = $('#rFill'), track = $('#rTrack'), msg = $('#rMsg'), btn = $('#rPlay');
  function select(i, autoplay = true) {
    cur = incs[i]; t = 0; S = prep(cur);
    list.querySelectorAll('button').forEach(b => { b.classList.toggle('on', +b.dataset.i === i); b.setAttribute('aria-selected', +b.dataset.i === i); });
    info.innerHTML = `<div class="rbar"><div class="rtitle"><b>${esc(cur.where || cur.cause_label)}</b><span>${fmtDate(cur.start, true)} · ${esc(cur.cause_label)} ${bullets(cur.routes)}</span></div>
      <div class="rstats"><div><b data-live="riders">0</b><span>riders on affected lines so far</span></div>
      <div><b data-live="rh">0</b><span>rider-hours lost so far, est.</span></div>
      <div><b>${dur(cur.dur)}</b><span>${cur.observed_duration ? 'until resolved' : 'predicted'}</span></div></div></div>
      <p class="rkey">Lit track: how far the delay has spread · dots: where riders on those trips were starting or heading, sized by riders</p>`;
    deckgl.setProps({ initialViewState: fitTo(cur) });
    track.querySelectorAll('.tick').forEach(n => n.remove());
    cur.updates.forEach((u, k) => {
      const b = document.createElement('button'); b.className = 'tick'; b.type = 'button';
      b.style.left = Math.min(100, Math.max(0, u.m / Math.max(cur.dur, 1) * 100)) + '%';
      b.setAttribute('aria-label', `Alert update ${k + 1} at +${dur(Math.max(0, u.m))}`);
      b.addEventListener('click', () => { t = Math.max(0, u.m); playing = false; setBtn(); tick(true); });
      track.appendChild(b);
    });
    playing = autoplay && !reduced(); if (reduced()) t = cur.dur; setBtn(); tick(true);
    if (location.hash !== `#incident-${cur.id}` && autoplay) history.replaceState(null, '', `#incident-${cur.id}`);
  }
  function tick(force) {
    if (!cur) return;
    const f = cur.dur ? Math.min(1, t / cur.dur) : 1;
    clock.textContent = '+' + dur(Math.floor(t));
    fill.style.width = (f * 100) + '%';
    const live = info.querySelectorAll('[data-live]');
    live[0] && (live[0].textContent = fmt(cur.riders * f)); live[1] && (live[1].textContent = fmt(cur.rh * f));
    const u = [...cur.updates].reverse().find(x => x.m <= t + 0.01) || cur.updates[0];
    if (u && (force || msg.dataset.m !== String(u.m))) {
      msg.dataset.m = u.m;
      msg.innerHTML = `<b>+${dur(Math.max(0, u.m))} · ${esc(statusWords(u.s))}</b><br>${esc(cleanText(u.h).slice(0, 260))}`;
    }
  }
  function frame(ts) {
    const dt = last ? Math.min(ts - last, 100) : 16; last = ts;
    if (visible && cur) {
      if (playing) { t += dt / 1000 * (cur.dur / 14); if (t >= cur.dur) { t = cur.dur; playing = false; setBtn(); } tick(); }
      deckgl.setProps({ layers: layers() });
    }
    requestAnimationFrame(frame);
  }
  function setBtn() {
    btn.innerHTML = playing ? '<svg viewBox="0 0 14 14"><path d="M3 2h3v10H3zM8 2h3v10H8z" fill="currentColor"/></svg>' : '<svg viewBox="0 0 14 14"><path d="M3 1.5v11l9-5.5z" fill="currentColor"/></svg>';
    btn.setAttribute('aria-label', playing ? 'Pause' : 'Play the disruption');
  }
  btn.addEventListener('click', () => { if (!cur) return; if (t >= cur.dur) t = 0; playing = !playing; setBtn(); });
  list.addEventListener('click', e => { const b = e.target.closest('button[data-i]'); if (b) select(+b.dataset.i); });
  list.addEventListener('keydown', e => {
    if (!['ArrowDown', 'ArrowUp'].includes(e.key)) return;
    e.preventDefault(); const i = Math.max(0, Math.min(incs.length - 1, incs.indexOf(cur) + (e.key === 'ArrowDown' ? 1 : -1)));
    select(i); list.querySelector(`[data-i="${i}"]`).focus();
  });
  new IntersectionObserver(([e]) => { const was = visible; visible = e.isIntersecting; if (visible && !was && cur && t === 0 && !reduced()) { playing = true; setBtn(); } }).observe(el);
  const retheme = () => { colors = palette(); };
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', retheme);
  new MutationObserver(retheme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  const fromHash = () => { const m = location.hash.match(/^#incident-(\w+)/); const i = m ? incs.findIndex(x => x.id === m[1]) : -1; if (i >= 0) { select(i); el.scrollIntoView({ block: 'center' }); } };
  addEventListener('hashchange', fromHash);
  const hi = location.hash.match(/^#incident-(\w+)/) ? incs.findIndex(x => x.id === location.hash.slice(10)) : -1;
  select(hi >= 0 ? hi : 0, false);
  requestAnimationFrame(frame);
  return { incs, select };
}

const STATUS = { 'delays': 'Delays', 'some-delays': 'Some delays', 'severe-delays': 'Severe delays', 'part-suspended': 'Part of the line suspended',
  'suspended': 'Suspended', 'reroute': 'Rerouted', 'stops-skipped': 'Stops skipped', 'express-to-local': 'Express running local',
  'local-to-express': 'Local running express', 'special-schedule': 'Special schedule', 'cancellations': 'Cancellations', 'boarding-change': 'Boarding change',
  'service-change': 'Service change', 'trains-rerouted': 'Rerouted', 'multiple-changes': 'Multiple changes' };
function statusWords(s) {
  const w = String(s || '').split(/\s*\|\s*/).filter(Boolean).map(x => STATUS[x] || x.replace(/-/g, ' '));
  return w.length ? w.map((x, i) => i ? x.toLowerCase() : x).join(', ') : 'Update';
}
const cleanText = h => String(h || '').replace(/\s+/g, ' ').replace(/([?.!:])([A-Z0-9])/g, '$1 $2').trim();

function shortWhere(x) {
  const w = (x.where || '').split(' – ');
  return w[0] ? (w.length > 1 && w[1] ? `${w[0]} – ${w[1]}` : w[0]) : `${x.routes.join(' ')} line`;
}
function fmtDate(s, long) {
  const d = new Date(s);
  return d.toLocaleString('en-US', long ? { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' } : { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
}
