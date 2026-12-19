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

  function fitTo(x) {
    const pts = [...x.loc, ...x.arcs.flatMap(a => [[a[0], a[1]], [a[2], a[3]]])];
    if (!pts.length) return { longitude: -73.93, latitude: 40.72, zoom: 10.4 };
    const lo = pts.map(p => p[0]), la = pts.map(p => p[1]);
    const w = el.clientWidth || 800, h = el.clientHeight || 500;
    const vp = new D.WebMercatorViewport({ width: w, height: h }).fitBounds([[Math.min(...lo), Math.min(...la)], [Math.max(...lo), Math.max(...la)]], { padding: { top: w < 600 ? 190 : 120, bottom: 24, left: 24, right: 24 } });
    return { longitude: vp.longitude, latitude: vp.latitude, zoom: Math.min(vp.zoom, 13), bearing: 0, transitionDuration: reduced() ? 0 : 900 };
  }

  function layers() {
    if (!cur) return [];
    const f = cur.dur ? Math.min(1, t / cur.dur) : 1;
    const on = new Set(cur.routes);
    const amax = Math.max(1, ...cur.arcs.map(a => a[4]));
    const shown = cur.arcs.filter((a, i) => (i * 0.6180339 % 1) <= f * 1.05);
    const pulse = (performance.now() / 1600) % 1;
    return [
      new D.GeoJsonLayer({ id: 'r-land', data: basemap, filled: true, stroked: true, getFillColor: colors.land, getLineColor: colors.coast, lineWidthMinPixels: 1 }),
      new D.PathLayer({ id: 'r-routes', data: routes, getPath: r => r.path, widthUnits: 'pixels', jointRounded: true,
        getColor: r => on.has(r.route) ? [...rgb(r.color), 255] : [...rgb(r.color), colors.dark ? 45 : 55],
        getWidth: r => on.has(r.route) ? 3.5 : 1.2, updateTriggers: { getColor: [cur.id, colors.dark], getWidth: cur.id } }),
      new D.ArcLayer({ id: 'r-arcs', data: shown, getSourcePosition: a => [a[0], a[1]], getTargetPosition: a => [a[2], a[3]],
        getSourceColor: a => [...heat(0.3 + 0.7 * Math.sqrt(a[4] / amax)), 70 + Math.round(120 * Math.sqrt(a[4] / amax))], getTargetColor: a => [...heat(0.5 + 0.5 * Math.sqrt(a[4] / amax)), 110 + Math.round(130 * Math.sqrt(a[4] / amax))],
        getWidth: a => 0.5 + 3.2 * (a[4] / amax) ** 0.6, widthUnits: 'pixels', getHeight: 0.22, greatCircle: false,
        updateTriggers: { getSourceColor: colors.dark, getTargetColor: colors.dark } }),
      new D.PathLayer({ id: 'r-seg', data: cur.loc.length > 1 ? [cur.loc] : [], getPath: p => p, getColor: [...colors.verm, 235], getWidth: 9, widthUnits: 'pixels', capRounded: true, jointRounded: true }),
      new D.ScatterplotLayer({ id: 'r-pulse', data: cur.loc.length ? [cur.loc[0], cur.loc[0]] : [], getPosition: p => p, radiusUnits: 'pixels', stroked: true, filled: false,
        getRadius: (p, { index }) => 8 + 46 * ((pulse + index * 0.5) % 1), lineWidthMinPixels: 2,
        getLineColor: (p, { index }) => [...colors.verm, Math.round(230 * (1 - (pulse + index * 0.5) % 1))], updateTriggers: { getRadius: pulse, getLineColor: pulse } }),
      new D.ScatterplotLayer({ id: 'r-loc', data: cur.loc.slice(0, 1), getPosition: p => p, radiusUnits: 'pixels', getRadius: 7, getFillColor: colors.verm, getLineColor: colors.land, stroked: true, lineWidthMinPixels: 2 })
    ];
  }

  const info = $('#rinfo'), clock = $('#rClock'), fill = $('#rFill'), track = $('#rTrack'), msg = $('#rMsg'), btn = $('#rPlay');
  function select(i, autoplay = true) {
    cur = incs[i]; t = 0;
    list.querySelectorAll('button').forEach(b => { b.classList.toggle('on', +b.dataset.i === i); b.setAttribute('aria-selected', +b.dataset.i === i); });
    deckgl.setProps({ initialViewState: fitTo(cur) });
    info.innerHTML = `<div class="rtitle"><b>${esc(cur.where || cur.cause_label)}</b><span>${fmtDate(cur.start, true)} · ${esc(cur.cause_label)} · ${bullets(cur.routes)}</span></div>
      <div class="rstats"><div><b data-live="riders">0</b><span>riders on affected lines</span></div>
      <div><b>${short(cur.direct)}</b><span>through the trouble spot</span></div>
      <div><b data-live="rh">0</b><span>rider-hours lost, est.</span></div>
      <div><b>${dur(cur.dur)}</b><span>${cur.observed_duration ? 'until resolved' : 'predicted'}</span></div></div>`;
    track.querySelectorAll('.tick').forEach(n => n.remove());
    cur.updates.forEach((u, k) => {
      const b = document.createElement('button'); b.className = 'tick'; b.type = 'button';
      b.style.left = Math.min(100, Math.max(0, u.m / Math.max(cur.dur, 1) * 100)) + '%';
      b.setAttribute('aria-label', `Alert update ${k + 1} at +${u.m} min`);
      b.addEventListener('click', () => { t = Math.max(0, u.m); playing = false; setBtn(); tick(true); });
      track.appendChild(b);
    });
    playing = autoplay && !reduced(); if (reduced()) t = cur.dur; setBtn(); tick(true);
    if (location.hash !== `#incident-${cur.id}` && autoplay) history.replaceState(null, '', `#incident-${cur.id}`);
  }
  function tick(force) {
    if (!cur) return;
    const f = cur.dur ? Math.min(1, t / cur.dur) : 1;
    clock.textContent = '+' + (t < 60 ? `${Math.floor(t)} min` : `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`);
    fill.style.width = (f * 100) + '%';
    const live = info.querySelectorAll('[data-live]');
    live[0] && (live[0].textContent = fmt(cur.riders * f)); live[1] && (live[1].textContent = fmt(cur.rh * f));
    const u = [...cur.updates].reverse().find(x => x.m <= t + 0.01) || cur.updates[0];
    if (u && (force || msg.dataset.m !== String(u.m))) {
      msg.dataset.m = u.m;
      msg.innerHTML = `<b>+${u.m} min · ${esc(u.s || '')}</b><br>${esc((u.h || '').replace(/\s+/g, ' ').slice(0, 260))}`;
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

function shortWhere(x) {
  const w = (x.where || '').split(' – ');
  return w[0] ? (w.length > 1 && w[1] ? `${w[0]} – ${w[1]}` : w[0]) : `${x.routes.join(' ')} line`;
}
function fmtDate(s, long) {
  const d = new Date(s);
  return d.toLocaleString('en-US', long ? { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' } : { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
}
