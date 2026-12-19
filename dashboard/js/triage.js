// Hero triage: size a disruption from its first alert. Claude parses the text when the page can ask it;
// otherwise the on-device classifier + parser do. Duration and exposure models always run on-device.
import { load, $, esc, fmt, short, dur, pct, bullets, CAUSE_LABEL } from './util.js';
import { classify, predictDuration, routesIn, makeMatcher, locate, direction, exposure, percentile, ALIAS } from './models.js';
import { getSample } from './ai.js';

const EXAMPLES = [
  { text: 'Uptown 4 5 trains are delayed while we address a signal problem at 14 St-Union Sq.', at: [2, 8, 10] },
  { text: 'Downtown A C trains are delayed while EMS responds to someone in need of medical help at 59 St-Columbus Circle.', at: [4, 19, 5] },
  { text: 'No E service between Queens Plaza and Jamaica Center while we address a switch problem near Jackson Hts-Roosevelt Av.', at: [6, 14, 0] },
];

let M = null;
async function models() {
  if (M) return M;
  const [cm, dm, T] = await Promise.all([load('cause_model.json'), load('duration_model.json'), load('triage.json')]);
  M = { cm, dm, T, match: makeMatcher(T.route_stops) };
  return M;
}

function statusOf(t) {
  t = t.toLowerCase(); const s = [];
  if (/no .*service|suspended|not running/.test(t)) s.push(/entire|all .* suspended/.test(t) ? 'suspended' : 'part-suspended');
  if (/severe/.test(t)) s.push('severe-delays');
  else if (/delay/.test(t)) s.push('delays');
  if (/express/.test(t) && /local/.test(t)) s.push('express-to-local');
  if (/running (via|on the)|rerouted/.test(t)) s.push('reroute');
  if (/bypass|skip/.test(t)) s.push('stops-skipped');
  return s.length ? s : ['delays'];
}

export async function sizeAlert(text, when, useAI = true) {
  const { cm, dm, T, match } = await models();
  let routes = routesIn(text), parsedBy = 'on-device models';
  let cause, severity, loc_type, s1, s2, dir, aiNote = '';
  const status = statusOf(text);
  if (useAI) {
    const sample = await getSample(400);
    if (sample) {
      try {
        const r = await sample.json(
          'Extract structured fields from this New York City subway service alert. Reply with JSON only: ' +
          '{"routes":["route letters/numbers affected, e.g. 4, A, GS for 42 St shuttle"],"direction":"north|south|both|unknown",' +
          '"incident_station":"station name exactly as written, or empty","segment_from":"","segment_to":"",' +
          '"cause":"one of signals, track, power, train_mechanical, brakes_activated, medical, person_on_track, police, fire_smoke_debris, crew, weather, other",' +
          '"severity":"minor|moderate|major|suspension"}.\nAlert: ' + text, { modelTier: 'default' });
        if (r && typeof r === 'object') {
          const rr = (r.routes || []).map(x => ALIAS[String(x).toUpperCase()] || String(x).toUpperCase()).filter(x => T.route_stops[x]);
          if (rr.length) routes = [...new Set(rr)];
          if (CAUSE_LABEL[r.cause]) cause = r.cause;
          if (['minor', 'moderate', 'major', 'suspension'].includes(r.severity)) severity = r.severity;
          dir = r.direction === 'north' ? 0 : r.direction === 'south' ? 1 : r.direction === 'both' ? 'both' : undefined;
          const a = r.segment_from && match(r.segment_from, routes), b = r.segment_to && match(r.segment_to, routes), c = r.incident_station && match(r.incident_station, routes);
          if (c) { loc_type = 'at'; s1 = c; } else if (a && b) { loc_type = 'segment'; s1 = a; s2 = b; }
          parsedBy = 'Claude';
        }
      } catch (e) { aiNote = e?.code === 'not_granted' ? '' : ' (live AI unavailable, used on-device models)'; }
    }
  }
  const x = `${routes.join(' ')} | ${status.join(' | ')} | ${text}`.toLowerCase();
  const cc = classify(x, cm), sc = classify(x, cm.severity_model);
  cause = cause || cc.label; severity = severity || sc.label;
  if (!loc_type) [loc_type, s1, s2] = locate(text, routes, match);
  if (dir === undefined) dir = direction(text, routes, T.terminals, T.term_boro);
  const minutes = predictDuration(dm, { cause, severity, status, routes, loc_type, dir: String(dir), date: when, text });
  const dirs = dir === 0 || dir === 1 ? [dir] : [0, 1];
  const ex = exposure(T, { routes, dirs, loc_type, s1, s2, date: when, minutes, severity });
  const names = Object.fromEntries(Object.values(T.route_stops).flat());
  return { routes, cause, severity, loc_type, where: [s1, s2].filter(Boolean).map(s => names[s] || s).join(' – '), dir, minutes, ...ex,
    pctile: percentile(T, ex.rh), parsedBy: parsedBy + aiNote, confidence: cc.p };
}

export function triageUI() {
  const form = $('#triage'), ta = $('#alertText'), out = $('#tout'), go = $('#goBtn');
  let when = nowNY();
  form.querySelectorAll('[data-ex]').forEach(b => b.addEventListener('click', () => {
    const e = EXAMPLES[+b.dataset.ex]; ta.value = e.text; when = dayAt(...e.at); run();
  }));
  form.addEventListener('submit', e => { e.preventDefault(); run(); });
  ta.addEventListener('keydown', e => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); run(); } });
  async function run(useAI = true) {
    const text = ta.value.trim();
    if (text.length < 12) { out.className = 'tout on'; out.innerHTML = '<p class="tmeta">Paste the text of a subway service alert, or pick an example above.</p>'; return; }
    go.disabled = true; go.textContent = 'Sizing…';
    try {
      const r = await sizeAlert(text, when, useAI);
      if (!r.routes.length) {
        out.className = 'tout on';
        out.innerHTML = `<p class="tmeta"><b>Couldn't read this as a service alert.</b> Ripple needs at least one subway line (for example "4 5 trains" or "A C") to size it. Paste the alert text, or try an example above.</p>`;
        return;
      }
      const dirTxt = r.dir === 0 ? 'northbound' : r.dir === 1 ? 'southbound' : 'both directions';
      out.className = 'tout on';
      out.innerHTML = `<div class="tgrid">
        <div><b>${short(r.riders)}</b><span>riders on the affected lines while it lasts</span></div>
        <div><b>${dur(r.minutes)}</b><span>predicted duration</span></div>
        <div><b>${short(r.rh)}</b><span>rider-hours lost, est.</span></div>
        <div><b>${r.pctile >= 99 ? '>99' : r.pctile}%</b><span>of 2026 disruptions were smaller</span></div></div>
        <div class="pbar"><i style="width:0"></i></div>
        <p class="tmeta">Read as <b>${esc(CAUSE_LABEL[r.cause] || r.cause)}</b>, ${esc(r.severity)}, ${bullets(r.routes)} ${esc(dirTxt)}${r.where ? ` at <b>${esc(r.where)}</b>` : ', no station named'}.
        </p><p class="tmeta" style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><label style="display:inline-flex;gap:8px;align-items:center">If posted <select id="tWhen" aria-label="Posted at">${whenOptions(when)}</select></label><span class="ai-tag"><span class="dot${r.parsedBy.startsWith('Claude') ? ' live' : ''}"></span>Parsed by ${esc(r.parsedBy)}</span></p>`;
      requestAnimationFrame(() => { const i = out.querySelector('.pbar i'); if (i) i.style.width = Math.max(2, r.pctile) + '%'; });
      out.querySelector('#tWhen').addEventListener('change', e => { when = new Date(+e.target.value); run(false); });
    } catch (e) {
      out.className = 'tout on'; out.innerHTML = `<p class="tmeta">Couldn't size that alert: ${esc(e.message || e)}. Try including the line and a station name.</p>`;
    } finally { go.disabled = false; go.textContent = 'Size it'; }
  }
  return { run };
}

function nowNY() { return new Date(new Date().toLocaleString('en-US', { timeZone: 'America/New_York' })); }
function dayAt(dow, h, m) { const d = nowNY(); d.setDate(d.getDate() + ((dow - d.getDay() + 7) % 7)); d.setHours(h, m, 0, 0); return d; }
function whenOptions(cur) {
  const opts = [];
  for (const [dow, label] of [[2, 'Tue'], [6, 'Sat']]) for (const h of [5, 8, 12, 17, 21, 1]) {
    const d = dayAt(dow, h, 0); opts.push([d, `${label} ${h === 0 ? '12' : h > 12 ? h - 12 : h} ${h < 12 ? 'am' : 'pm'}`]);
  }
  const has = opts.some(([d]) => d.getDay() === cur.getDay() && d.getHours() === cur.getHours());
  if (!has) opts.unshift([cur, cur.toLocaleString('en-US', { weekday: 'short', hour: 'numeric', minute: '2-digit' })]);
  return opts.map(([d, l]) => `<option value="${d.getTime()}"${d.getDay() === cur.getDay() && d.getHours() === cur.getHours() ? ' selected' : ''}>${esc(l)}</option>`).join('');
}
