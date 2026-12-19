// Hero map: NYC drawn from shoreline geometry, routes, disruption heat by hour, animated rider flow, ripples.
import { load, rgb, css, heat, hourLabel, short, esc, reduced, isDark, $ } from './util.js';

const D = window.deck;
const BEARING = 29;               // Manhattan's street grid runs ~29° east of north: rotate it upright
const BOUNDS = [[-74.04, 40.57], [-73.76, 40.89]];
const BOROS = [['Manhattan', -73.972, 40.786], ['Brooklyn', -73.945, 40.645], ['Queens', -73.82, 40.705], ['The Bronx', -73.87, 40.845], ['Staten Island', -74.13, 40.585]];

export async function heroMap(opts) {
  const el = $('#heroMap');
  const [basemap, routes, segments, trips, stations, summary] = await Promise.all([
    load('basemap.json'), load('routes.json'), load('segments.json'), load('trips.json'), load('stations.json'), load('summary.json')]);
  $('#mapLoading')?.remove();

  let colors = palette();
  let hour = 8, playing = false, t0 = 0, tDay = hour * 3600 + 1800, last = 0, visible = true;
  const segMax = Math.max(...segments.map(s => Math.max(...s.h)));
  // short or terminal stubs get a thinner stroke so they don't read as blocks
  for (const s of segments) { const [a, b] = s.p; const L = Math.hypot((a[0] - b[0]) * 0.76, a[1] - b[1]); s.k = Math.max(0.35, Math.min(1, L / 0.009)); }
  const hot = summary.stations.filter(s => s.lon).slice(0, 5);
  const callouts = hot.slice(0, 3).map((s, i) => {
    const d = document.createElement('div');
    d.className = 'callout';
    d.innerHTML = `<b>${esc(s.name.split(' / ')[0])}</b><span>${short(s.rh)} rider-hours · ${esc(s.top_cause === 'signals' ? 'mostly signals' : 'mixed causes')}</span>`;
    el.parentElement.appendChild(d); return d;
  });
  const boroEls = BOROS.map(([n]) => { const d = document.createElement('div'); d.className = 'boro'; d.textContent = n; el.parentElement.appendChild(d); return d; });

  const vs = fit();
  const deckgl = new D.Deck({
    parent: el, views: new D.MapView({ repeat: false }), initialViewState: vs,
    controller: { scrollZoom: false, dragRotate: false, touchRotate: false, keyboard: false, doubleClickZoom: true },
    getCursor: ({ isDragging }) => isDragging ? 'grabbing' : 'grab',
    onViewStateChange: ({ viewState }) => { place(viewState); return viewState; },
    getTooltip: ({ object, layer }) => {
      if (!object || layer?.id !== 'heat') return null;
      const v = object.h[hour];
      return { html: `<b>${short(v)} rider-hours</b>${esc(object.r)} line segment, disruptions starting ${hourLabel(hour)}, 2026`, className: 'deck-tip',
        style: { background: colors.inkHex, color: colors.paperHex, fontFamily: 'Libre Franklin, sans-serif', fontSize: '13px', borderRadius: '6px', padding: '8px 10px' } };
    },
    layers: []
  });
  let view = vs;
  function place(v) {
    view = v;
    const vp = new D.WebMercatorViewport({ ...v, width: el.clientWidth, height: el.clientHeight });
    const pts = hot.slice(0, 3).map((s, i) => { const [x, y] = vp.project([s.lon, s.lat]); return { i, x, y, ly: y }; }).sort((a, b) => a.y - b.y);
    for (let k = 1; k < pts.length; k++) if (pts[k].ly - pts[k - 1].ly < 38) pts[k].ly = pts[k - 1].ly + 38;
    pts.forEach(p => { const c = callouts[p.i]; c.style.left = p.x + 'px'; c.style.top = p.ly + 'px'; c.style.setProperty('--dy', (p.y - p.ly) + 'px'); });
    const boxes = pts.map(p => { const r = callouts[p.i].getBoundingClientRect(); return [p.x, p.ly - r.height / 2, p.x + 12 + r.width, p.ly + r.height / 2]; });
    BOROS.forEach(([, lo, la], i) => {
      const [x, y] = vp.project([lo, la]), e = boroEls[i];
      e.style.left = x + 'px'; e.style.top = y + 'px';
      const hit = boxes.some(([x0, y0, x1, y1]) => x + 40 > x0 && x - 40 < x1 && y + 10 > y0 && y - 10 < y1);
      e.style.visibility = hit ? 'hidden' : 'visible';
    });
  }
  function fit() {
    const w = el.clientWidth || 1200, h = el.clientHeight || 800;
    const narrow = w < 760;
    const copy = narrow ? 0 : (document.querySelector('.hero-copy')?.getBoundingClientRect().width || Math.min(620, w * 0.44));
    // fit the rotated city into the area right of the copy: fit an unrotated box, then shift the centre right
    const avail = w - copy;
    const vp = new D.WebMercatorViewport({ width: Math.max(avail, 300), height: h }).fitBounds(BOUNDS, { padding: { left: 20, right: 20, top: narrow ? 10 : 30, bottom: narrow ? 10 : 100 } });
    const z = vp.zoom + (narrow ? 0.05 : -0.08);
    const full = new D.WebMercatorViewport({ width: w, height: h, longitude: vp.longitude, latitude: vp.latitude, zoom: z, bearing: narrow ? 0 : BEARING });
    const [lon, lat] = full.unproject([w / 2 - copy / 2 + 10, h / 2 + (narrow ? 0 : 20)]);
    return { longitude: lon, latitude: lat, zoom: z, bearing: narrow ? 0 : BEARING, pitch: 0, minZoom: 9, maxZoom: 15 };
  }

  function layers(time) {
    const hf = (time / 3600) % 24, h0 = Math.floor(hf), h1 = (h0 + 1) % 24, f = hf - h0;
    const val = s => s.h[h0] * (1 - f) + s.h[h1] * f;
    const ring = (time / 40) % 1;
    return [
      new D.GeoJsonLayer({ id: 'land', data: basemap, filled: true, stroked: true, getFillColor: colors.land, getLineColor: colors.coast, lineWidthMinPixels: 1 }),
      new D.PathLayer({ id: 'heat', data: segments, pickable: true, getPath: s => s.p, widthUnits: 'pixels', capRounded: false, jointRounded: true,
        getWidth: s => { const r = val(s) / segMax; return r < 0.004 ? 0 : Math.min(18 * s.k, 1 + 22 * s.k * r ** 0.75); },
        getColor: s => { const r = Math.min(1, (val(s) / segMax) ** 0.5 * 1.2); return [...heat(r), colors.dark ? Math.round(110 + 130 * r) : 205]; },
        updateTriggers: { getWidth: [h0, Math.round(f * 20)], getColor: [h0, Math.round(f * 20), colors.dark] } }),
      new D.PathLayer({ id: 'routes', data: routes, getPath: r => r.path, getColor: r => [...rgb(r.color), colors.dark ? 200 : 230], widthUnits: 'pixels', getWidth: 1.6, jointRounded: true }),
      new D.TripsLayer({ id: 'trips', data: trips, getPath: d => d.p, getTimestamps: d => d.t, getColor: colors.flow, widthMinPixels: 2, capRounded: true, jointRounded: true,
        trailLength: 600, currentTime: time, fadeTrail: true, updateTriggers: { getColor: colors.dark } }),
      new D.ScatterplotLayer({ id: 'stations', data: stations, getPosition: s => [s.lon, s.lat], radiusUnits: 'pixels', getRadius: 1.8,
        getFillColor: colors.land, getLineColor: colors.stationEdge, stroked: true, lineWidthMinPixels: 0.8 }),
      new D.ScatterplotLayer({ id: 'ripple', data: hot.flatMap(s => [[s, 0], [s, 0.5]]), getPosition: ([s]) => [s.lon, s.lat], radiusUnits: 'meters',
        getRadius: ([, o]) => 120 + 1400 * ((ring + o) % 1), stroked: true, filled: false, lineWidthMinPixels: 1.4,
        getLineColor: ([, o]) => [...colors.verm, Math.round(220 * (1 - ((ring + o) % 1)))], updateTriggers: { getRadius: ring, getLineColor: ring } }),
      new D.ScatterplotLayer({ id: 'hot', data: hot, getPosition: s => [s.lon, s.lat], radiusUnits: 'pixels', getRadius: 4.5, getFillColor: colors.verm, getLineColor: colors.land, stroked: true, lineWidthMinPixels: 1.5 })
    ];
  }

  function frame(ts) {
    if (!visible) { last = ts; requestAnimationFrame(frame); return; }
    const dt = last ? Math.min(ts - last, 100) : 16; last = ts;
    if (playing) {
      tDay = (tDay + dt * 0.9) % 86400;     // ~0.9 s of day per ms: a full day in ~96 s
      const h = Math.floor(tDay / 3600);
      if (h !== hour) { hour = h; syncHour(); }
    } else if (!reduced()) {
      // drift inside the selected hour so the flow keeps moving
      tDay = hour * 3600 + ((tDay - hour * 3600 + dt * 0.25) % 3600 + 3600) % 3600;
    }
    deckgl.setProps({ layers: layers(tDay) });
    requestAnimationFrame(frame);
  }

  const range = $('#hour'), lab = $('#hourLab'), btn = $('#playBtn');
  function syncHour() { range.value = hour; lab.textContent = hourLabel(hour); opts?.onHour?.(hour); }
  range.addEventListener('input', () => { hour = +range.value; tDay = hour * 3600 + 900; playing = false; setBtn(); syncHour(); });
  btn.addEventListener('click', () => { playing = !playing; setBtn(); });
  function setBtn() {
    btn.innerHTML = playing ? '<svg viewBox="0 0 14 14"><path d="M3 2h3v10H3zM8 2h3v10H8z" fill="currentColor"/></svg>' : '<svg viewBox="0 0 14 14"><path d="M3 1.5v11l9-5.5z" fill="currentColor"/></svg>';
    btn.setAttribute('aria-label', playing ? 'Pause' : 'Play the day');
  }
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(el);
  const ro = new ResizeObserver(() => { const v = fit(); deckgl.setProps({ initialViewState: v }); place(v); });
  ro.observe(el);
  const retheme = () => { colors = palette(); };
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', retheme);
  new MutationObserver(retheme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

  place(vs); syncHour();
  if (!reduced()) { playing = true; tDay = 7 * 3600; hour = 7; setBtn(); syncHour(); }
  requestAnimationFrame(frame);
}

export function palette() {
  const dark = isDark();
  return {
    dark,
    land: [...rgb(css('--land')), 255], coast: [...rgb(css('--coast')), 255],
    flow: dark ? [236, 242, 245, 210] : [17, 20, 24, 200],
    stationEdge: dark ? [148, 160, 168, 255] : [95, 103, 111, 255],
    verm: rgb(css('--verm')), inkHex: css('--ink'), paperHex: css('--paper')
  };
}
