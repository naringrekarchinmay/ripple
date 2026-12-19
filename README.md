# Ripple — what subway disruptions cost riders

An independent analysis built on MTA open data. Ripple prices every unplanned subway disruption since April 2020 in **rider-hours**: who was on the broken part of the network, and for how long. It is not an MTA product.

**Live demo:** https://naringrekarchinmay.github.io/ripple/

![Ripple: signal failures are 13% of subway disruptions but 32% of the time riders lose](docs/hero.jpg)

**Headline (2026, Jan 1 – Nov 29):** signal and switch failures are 13% of disruptions but 32% of rider-hours lost. That ranking holds under all seven delay assumptions tested. The worst 10% of disruptions cause 57% of the lost time. The total is an estimated 6.9M rider-hours, up 10% on 2025 while incidents rose 1.6%.

## How it works

1. **AI structures the alerts.** 124,177 service-alert events (2020–2026) are free text. Claude labelled a stratified sample of 3,947 events for cause, severity, planned/unplanned, location and direction (`data/labels/`). A TF-IDF + logistic-regression classifier is distilled from those labels. It agrees with Claude on held-out alerts 92.4% of the time; hand-written keyword rules manage 69%.
2. **Cause refined from later updates.** Alerts often post before the cause is known; for vague first-alert causes the classifier re-reads the later updates (654 refined), and planned special events such as parades are excluded. Models keep the first-alert cause.
3. **Location and direction.** A rule parser matches station mentions to GTFS stops on the alert's routes. Scored against Claude's labels, it finds the same station 84% of the time and the right direction 91%.
4. **Routing riders.** The October 2025 origin-destination estimates (10.3M rows) are routed by shortest path on the GTFS schedule graph (179,772 station pairs). This gives riders per line-direction and per stop for every hour and day type, scaled to each date's actual subway ridership.
5. **Rider impact.** Riders who pass the incident location lose 2, 5, 10 or 15 minutes depending on the worst severity the disruption reached; others on the same line-direction lose 30% of that. The window runs from the first alert to the first "resumed" update, or to the last update, with caps.
6. **Duration model (ML).** LightGBM predicts duration from the *first* alert only. Backtest: trained before July 2025, tested on 22k later disruptions. Average error is 21.7 min, against 22.2 for the cause×severity median (which needs the AI labels) and 25.0 for the status median. AUC for "over 45 minutes" is 0.80, against 0.77.
7. **Expected ridership (ML).** LightGBM sets expected station-day entries (2023–2026). Error per station is 7.3%, against 11.9% for same-day-last-week; systemwide 3.9% against 9.0%. Station shortfalls are matched to alerts or flagged as likely planned closures.
8. **Validation.** Across line-months, Ripple's estimates track the MTA's Customer Journey-Focused Metrics (excess platform + train time). With each line's average and each month's citywide swing removed, the per-rider month-to-month correlation is 0.34 (1,083 line-months, 2023–2026), and adding Ripple raises R² from 0.889 to 0.907. Ripple's total is about one-seventh of the MTA's total excess time by design: it counts only logged, unplanned disruptions.

## Dashboard

`dashboard/` is a static page: plain HTML, CSS and ES modules, deck.gl from a CDN, and data as JSON. It has:

- a hero map with rider flow and disruption heat by hour;
- the cause ranking by incidents vs riders, plus the sensitivity test;
- lines, an hour × weekday heatmap and a station ranking;
- an incident replay with alert timelines and affected trips;
- live triage of a pasted alert, running all models in the browser, with Claude parsing when available;
- expected vs actual ridership with explained anomalies;
- the validation section, the brief, and "Ask Ripple" (Claude with tool calls over the page's data).

The live-AI parts (Claude parsing alerts, Ask Ripple free-form questions, redrafting the brief) run when the page is opened as a Claude artifact. Elsewhere, including the GitHub Pages demo, the page falls back to its on-device models and suggested questions.

The JS models match Python for duration (to 1e-4) and on all 40 classifier fixtures; the JS station and direction parsers agree with Python on 99% of 300 sampled alerts.

Run locally: `python3 tools/serve.py 8765`, then open http://127.0.0.1:8765. Rebuild everything: `./run_all.sh`.

## Limits

- O-D flows are modelled estimates.
- Delay per rider is assumed (the ranking is tested against alternatives).
- 14% of rider-hours come from single-update alerts, whose duration is predicted.
- Planned work, the Staten Island Railway and system-wide notices are excluded.
- Overlapping disruptions can double count.

## Data (data.ny.gov)

- Service Alerts `7kct-peq7`
- Subway O-D 2025 `y2qv-fytt`
- Subway Hourly Ridership `wujg-7c2s`, `5wq4-mkjj`
- Daily Ridership `sayj-mze2`
- Customer Journey Metrics `r7qk-6tcy`
- Subway Stations `39hk-dx4f`
- Subway Paths `tdmq-asac`

Also: the MTA GTFS static feed, NYC borough boundaries, and Open-Meteo weather.

## License

Code: MIT (see `LICENSE`). Data comes from the sources above under their own terms. Ripple is an independent analysis and is not affiliated with or endorsed by the MTA.
