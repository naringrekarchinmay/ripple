// Static sections: figures, causes, where/when, prediction metrics, ridership, validation, sources.
import { load, $, $$, esc, fmt, short, pct, signed, hourLabel, heatCss, bullet, bullets, lin, ticks, observe, tip, NS, CAUSE_LABEL } from './util.js';

const setK = (k, v) => $$(`[data-k="${k}"]`).forEach(e => { e.textContent = v; });

export async function figures() {
  const [s, sens, v, f] = await Promise.all([load('summary.json'), load('sensitivity.json'), load('validation.json'), load('forecast.json')]);
  const k = s.kpi, sig = s.causes.find(c => c.cause === 'signals'), mech = s.causes.find(c => c.cause === 'train_mechanical');
  setK('sig_n', pct(sig.share_n)); setK('sig_rh', pct(sig.share_rh));
  setK('n_ytd', fmt(k.n_ytd)); setK('rh_ytd', short(k.rh_ytd)); setK('through', k.through_date.replace(/, \d{4}$/, ''));
  setK('rh_chg', signed(k.rh_ytd / k.rh_prev_ytd - 1)); setK('top10', pct(k.top10_share)); setK('riders', short(k.riders_ytd, 0));
  setK('sig_x', (sig.rh_per / mech.rh_per).toFixed(1) + '×');
  const H = s.heat, tot = H.flat().reduce((a, b) => a + b, 0);
  let am = 0; for (let d = 0; d < 5; d++) for (let h = 7; h < 10; h++) am += H[d][h];
  setK('am_share', pct(am / tot));
  setK('auc', v.duration.auc_long45_model.toFixed(2)); setK('auc_b', v.duration.auc_long45_baseline.toFixed(2));
  setK('wape', pct(f.metrics.wape_model, 1)); setK('wape_b', pct(f.metrics.wape_same_day_last_week, 1));
  $('#asof').textContent = `Alerts through ${k.through_date}; ridership through ${f.system.at(-1).d}. Figures for ${s.year} cover January 1 to ${k.through_date}.`;
  return { s, sens, v, f };
}

export function causes(s, sens) {
  const svg = $('#slope');
  const data = s.causes.filter(c => c.n > 50);
  observe(svg, w => {
    const h = Math.max(400, Math.min(540, w * 0.8)), padT = 46, padB = 16;
    const L = Math.min(150, w * 0.32), R = w - Math.min(210, w * 0.4);
    const max = Math.max(...data.flatMap(c => [c.share_n, c.share_rh])) * 1.05;
    const y = lin(0, max, h - padB, padT);
    const rhMax = Math.max(...data.map(c => c.rh));
    // de-collide label positions on each side
    const place = (key) => {
      const pos = data.map(c => ({ c, y: y(c[key]), g: key === 'share_rh' ? 4 + 13 * Math.sqrt(c.rh / rhMax) + 11 : 15 })).sort((a, b) => a.y - b.y);
      for (let i = 1; i < pos.length; i++) { const gap = Math.max(15, (pos[i].g + pos[i - 1].g) / 2 * (key === 'share_rh' ? 0.85 : 1)); if (pos[i].y - pos[i - 1].y < gap) pos[i].y = pos[i - 1].y + gap; }
      const over = pos.at(-1).y - (h - 4); if (over > 0) pos.forEach(p => p.y -= over);
      return new Map(pos.map(p => [p.c.cause, p.y]));
    };
    const ly = place('share_n'), ry = place('share_rh');
    let out = `<text x="${L}" y="12" text-anchor="middle" class="t-ink" font-weight="700">Incidents</text><text x="${R}" y="12" text-anchor="middle" class="t-ink" font-weight="700">Rider-hours</text>`;
    out += `<line x1="${L}" x2="${L}" y1="${padT - 6}" y2="${h - padB}" stroke="var(--rule)"/><line x1="${R}" x2="${R}" y1="${padT - 6}" y2="${h - padB}" stroke="var(--rule)"/>`;
    for (const c of [...data].sort((a, b) => (a.cause === 'signals') - (b.cause === 'signals'))) {
      const sig = c.cause === 'signals', up = c.share_rh > c.share_n;
      const col = sig ? 'var(--verm)' : up ? 'var(--ink-2)' : 'var(--ink-3)';
      const fs = 11 + 13 * Math.sqrt(c.rh / rhMax);
      out += `<g data-c="${c.cause}" style="cursor:default"><line x1="${L}" x2="${R}" y1="${y(c.share_n)}" y2="${y(c.share_rh)}" stroke="${col}" stroke-width="${sig ? 3.5 : 1.6}" opacity="${sig ? 1 : 0.8}"/>
        <circle cx="${L}" cy="${y(c.share_n)}" r="${sig ? 4.5 : 3}" fill="${col}"/><circle cx="${R}" cy="${y(c.share_rh)}" r="${sig ? 4.5 : 3}" fill="${col}"/>
        <text x="${L - 8}" y="${ly.get(c.cause) + 4}" text-anchor="end" ${sig ? 'class="t-verm" font-weight="700"' : ''}>${esc(c.label)} ${pct(c.share_n)}</text>
        <text x="${R + 8}" y="${ry.get(c.cause) + fs * 0.33}" style="font-size:${fs.toFixed(1)}px;font-weight:${sig ? 800 : 600}" ${sig ? 'class="t-verm"' : 'class="t-ink"'}>${pct(c.share_rh)} <tspan style="font-weight:500;font-size:${Math.min(fs, 13).toFixed(1)}px" fill="currentColor">${esc(c.label.replace(' & switches', '').replace(' or injured rider', ' rider').replace(', smoke & debris', ''))}</tspan></text></g>`;
    }
    const sg = data.find(c => c.cause === 'signals');
    if (sg && w > 420) {
      const mx = L + (R - L) * 0.42, my = y(sg.share_n) + (y(sg.share_rh) - y(sg.share_n)) * 0.42;
      out += `<text x="${mx + 12}" y="${my + 4}" class="t-verm" style="font-size:12.5px;font-weight:700">Rare, but each one</text><text x="${mx + 12}" y="${my + 20}" class="t-verm" style="font-size:12.5px;font-weight:700">costs ${(sg.rh_per / data.find(c => c.cause === 'train_mechanical').rh_per).toFixed(1)}× a mechanical fault</text>`;
    }
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.setAttribute('height', h); svg.innerHTML = out;
    svg.querySelectorAll('g[data-c]').forEach(g => {
      const c = data.find(d => d.cause === g.dataset.c);
      g.addEventListener('mousemove', e => tip(`<b>${esc(c.label)}</b>${fmt(c.n)} incidents (${pct(c.share_n, 1)}) · ${short(c.rh)} rider-hours (${pct(c.share_rh, 1)}) · median ${Math.round(c.dur)} min`, e));
      g.addEventListener('mouseleave', () => tip(null));
    });
  });
  const fc = $('#freqCost'), pts = s.causes.filter(c => c.n > 50), mech = pts.find(c => c.cause === 'train_mechanical');
  observe(fc, w => {
    const h = Math.max(320, Math.min(440, w * 0.78)), p = { l: 64, r: 18, t: 18, b: 40 };
    const lx = v => Math.log10(v), xs = pts.map(c => lx(c.n));
    const x = lin(Math.min(...xs) - 0.08, Math.max(...xs) + 0.08, p.l, w - p.r);
    const ymax = Math.max(...pts.map(c => c.rh_per)) * 1.12, y = lin(0, ymax, h - p.b, p.t);
    const rMax = Math.max(...pts.map(c => c.rh)), rad = c => 3 + 15 * Math.sqrt(c.rh / rMax);
    let o = ticks(ymax, 4).map(t => `<g class="grid"><line x1="${p.l}" x2="${w - p.r}" y1="${y(t)}" y2="${y(t)}"/></g><text x="${p.l - 8}" y="${y(t) + 4}" text-anchor="end">${fmt(t)}</text>`).join('');
    for (const v of [100, 300, 1000, 3000]) { const X = x(lx(v)); if (X > p.l && X < w - p.r) o += `<text x="${X}" y="${h - p.b + 16}" text-anchor="middle">${fmt(v)}</text>`; }
    o += `<text x="${(p.l + w - p.r) / 2}" y="${h - 4}" text-anchor="middle">Incidents, 2026</text><text transform="translate(12 ${(p.t + h - p.b) / 2}) rotate(-90)" text-anchor="middle">Rider-hours per incident</text>`;
    // Label only the causes the argument turns on; the crowded low-cost cluster keeps its tooltips.
    const named = { signals: ['Signals & switches', 'l'], weather: ['Weather', 'r'], train_mechanical: ['Train mechanical, the most common', 'b'], person_on_track: ['Person on tracks', 'r'] };
    for (const c of [...pts].sort((a, b) => b.rh - a.rh)) {
      const sig = c.cause === 'signals', X = x(lx(c.n)), Y = y(c.rh_per), r = rad(c);
      o += `<circle cx="${X.toFixed(1)}" cy="${Y.toFixed(1)}" r="${r.toFixed(1)}" fill="${sig ? 'var(--verm)' : 'var(--ink-3)'}" fill-opacity="${sig ? 0.9 : 0.28}" stroke="${sig ? 'var(--verm)' : 'var(--ink-3)'}" stroke-width="1"><title>${esc(c.label)}: ${fmt(c.n)} incidents, ${fmt(c.rh_per)} rider-hours each, ${short(c.rh)} in total</title></circle>`;
      if (named[c.cause] && w > 360) {
        const [txt, side] = named[c.cause];
        const tx = side === 'r' ? X + r + 6 : side === 'l' ? X - r - 6 : X, ty = side === 'b' ? Y + r + 15 : Y + 4;
        o += `<text x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" text-anchor="${side === 'r' ? 'start' : side === 'l' ? 'end' : 'end'}" ${sig ? 'class="t-verm" font-weight="700"' : 'class="t-ink"'}>${esc(txt)}</text>`;
      }
    }
    const sg = pts.find(c => c.cause === 'signals');
    if (sg && mech && w > 420) {
      const X = x(lx(sg.n)), Y = y(sg.rh_per) - rad(sg) - 12;
      o += `<text x="${X.toFixed(1)}" y="${(Y - 14).toFixed(1)}" text-anchor="middle" class="t-verm" style="font-size:12.5px;font-weight:700">Frequent and costly:</text><text x="${X.toFixed(1)}" y="${Y.toFixed(1)}" text-anchor="middle" class="t-verm" style="font-size:12.5px;font-weight:700">${fmt(sg.n)} incidents × ${fmt(sg.rh_per)} rider-hours</text>`;
    }
    fc.setAttribute('viewBox', `0 0 ${w} ${h}`); fc.setAttribute('height', h); fc.innerHTML = o;
  });
  const shares = sens.map(x => x.shares.signals), first = sens.every(x => x.rank[0] === 'signals');
  $('#sens').innerHTML = `<b>The ranking holds under every assumption we tested.</b> Across ${sens.length} versions of the delay model, signals take ${pct(Math.min(...shares))} to ${pct(Math.max(...shares))} of rider-hours and ${first ? 'rank first every time' : 'stay near the top'}. Weather costs more per incident, but with ${fmt(pts.find(c => c.cause === 'weather')?.n || 0)} incidents it adds up to far less.`;
}

export function where(s) {
  const lines = s.lines.filter(l => l.daily_riders > 20000).slice(0, 14), max = lines[0].rh;
  const perMax = Math.max(...lines.map(l => l.rh_per_1k_daily));
  $('#lineRows').innerHTML = `<div class="row" style="grid-template-columns:30px minmax(0,1fr) 62px 54px;font-size:11.5px;color:var(--ink-3)"><span></span><span>Rider-hours lost</span><span class="v" style="font-weight:600">per 1k riders</span><span>Incidents</span></div>` + lines.map(l => `<div class="row" style="grid-template-columns:30px minmax(0,1fr) 62px 54px">${bullet(l.route)}
    <div class="bar"><i style="transform:scaleX(${l.rh / max});background:var(--heat-2)"></i><u>${short(l.rh)}</u></div>
    <span class="v" style="font-weight:${l.rh_per_1k_daily / perMax > 0.75 ? 800 : 600};color:${l.rh_per_1k_daily / perMax > 0.75 ? 'var(--verm-t)' : 'var(--ink-2)'}">${fmt(l.rh_per_1k_daily)}</span>
    <span style="font-size:12px;color:var(--ink-3)">${fmt(l.n)}</span></div>`).join('');
  const H = s.heat, C = s.heat_count, max2 = Math.max(...H.flat());
  const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  let out = '<div></div>' + Array.from({ length: 24 }, (_, h) => `<div class="hx">${h % 3 === 0 ? (h === 0 ? '12a' : h < 12 ? h + 'a' : h === 12 ? '12p' : (h - 12) + 'p') : ''}</div>`).join('');
  H.forEach((row, d) => {
    out += `<div class="hl">${days[d]}</div>` + row.map((v, h) => `<div data-d="${d}" data-h="${h}" class="${d < 5 && h >= 7 && h < 10 ? 'pk' : ''}" style="background:${v ? heatCss((v / max2) ** 0.8) : 'var(--rule-2)'}"></div>`).join('');
  });
  const hm = $('#heat'); hm.innerHTML = out;
  let am = 0; const tot = H.flat().reduce((a, b) => a + b, 0); for (let d = 0; d < 5; d++) for (let h = 7; h < 10; h++) am += H[d][h];
  const box = document.createElement('div'); box.className = 'pkbox'; hm.appendChild(box);
  const placeBox = () => {
    const cells = hm.querySelectorAll('.pk'); if (!cells.length) return;
    const r0 = hm.getBoundingClientRect(), a = cells[0].getBoundingClientRect(), z = cells[cells.length - 1].getBoundingClientRect();
    Object.assign(box.style, { left: (a.left - r0.left - 3) + 'px', top: (a.top - r0.top - 3) + 'px', width: (z.right - a.left + 6) + 'px', height: (z.bottom - a.top + 6) + 'px' });
  };
  new ResizeObserver(placeBox).observe(hm); placeBox();
  hm.insertAdjacentHTML('afterend', `<p class="hnote"><b>Outlined: weekdays 7–10 am.</b> 9% of the week's hours, ${pct(am / tot)} of the rider-hours lost.</p>`);
  hm.addEventListener('mousemove', e => {
    const c = e.target.closest('[data-h]'); if (!c) return tip(null);
    const d = +c.dataset.d, h = +c.dataset.h;
    tip(`<b>${days[d]} ${hourLabel(h)}</b>${short(H[d][h])} rider-hours from ${fmt(C[d][h])} disruptions`, e);
  });
  hm.addEventListener('mouseleave', () => tip(null));
  $('#stTable tbody').innerHTML = s.stations.slice(0, 10).map(x => `<tr><td><b>${esc(x.name.split(' / ')[0])}</b><br>${bullets(x.routes.split(' '))}</td>
    <td>${esc(CAUSE_LABEL[x.top_cause] || x.top_cause)}</td><td class="r">${fmt(x.n)}</td><td class="r"><b>${short(x.rh)}</b></td></tr>`).join('');
}

export function predict(v, cm) {
  const d = v.duration;
  $('#pipe').innerHTML = `
    <li><h3>Read the cause</h3><p>A text classifier, trained on ${fmt(v.n_labeled)} alerts that Claude labelled, names the cause and severity.</p><p class="acc">Agrees with Claude on <b>${pct(v.classifier.tfidf_word_char_lr.accuracy, 1)}</b> of held-out alerts (keyword rules: ${pct(v.classifier.keyword_rules.accuracy, 0)}); severity right ${pct(v.severity_accuracy, 0)} of the time.</p></li>
    <li><h3>Find the place</h3><p>A parser matches station names to the schedule and reads the direction of travel.</p><p class="acc">Same station as Claude in <b>${pct(v.locate.loc_accuracy, 0)}</b> of labelled alerts; direction right in ${pct(v.locate.dir_accuracy, 0)}.</p></li>
    <li><h3>Predict how long</h3><p>A gradient-boosted model estimates the duration from the first alert alone, trained on ${fmt(d.n_train)} disruptions.</p><p class="acc">Half of ${fmt(d.n_test)} later disruptions land within <b>${Math.round(d.medae_model)} min</b> (median error); the mean error is ${d.mae_model.toFixed(1)} min.</p></li>`;
  const rows = [['Same status, median', d.mae_baseline_status_median, 0], ['Same cause & severity, median (AI labels)', d.mae_baseline_cause_severity_median, 0], ['Ripple model', d.mae_model, 1]];
  $('#cmpNote').textContent = `Most of the improvement over the status-only guess (${d.mae_baseline_status_median.toFixed(1)} min) comes from the AI cause and severity labels (${d.mae_baseline_cause_severity_median.toFixed(1)}). The model trims that to ${d.mae_model.toFixed(1)} and adds most on long disruptions: AUC ${d.auc_long45_model.toFixed(2)} for "over 45 minutes" against ${d.auc_long45_baseline.toFixed(2)}.`;
  const mx = Math.max(...rows.map(r => r[1]));
  $('#durCmp').innerHTML = rows.map(([n, val, me]) => `<div class="row${me ? ' me' : ''}"><span>${esc(n)}</span><div class="bar"><i style="transform:scaleX(${val / mx})"></i></div><span class="v">${val.toFixed(1)}</span></div>`).join('');
  const svg = $('#decile'), dec = d.deciles;
  observe(svg, w => {
    const h = Math.min(320, Math.max(240, w * 0.6)), p = { l: 46, r: 16, t: 14, b: 38 };
    const max = Math.max(...dec.flatMap(x => [x.pred, x.act])) * 1.1;
    const x = lin(0, max, p.l, w - p.r), y = lin(0, max, h - p.b, p.t);
    let o = ticks(max, 4).map(t => `<g class="grid"><line x1="${p.l}" x2="${w - p.r}" y1="${y(t)}" y2="${y(t)}"/></g><text x="${p.l - 8}" y="${y(t) + 4}" text-anchor="end">${t}</text><text x="${x(t)}" y="${h - p.b + 16}" text-anchor="middle">${t}</text>`).join('');
    o += `<line x1="${x(0)}" y1="${y(0)}" x2="${x(max)}" y2="${y(max)}" stroke="var(--ink-3)" stroke-dasharray="3 4"/><text x="${x(max * .78)}" y="${y(max * .78) - 8}" text-anchor="middle" transform="rotate(${-Math.atan2(y(0) - y(max), x(max) - x(0)) * 180 / Math.PI} ${x(max * .78)} ${y(max * .78) - 8})">perfect</text>`;
    o += `<polyline fill="none" stroke="var(--verm)" stroke-width="2" points="${dec.map(q => `${x(q.pred)},${y(q.act)}`).join(' ')}"/>`;
    o += dec.map(q => `<circle cx="${x(q.pred)}" cy="${y(q.act)}" r="5" fill="var(--verm)" stroke="var(--paper)" stroke-width="1.5"><title>Predicted ${q.pred} min, actual median ${q.act} min</title></circle>`).join('');
    o += `<text x="${(p.l + w - p.r) / 2}" y="${h - 4}" text-anchor="middle">Predicted duration, minutes (median of decile)</text><text transform="translate(12 ${(p.t + h - p.b) / 2}) rotate(-90)" text-anchor="middle">Actual, minutes</text>`;
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.setAttribute('height', h); svg.innerHTML = o;
  });
}

export function ridership(f) {
  const sel = $('#stSel');
  sel.innerHTML = `<option value="">All stations (systemwide)</option>` + Object.entries(f.series).map(([id, s]) => `<option value="${esc(id)}">${esc(s.name.split(' / ')[0])} (${esc(s.routes)})</option>`).join('');
  const svg = $('#fcChart');
  let cur = '';
  const draw = w => {
    let pts;
    if (!cur) pts = f.system.slice(-120).map(r => ({ d: r.d, y: r.y, p: r.p }));
    else { const s = f.series[cur]; const d0 = new Date(s.d0 + 'T12:00'); pts = s.y.map((y, i) => ({ d: new Date(d0.getTime() + i * 864e5).toISOString().slice(0, 10), y, p: s.p[i] })); }
    const h = Math.min(300, Math.max(220, w * 0.42)), p = { l: 50, r: 12, t: 12, b: 26 };
    const max = Math.max(...pts.flatMap(q => [q.y, q.p])) * 1.08;
    const x = lin(0, pts.length - 1, p.l, w - p.r), y = lin(0, max, h - p.b, p.t);
    let o = ticks(max, 4).map(t => `<g class="grid"><line x1="${p.l}" x2="${w - p.r}" y1="${y(t)}" y2="${y(t)}"/></g><text x="${p.l - 8}" y="${y(t) + 4}" text-anchor="end">${short(t)}</text>`).join('');
    let lastM = '';
    pts.forEach((q, i) => { const m = q.d.slice(0, 7); if (m !== lastM && q.d.slice(8) <= '07') { lastM = m; o += `<text x="${x(i)}" y="${h - 6}">${new Date(q.d + 'T12:00').toLocaleString('en-US', { month: 'short' })}</text>`; } });
    const line = k => pts.map((q, i) => `${x(i).toFixed(1)},${y(q[k]).toFixed(1)}`).join(' ');
    const roll = k => pts.map((q, i) => { const s7 = pts.slice(Math.max(0, i - 6), i + 1); return `${x(i).toFixed(1)},${y(s7.reduce((a, b) => a + b[k], 0) / s7.length).toFixed(1)}`; }).join(' ');
    o += `<polyline fill="none" stroke="var(--ink-3)" stroke-width="1" points="${line('y')}" opacity=".35"/>`;
    o += `<polyline fill="none" stroke="var(--verm)" stroke-width="2.2" points="${roll('p')}"/><polyline fill="none" stroke="var(--ink)" stroke-width="2.2" points="${roll('y')}"/>`;
    o += `<rect class="hit" x="${p.l}" y="${p.t}" width="${w - p.l - p.r}" height="${h - p.t - p.b}" fill="transparent"/><line id="fcCur" y1="${p.t}" y2="${h - p.b}" stroke="var(--ink-3)" visibility="hidden"/>`;
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.setAttribute('height', h); svg.innerHTML = o;
    const hit = svg.querySelector('.hit'), cl = svg.querySelector('#fcCur');
    hit.addEventListener('mousemove', e => {
      const r = svg.getBoundingClientRect(), i = Math.round(x.inv((e.clientX - r.left) * (w / r.width)));
      const q = pts[Math.max(0, Math.min(pts.length - 1, i))]; if (!q) return;
      cl.setAttribute('x1', x(pts.indexOf(q))); cl.setAttribute('x2', x(pts.indexOf(q))); cl.setAttribute('visibility', 'visible');
      tip(`<b>${new Date(q.d + 'T12:00').toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })}</b>Actual ${fmt(q.y)} · expected ${fmt(q.p)} (${signed(q.y / q.p - 1)})`, e);
    });
    hit.addEventListener('mouseleave', () => { tip(null); cl.setAttribute('visibility', 'hidden'); });
  };
  let W = 0;
  observe(svg, w => { W = w; draw(w); });
  sel.addEventListener('change', () => { cur = sel.value; draw(W || svg.clientWidth); });

  const ex = f.explained, parts = [['none', 'No matching alert', 'var(--verm)'], ['incident', 'Disruption alert', 'var(--ink-2)'], ['recurring_weekend', 'Likely planned closure', 'var(--ink-3)'], ['planned', 'Planned work alert', 'var(--rule)']];
  $('#explain').innerHTML = parts.filter(([k]) => ex[k] > 0).map(([k, n, c]) => `<div style="flex:${ex[k]};background:${c};${k === 'planned' ? 'color:var(--ink)' : k === 'none' ? 'color:#111418' : ''}">${ex[k] > 0.08 ? pct(ex[k]) : ''}</div>`).join('');
  $('#explainKey').innerHTML = parts.filter(([k]) => ex[k] > 0).map(([k, n, c]) => `<span style="--c:${c}">${esc(n)} ${pct(ex[k])}</span>`).join('') + `<span style="--c:transparent">of ${fmt(f.n_anomalies)} station-days</span>`;
  const kindTag = { none: ['No matching alert', 'var(--verm-t)'], incident: ['Disruption', 'var(--ink-2)'], recurring_weekend: ['Likely planned', 'var(--ink-3)'], planned: ['Planned work', 'var(--ink-3)'] };
  const seen = new Set();
  const rows = f.anomalies.filter(a => { const k = a.name + a.kind; if (a.kind === 'recurring_weekend' && seen.has(k)) return false; seen.add(k); return true; });
  const order = { none: 0, incident: 1, planned: 2, recurring_weekend: 3 };
  const pick = [...rows.filter(a => a.kind === 'none').slice(0, 3), ...rows.filter(a => a.kind === 'incident').slice(0, 3), ...rows.filter(a => a.kind === 'recurring_weekend').slice(0, 1)].sort((a, b) => order[a.kind] - order[b.kind] || a.local - b.local);
  $('#anTable tbody').innerHTML = pick.map(a => {
    const [t, c] = kindTag[a.kind];
    return `<tr><td><b>${esc(a.name.split(' / ')[0])}</b><br><span class="note">${new Date(a.d + 'T12:00').toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })}</span></td>
      <td class="r"><b>${signed(a.pct)}</b></td><td><span class="tag" style="color:${c}">${t}</span>${a.inc ? `<div class="note" style="margin-top:4px">${esc(a.inc.h)}</div>` : ''}</td></tr>`;
  }).join('');
}

export function trust(v, s) {
  const svg = $('#scatter'), pts = v.points.filter(q => q[2] >= 300 && q[3] >= 1000);
  const ratio = v.points.reduce((a, q) => a + q[3], 0) / v.points.reduce((a, q) => a + q[2], 0);
  const omitted = v.points.length - pts.length;
  $('#scatterNote').textContent = `2024–2026. Each dot is one line in one month. ${omitted} line-months with almost no logged disruptions (mostly shuttles) are left off the log scale.`;
  observe(svg, w => {
    const h = Math.min(380, Math.max(260, w * 0.72)), p = { l: 54, r: 14, t: 12, b: 40 };
    const lg = q => Math.log10(Math.max(q, 100));
    const xs = pts.map(q => lg(q[2])), ys = pts.map(q => lg(q[3]));
    const x = lin(Math.min(...xs), Math.max(...xs), p.l, w - p.r), y = lin(Math.min(...ys), Math.max(...ys), h - p.b, p.t);
    let o = '';
    for (let e = 3; e <= 7; e++) {
      const v10 = 10 ** e;
      if (lg(v10) >= Math.min(...ys) && lg(v10) <= Math.max(...ys)) o += `<g class="grid"><line x1="${p.l}" x2="${w - p.r}" y1="${y(lg(v10))}" y2="${y(lg(v10))}"/></g><text x="${p.l - 8}" y="${y(lg(v10)) + 4}" text-anchor="end">${short(v10)}</text>`;
      if (lg(v10) >= Math.min(...xs) && lg(v10) <= Math.max(...xs)) o += `<text x="${x(lg(v10))}" y="${h - p.b + 16}" text-anchor="middle">${short(v10)}</text>`;
    }
    o += pts.map(q => `<circle cx="${x(lg(q[2])).toFixed(1)}" cy="${y(lg(q[3])).toFixed(1)}" r="2.6" fill="var(--verm)" opacity=".45"><title>${esc(q[0])} ${esc(q[1])}: Ripple ${short(q[2])} h, MTA excess ${short(q[3])} h</title></circle>`).join('');
    const mx = xs.reduce((a, b) => a + b, 0) / xs.length, my = ys.reduce((a, b) => a + b, 0) / ys.length;
    const r = xs.reduce((a, v, i) => a + (v - mx) * (ys[i] - my), 0) / Math.sqrt(xs.reduce((a, v) => a + (v - mx) ** 2, 0) * ys.reduce((a, v) => a + (v - my) ** 2, 0));
    o += `<text x="${w - p.r}" y="${h - p.b - 30}" text-anchor="end" class="t-ink" style="font-size:13px;font-weight:700">Correlation ${r.toFixed(2)} across these ${fmt(pts.length)} line-months</text><text x="${w - p.r}" y="${h - p.b - 13}" text-anchor="end">Busier lines score higher on both, so this alone proves little.</text>`;
    o += `<text x="${(p.l + w - p.r) / 2}" y="${h - 4}" text-anchor="middle">Ripple incident rider-hours (log scale)</text><text transform="translate(12 ${(p.t + h - p.b) / 2}) rotate(-90)" text-anchor="middle">MTA excess journey hours (log)</text>`;
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.setAttribute('height', h); svg.innerHTML = o;
  });
  const c = v.calibration;
  $('#trustRows').innerHTML = `
    <p><b>The stricter test.</b> Remove each line's usual level and each month's citywide swing, and the two still move together: when Ripple sees an unusually bad month on a line, the MTA's fare-card measure tends to as well. The correlation is ${c.corr_two_way_2023.toFixed(2)} over ${fmt(c.n_two_way_2023)} line-months since 2023. That is a real but moderate link, not a match.</p>
    <p><b>It adds information.</b> A model of the MTA measure built from line size and ridership explains ${pct(c.r2_baseline, 1)} of it; adding Ripple raises that to ${pct(c.r2_with_ripple, 1)}. The fitted slope suggests the delay assumptions, if anything, run low.</p>
    <p><b>It is smaller on purpose,</b> about one-${['', '', 'half', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth'][Math.round(ratio)] || Math.round(ratio) + 'th'} of the MTA total. The MTA counts all extra time against the schedule, including crowding, slow zones and planned work. Ripple counts only time traced to logged, unplanned disruptions.</p>`;
  const cav = [
    ['Rider flows are estimates', "Who rides where comes from the MTA's modelled origin-destination estimates (October 2025), scaled to each day's actual ridership and routed on the published schedule by shortest path."],
    ['Delay per rider is assumed, then tested', 'Riders passing the trouble spot lose 2–15 minutes by severity, others on the line 30% of that. Halving or raising those constants by half moves the total but not the ranking: signals stay first in all seven scenarios.'],
    ['Some durations are predicted', `About ${pct(v.imputed_share || 0.14)} of rider-hours come from alerts with a single update, whose duration the model predicts rather than observes.`],
    ['What is left out', 'Planned work, Staten Island Railway (no origin-destination data) and system-wide information notices are excluded. Overlapping disruptions on one line can double count.'],
  ];
  $('#caveats').innerHTML = cav.map(([b, p]) => `<div><b>${esc(b)}</b><p>${esc(p)}</p></div>`).join('');
}

export function sources() {
  const src = [
    ['Service Alerts, April 2020 onward', '7kct-peq7'], ['Subway Origin-Destination Ridership Estimate, 2025', 'y2qv-fytt'],
    ['Subway Hourly Ridership, 2023–2024 and 2025 onward', '5wq4-mkjj'], ['Daily Ridership and Traffic', 'sayj-mze2'],
    ['Customer Journey-Focused Metrics', 'r7qk-6tcy'], ['Subway Stations', '39hk-dx4f'], ['Subway Paths', 'tdmq-asac'],
  ];
  $('#sources').innerHTML = src.map(([n, id]) => `<li><a href="https://data.ny.gov/d/${id}">${esc(n)}</a></li>`).join('')
    + '<li>Subway GTFS static schedule (MTA developer feeds)</li><li>NYC borough boundaries (NYC Open Data)</li><li>Daily weather, Central Park (Open-Meteo archive)</li>';
}
