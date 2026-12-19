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
      const facts = { kpi: sum.kpi, causes: sum.causes.slice(0, 8), lines: sum.lines.slice(0, 8), stations: sum.stations.slice(0, 8).map(x => ({ name: x.name, rh: x.rh, top_cause: x.top_cause })),
        worst: inc.slice(0, 6).map(x => ({ start: x.start, routes: x.routes, where: x.where, cause: x.cause_label, rh: x.rh, dur: x.dur })) };
      const r = await s(`Write a briefing for a transit vice president about subway disruptions in 2026, from these figures only (rider-hours are model estimates; say "est."). Four short sections with plain headings: What changed, Where to act, Worst incidents, What to watch. Under 260 words, no hype, exact numbers. Plain text, headings on their own lines.\n${JSON.stringify(facts)}`, { modelTier: 'default', cache: false });
      el.textContent = '';
      for (const block of r.text.split(/\n{2,}/)) {
        const lines = block.split('\n'); const p = document.createElement(lines.length > 1 && lines[0].length < 40 ? 'div' : 'p');
        if (p.tagName === 'DIV') { const h = document.createElement('h3'); h.textContent = lines[0].replace(/^#+\s*/, ''); const q = document.createElement('p'); q.textContent = lines.slice(1).join(' '); p.append(h, q); }
        else p.textContent = block.replace(/^#+\s*/, '');
        el.appendChild(p);
      }
      $('#briefMeta').textContent = 'Redrafted just now by Claude from the figures on this page.';
    } catch (e) { btn.textContent = 'Live AI unavailable'; return; }
    btn.disabled = false; btn.textContent = 'Redraft with live AI';
  });
}
