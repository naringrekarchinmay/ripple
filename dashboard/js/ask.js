// "Ask Ripple": Claude answers with tool calls over this page's data. Suggested questions also work offline.
import { load, $, esc, fmt, short, pct, CAUSE_LABEL } from './util.js';
import { getSample } from './ai.js';
import { sizeAlert } from './triage.js';

const NY = () => new Date(new Date().toLocaleString('en-US', { timeZone: 'America/New_York' }));
let ALL = null;
async function table() {
  if (ALL) return ALL;
  const d = await load('incidents_all.json');
  const i = Object.fromEntries(d.cols.map((c, k) => [c, k]));
  ALL = d.rows.map(r => ({ id: r[i.id], start: r[i.start], routes: String(r[i.routes]).split(' ').filter(Boolean), cause: r[i.cause], severity: r[i.severity], where: r[i.where], dur: r[i.dur], riders: r[i.riders], rh: r[i.rh] }));
  return ALL;
}
const norm = r => ({ '6X': '6', '7X': '7', FX: 'F', S: 'GS' }[r] || r);
function filter(rows, a = {}) {
  return rows.filter(r => (!a.cause || r.cause === a.cause) && (!a.route || r.routes.map(norm).includes(String(a.route).toUpperCase()))
    && (!a.station_contains || (r.where || '').toLowerCase().includes(String(a.station_contains).toLowerCase()))
    && (!a.month || r.start.startsWith(a.month)) && (!a.min_rider_hours || r.rh >= a.min_rider_hours)
    && (a.hour_from === undefined || +r.start.slice(11, 13) >= a.hour_from) && (a.hour_to === undefined || +r.start.slice(11, 13) <= a.hour_to)
    && (a.weekday === undefined || ((new Date(r.start.replace(' ', 'T')).getDay() + 6) % 7) === a.weekday)
    && (!a.weekdays_only || ((new Date(r.start.replace(' ', 'T')).getDay() + 6) % 7) < 5));
}

const CAUSES = Object.keys(CAUSE_LABEL);
// Claude's answer as text, with only **bold** and "- " bullets turned into markup.
const md = t => esc(t).replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>').replace(/^#+\s*/gm, '').replace(/^\s*[-*]\s+/gm, '• ');
const FILTER_SCHEMA = {
  cause: { type: 'string', enum: CAUSES }, route: { type: 'string', description: 'Route letter or number, e.g. A, 4, GS' },
  station_contains: { type: 'string' }, month: { type: 'string', description: 'YYYY-MM' }, min_rider_hours: { type: 'number' },
  hour_from: { type: 'integer' }, hour_to: { type: 'integer' }, weekday: { type: 'integer', description: '0=Mon … 6=Sun' }, weekdays_only: { type: 'boolean', description: 'Monday to Friday only' }
};

function tools() {
  return [
    { name: 'get_summary', description: 'Headline figures for 2026: totals vs 2025, causes (incident and rider-hour shares), line ranking, top stations, peak hours.', inputSchema: { type: 'object', properties: {} },
      execute: async () => { const s = await load('summary.json'); return { as_of: s.as_of, kpi: s.kpi, causes: s.causes, lines: s.lines.slice(0, 15), stations: s.stations.slice(0, 15).map(x => ({ name: x.name, rh: x.rh, n: x.n, top_cause: x.top_cause })), yearly: s.yearly }; } },
    { name: 'query_incidents', description: 'Search every unplanned 2026 subway disruption (Jan 1 – Nov 29). Returns count, total rider-hours and the top rows by rider-hours.',
      inputSchema: { type: 'object', properties: { ...FILTER_SCHEMA, limit: { type: 'integer' } } },
      execute: async a => { const r = filter(await table(), a).sort((x, y) => y.rh - x.rh); return { count: r.length, total_rider_hours: Math.round(r.reduce((s, x) => s + x.rh, 0)), top: r.slice(0, Math.min(a.limit || 8, 20)) }; } },
    { name: 'aggregate_incidents', description: 'Group 2026 disruptions and sum rider-hours and counts.',
      inputSchema: { type: 'object', properties: { group_by: { type: 'string', enum: ['cause', 'route', 'month', 'station', 'hour', 'weekday'] }, ...FILTER_SCHEMA }, required: ['group_by'] },
      execute: async a => {
        const g = new Map();
        for (const r of filter(await table(), a)) {
          const keys = a.group_by === 'route' ? [...new Set(r.routes.map(norm))] : [{ cause: r.cause, month: r.start.slice(0, 7), station: r.where || '(no station)', hour: +r.start.slice(11, 13), weekday: (new Date(r.start.replace(' ', 'T')).getDay() + 6) % 7 }[a.group_by]];
          for (const k of keys) { const e = g.get(k) || { key: k, count: 0, rider_hours: 0 }; e.count++; e.rider_hours += r.rh / keys.length; g.set(k, e); }
        }
        return [...g.values()].map(e => ({ ...e, rider_hours: Math.round(e.rider_hours) })).sort((x, y) => y.rider_hours - x.rider_hours).slice(0, 25);
      } },
    { name: 'size_alert', description: 'Run Ripple\'s models on the text of a service alert: predicted duration, riders exposed, rider-hours, percentile.', inputSchema: { type: 'object', properties: { text: { type: 'string' } }, required: ['text'] },
      execute: async a => { const r = await sizeAlert(a.text, NY(), false); return { ...r, riders: Math.round(r.riders), rh: Math.round(r.rh), minutes: Math.round(r.minutes) }; } },
    { name: 'get_method', description: 'How Ripple works, its validation figures and limitations.', inputSchema: { type: 'object', properties: {} },
      execute: async () => { const v = await load('validation.json'); return { calibration: { headline_correlation: v.calibration.corr_two_way_2023, headline_note: 'Line and month fixed effects, 2023+, vs MTA excess journey time; quote this one.', n: v.calibration.n_two_way_2023 }, classifier: v.classifier, locate: v.locate, duration: { mae_model: v.duration.mae_model, mae_baseline_cause_severity_median: v.duration.mae_baseline_cause_severity_median, auc: v.duration.auc_long45_model }, assumptions: 'Delay per rider through the incident: 2/5/10/15 min by severity; others on line 30%; unlocated alerts 50%. Flows from MTA O-D estimates Oct 2025 scaled to daily ridership; shortest-path routing on GTFS. Planned work, SIR, system-wide notices excluded.' }; } },
  ];
}

const SUGGEST = [
  ['Which lines lost the most rider-hours to signal problems?', async () => {
    const r = (await tools()[2].execute({ group_by: 'route', cause: 'signals' })).slice(0, 5);
    return `Signal and switch problems cost these lines the most rider-hours in 2026:\n${r.map((x, i) => `${i + 1}. ${x.key} line: ${short(x.rider_hours)} rider-hours over ${fmt(x.count)} disruptions`).join('\n')}`;
  }],
  ['What was the worst disruption in October?', async () => {
    const r = await tools()[1].execute({ month: '2026-10', limit: 1 }); const x = r.top[0];
    return x ? `The costliest disruption in October 2026 began ${new Date(x.start.replace(' ', 'T')).toLocaleString('en-US', { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })} on the ${x.routes.join(' ')}${x.where ? ` at ${x.where}` : ''}: ${CAUSE_LABEL[x.cause] || x.cause}, about ${Math.round(x.dur)} minutes, an estimated ${short(x.rh)} rider-hours for ${short(x.riders)} riders on the affected lines. October had ${fmt(r.count)} unplanned disruptions in all.` : 'No October disruptions found.';
  }],
  ['How much do police incidents cost riders at rush hour?', async () => {
    const all = await tools()[1].execute({ cause: 'police' }), am = await tools()[1].execute({ cause: 'police', hour_from: 7, hour_to: 9 });
    return `Police activity caused ${fmt(all.count)} unplanned disruptions in 2026, costing an estimated ${short(all.total_rider_hours)} rider-hours. Those starting between 7 and 10 am were ${pct(am.count / all.count)} of the incidents but ${pct(am.total_rider_hours / all.total_rider_hours)} of the rider-hours.`;
  }],
  ['How accurate are the models?', async () => {
    const m = await tools()[4].execute();
    return `The cause classifier agrees with Claude's labels on ${pct(m.classifier.tfidf_word_char_lr.accuracy, 1)} of held-out alerts (keyword rules: ${pct(m.classifier.keyword_rules.accuracy)}). The parser finds the same station ${pct(m.locate.loc_accuracy)} of the time. The duration model's average error is ${m.duration.mae_model.toFixed(1)} min against ${m.duration.mae_baseline_cause_severity_median.toFixed(1)} for the best simple baseline. With each line's usual level and each month's citywide swing removed (2023–2026), Ripple's estimates still correlate ${m.calibration.corr_two_way_2023.toFixed(2)} with the MTA's own excess journey time.`;
  }],
];

export function askUI() {
  const log = $('#log'), form = $('#askForm'), input = $('#askIn'), qs = $('#qs');
  const history = [];
  const add = (role, html) => { log.querySelector('.empty')?.remove(); const d = document.createElement('div'); d.className = `msg ${role}`; d.innerHTML = html; log.appendChild(d); log.scrollTop = log.scrollHeight; return d; };
  qs.innerHTML = SUGGEST.map(([q], i) => `<button type="button" class="chip" data-q="${i}">${esc(q)}</button>`).join('');
  form.hidden = true;
  const empty = add('a', 'The answer appears here.'); empty.classList.add('empty');
  $('#askMeta').textContent = 'Pick a question; the answer is computed from this page\'s data. When the page runs with live AI, you can also ask your own.';
  // No timeout here: live AI can connect well after load, and the box should appear whenever it does.
  getSample().then(s => {
    if (s) { form.hidden = false; $('#askMeta').textContent = 'Claude answers with tool calls over this page\'s data: every 2026 disruption, the rankings and the models. Ask anything, or start with a question below.'; }
  });
  qs.addEventListener('click', async e => {
    const b = e.target.closest('[data-q]'); if (!b) return;
    b.remove(); if (!qs.children.length) qs.hidden = true;
    const [q, offline] = SUGGEST[+b.dataset.q];
    const s = await getSample(300);
    if (s) return ask(q);
    add('u', esc(q)); const a = add('a', '…'); a.textContent = await offline();
  });
  form.addEventListener('submit', e => { e.preventDefault(); const q = input.value.trim(); if (q) { input.value = ''; ask(q); } });
  let ctl = null;
  async function ask(q) {
    add('u', esc(q));
    const a = add('a', '<span class="tools">Thinking…</span>');
    const s = await getSample(1500);
    if (!s) { a.textContent = 'Live AI isn\'t available in this view, so only the suggested questions can be answered here.'; return; }
    history.push({ role: 'user', content: history.length ? q : `You are Ripple, an analyst of New York City subway disruptions for a transit executive. Answer only from the tools; say "est." for rider-hours (they are model estimates); be concise (under 120 words), lead with the answer, write plain text (you may use **bold** and lines starting "- "; no headings or tables), use exact figures from tool results, and say plainly when the data cannot answer. Data covers unplanned disruptions Jan 1 – Nov 29, 2026, from MTA open data. Question: ${q}` });
    ctl?.abort(); ctl = new AbortController();
    const used = [];
    const wrapped = tools().map(t => ({ ...t, execute: async (args) => { used.push(t.name); a.querySelector('.tools') && (a.querySelector('.tools').textContent = `Looking up: ${used.join(', ')}`); return t.execute(args || {}); } }));
    try {
      const r = await s(history, { tools: wrapped, signal: ctl.signal, modelTier: 'default',
        onText: ({ text }) => { a.innerHTML = (used.length ? `<div class="tools">Used ${esc(used.join(', '))}</div>` : '') + md(text); log.scrollTop = log.scrollHeight; } });
      a.innerHTML = (used.length ? `<div class="tools">Used ${esc(used.join(', '))}</div>` : '') + md(r.text);
      history.push({ role: 'assistant', content: r.text });
    } catch (e) {
      history.pop();
      a.textContent = e?.code === 'rate_limited' ? 'Too many questions just now; try again in a minute.' : e?.code === 'not_granted' ? 'Live AI was not allowed for this page.' : 'That question could not be answered just now.';
    }
  }
}
