// Boot: fill figures, draw sections, start the maps, wire triage, brief and Ask Ripple.
import { $, $$, load, esc } from './util.js';
import { figures, causes, where, predict, ridership, trust, sources } from './sections.js';
import { heroMap } from './map.js';
import { triageUI } from './triage.js';
import { askUI } from './ask.js';
import { getSample } from './ai.js';

{
  const ok = !!window.deck;
  const safe = (name, fn) => Promise.resolve().then(fn).catch(e => { console.error(name, e); });

  safe('figures', async () => {
    const { s, sens, v, f } = await figures();
    causes(s, sens); where(s); predict(v); ridership(f); trust(v, s); sources();
  });
  if (ok) safe('hero', () => heroMap());
  else $('#mapLoading').textContent = 'The map needs WebGL and the mapping library, which did not load.';
  safe('triage', () => triageUI());
  safe('ask', () => askUI());
  safe('brief', brief);

  // replay starts when it comes near the viewport
  const rp = $('#replay');
  const io = new IntersectionObserver(async ([e]) => {
    if (!e.isIntersecting) return; io.disconnect();
    if (ok) { const { replay } = await import('./replay.js'); safe('replay', replay); }
  }, { rootMargin: '600px' });
  io.observe(rp);
  if (/^#incident-/.test(location.hash) && ok) import('./replay.js').then(m => safe('replay', m.replay));

  // reveal on scroll + nav highlighting
  const rv = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); rv.unobserve(e.target); } }), { rootMargin: '0px 0px -8% 0px' });
  $$('.reveal').forEach(el => rv.observe(el));
  const links = $$('.nav a');
  const so = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) links.forEach(a => a.classList.toggle('on', a.getAttribute('href') === '#' + e.target.id)); }), { rootMargin: '-45% 0px -50% 0px' });
  $$('main section[id]').forEach(s => so.observe(s));
}

async function brief() {
  const b = await load('brief.json');
  const el = $('#briefText');
  el.innerHTML = b.html;   // authored at build time by the pipeline (trusted, static)
  $('#briefMeta').textContent = b.meta;
  const s = await getSample(4000);
  const btn = $('#regen');
  if (!s) return;
  btn.hidden = false;
  btn.addEventListener('click', async () => {
    btn.disabled = true; btn.textContent = 'Redrafting…';
    try {
      const [sum, inc] = await Promise.all([load('summary.json'), load('incidents.json')]);
      const k = sum.kpi, r2 = v => +v.toPrecision(2), pc = v => Math.round(v * 1000) / 10;
      // Named, pre-rounded facts: bare field names like top10_share were misread as "the ten worst incidents".
      const facts = {
        period: `Jan 1 – ${k.through_date}, compared with the same period of 2025`,
        rider_hours_lost_est: { this_year: r2(k.rh_ytd), last_year: r2(k.rh_prev_ytd), change_pct: pc(k.rh_ytd / k.rh_prev_ytd - 1) },
        unplanned_disruptions: { this_year: k.n_ytd, last_year: k.n_prev_ytd, change_pct: pc(k.n_ytd / k.n_prev_ytd - 1) },
        share_of_rider_hours_from_worst_10_percent_of_disruptions_pct: pc(k.top10_share),
        share_of_rider_hours_from_worst_1_percent_of_disruptions_pct: pc(k.top1_share),
        causes: sum.causes.slice(0, 6).map(c => ({ cause: c.label, pct_of_disruptions: pc(c.share_n), pct_of_rider_hours: pc(c.share_rh), rider_hours_per_disruption: Math.round(c.rh_per), typical_minutes: Math.round(c.dur) })),
        lines_by_rider_hours: sum.lines.slice(0, 5).map(l => ({ line: l.route, rider_hours_est: r2(l.rh), per_1000_daily_riders: Math.round(l.rh_per_1k_daily) })),
        costliest_stations: sum.stations.slice(0, 4).map(x => ({ station: x.name, rider_hours_est: r2(x.rh), main_cause: x.top_cause })),
        worst_disruptions: inc.slice(0, 3).map(x => ({ date: x.start.slice(0, 10), lines: x.routes.join(' '), where: x.where, cause: x.cause_label, rider_hours_est: r2(x.rh), hours: Math.round(x.dur / 6) / 10 })),
      };
      const r = await s(`Write a briefing for a transit vice president about unplanned subway disruptions in 2026, using only these figures. Rider-hours are model estimates: say "est." Round as the figures are given (e.g. 6.9 million, 39,000); never add precision. Four sections with these headings, each on its own line: What changed, Where to act, Worst disruptions, What to watch. Under 230 words, no hype. In "Where to act" and "Worst disruptions" use bullet lines starting "- ", each opening with a short **bold** lead. Otherwise plain text: no tables, no other markdown.\n${JSON.stringify(facts)}`, { modelTier: 'default', cache: false });
      el.textContent = '';
      // Build the brief from Claude's text with DOM nodes only: headings, paragraphs, bullets, **bold**.
      const inline = (node, t) => t.split(/\*\*([^*]+)\*\*/).forEach((part, i) => { if (!part) return; if (i % 2) { const b = document.createElement('strong'); b.textContent = part; node.append(b); } else node.append(part); });
      const HEAD = /^(#+\s*)?\**\s*(what changed|where to act|worst disruptions|worst incidents|what to watch)\s*\**:?\s*$/i;
      let list = null;
      for (const raw of r.text.split('\n')) {
        const line = raw.trim(); if (!line) { list = null; continue; }
        const h = line.match(HEAD);
        if (h || /^#+\s/.test(line)) { const e = document.createElement('h3'); e.textContent = line.replace(/^#+\s*/, '').replace(/\*\*/g, '').replace(/:$/, ''); el.append(e); list = null; continue; }
        const li = line.match(/^(?:[-*•]|\d+[.)])\s+(.*)/);
        if (li) { if (!list) { list = document.createElement('ul'); el.append(list); } const e = document.createElement('li'); inline(e, li[1]); list.append(e); continue; }
        const e = document.createElement('p'); inline(e, line); el.append(e); list = null;
      }
      $('#briefMeta').textContent = 'Redrafted just now by Claude from the figures on this page.';
    } catch (e) { btn.textContent = 'Live AI unavailable'; return; }
    btn.disabled = false; btn.textContent = 'Redraft with live AI';
  });
}
