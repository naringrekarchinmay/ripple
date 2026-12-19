---
name: Ripple
description: A front-page data investigation of what NYC subway disruptions cost riders, in rider-hours.
colors:
  paper: "#ffffff"
  paper-dark: "#0f1417"
  paper-2: "#f4f6f7"
  paper-2-dark: "#161d21"
  water: "#d7e2e8"
  water-dark: "#1b2830"
  coast: "#b8c6ce"
  coast-dark: "#2c3c45"
  ink: "#111418"
  ink-dark: "#eef2f4"
  ink-2: "#3f464d"
  ink-2-dark: "#c3ccd2"
  ink-3: "#5f676f"
  ink-3-dark: "#94a0a8"
  rule: "#dde2e5"
  rule-dark: "#26323a"
  rule-2: "#eef1f3"
  rule-2-dark: "#1c252b"
  vermilion: "#e2401a"
  vermilion-dark: "#ff5a32"
  vermilion-text: "#b8300d"
  vermilion-text-dark: "#ff6a45"
  heat-1: "#ffe1a6"
  heat-1-dark: "#4a3410"
  heat-2: "#ffb000"
  heat-2-dark: "#c98a00"
  heat-3: "#f2471c"
  heat-3-dark: "#f0552a"
  heat-4: "#9e0b3b"
  heat-4-dark: "#d8264f"
  ok: "#1d6b4f"
  ok-dark: "#5fd3a6"
  focus: "#1f3fbf"
  focus-dark: "#8ea6ff"
typography:
  billboard:
    fontFamily: "Libre Franklin, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(64px, 9vw, 128px)"
    fontWeight: 900
    lineHeight: 0.9
    letterSpacing: "-0.05em"
  display:
    fontFamily: "Libre Franklin, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(32px, 3.7vw, 48px)"
    fontWeight: 800
    lineHeight: 1.04
    letterSpacing: "-0.032em"
  headline:
    fontFamily: "Libre Franklin, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(30px, 3.6vw, 46px)"
    fontWeight: 800
    lineHeight: 1.06
    letterSpacing: "-0.025em"
  figure:
    fontFamily: "Libre Franklin, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(26px, 2.6vw, 34px)"
    fontWeight: 800
    lineHeight: 1.05
    letterSpacing: "-0.03em"
    fontFeature: "\"tnum\", \"lnum\""
  title:
    fontFamily: "Libre Franklin, Helvetica Neue, Arial, sans-serif"
    fontSize: "18px"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.01em"
  body:
    fontFamily: "Libre Franklin, Helvetica Neue, Arial, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.55
    fontFeature: "\"tnum\""
  narrative:
    fontFamily: "Source Serif 4, Georgia, serif"
    fontSize: "18px"
    fontWeight: 400
    lineHeight: 1.55
  note:
    fontFamily: "Libre Franklin, Helvetica Neue, Arial, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Libre Franklin, Helvetica Neue, Arial, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.3
rounded:
  hair: "3px"
  sm: "6px"
  md: "8px"
  lg: "10px"
  xl: "12px"
  pill: "999px"
spacing:
  xs: "6px"
  sm: "8px"
  md: "12px"
  lg: "14px"
  gutter: "clamp(16px, 4vw, 48px)"
  band: "clamp(56px, 8vw, 104px)"
  max: "1240px"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.sm}"
    padding: "0 18px"
    height: "44px"
  button-primary-hover:
    backgroundColor: "{colors.vermilion}"
    textColor: "{colors.paper}"
  button-play:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.pill}"
    size: "40px"
  chip:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.pill}"
    padding: "7px 12px"
    height: "36px"
    typography: "{typography.note}"
  input-field:
    backgroundColor: "{colors.paper-2}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "10px 12px"
    height: "44px"
  tool-card:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.lg}"
    padding: "14px"
  map-overlay:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.lg}"
    padding: "10px 14px 12px"
  nav-link:
    textColor: "{colors.ink-2}"
    rounded: "{rounded.sm}"
    padding: "8px 10px"
  nav-link-active:
    backgroundColor: "{colors.paper-2}"
    textColor: "{colors.ink}"
  tooltip:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.sm}"
    padding: "8px 10px"
    typography: "{typography.note}"
---

# Design System: Ripple

## Overview

**Creative North Star: "The Front-Page Investigation"**

Ripple reads like a newspaper's data desk took one question seriously: what does a disruption cost the people on the train. The ground is paper-white, the type is ink, and New York is drawn precisely as white land on cool slate water. One data colour family, amber into vermilion into crimson, carries lost time and nothing else. Every other mark is ink or a grey of ink, so the heat is always the loudest thing on the page.

Density is editorial rather than administrative. Each section opens on one finding set as a headline (and, where it earns it, a billboard figure), then gives ranked evidence and a working tool. Structure comes from hairline rules and a heavy ink top rule over figure strips, not from cards. Annotations are written directly on the graphics: callouts with leader lines on the map, labels on the bars, the chart's own words in its own space.

A dark rendition of the same palette follows the viewer's theme. Light is primary because the work is shown on a lit meeting-room screen. Every colour token is a `light-dark()` pair, so the two themes are one system, not two.

**Key Characteristics:**
- Paper-white ground, ink #111418 text, slate water, white land.
- One heat ramp for lost time (amber, vermilion, crimson), as thick translucent strokes and ripple rings.
- Vermilion marks the finding; everything not the finding is ink-2 or ink-3.
- Libre Franklin at heavy weights for headlines, figures and UI; Source Serif 4 only for narrative prose.
- Tabular numerals everywhere; hairline rules for structure.
- Subway route colours appear only as thin line strokes and lettered bullets, as functional line identity.

## Colors

A near-monochrome ink-on-paper palette with one warm sequential ramp reserved for the data.

### Primary
- **Vermilion** (`vermilion` / `vermilion-dark`): the finding. Headline emphasis (the percentages in the hero headline), the signals series in every cause chart, the predicted line in model charts, the billboard figure, hover on links and the primary button, the selected incident's rider-hours, ripple rings and hot-station dots on the map, the range accent on scrubbers, and the replay's lit disruption segment and glow.

- **Vermilion Text** (`vermilion-text` / `vermilion-text-dark`, `--verm-t`): the same finding, darkened for small text so it clears 4.5:1 on paper, paper-2 and slate water. Marks (lines, dots, bars, rings) keep `vermilion`; any vermilion text under 24px uses `vermilion-text`.

### Secondary: the Heat Ramp
- **Pale Amber** (`heat-1`), **Signal Amber** (`heat-2`), **Hot Vermilion** (`heat-3`), **Deep Crimson** (`heat-4`): a four-stop sequential ramp for rider-hours lost. On the map it is interpolated per segment (`heat(t)` in `js/util.js`), with stroke width growing with value (up to 18px) and alpha 205 in light, 110 to 240 in dark. The hour-by-day heat grid, replay station dots, legend ramp and the percentile bar all draw from it. Single-value bars use `heat-3`. In dark the low stop drops to a dim umber so low values recede into the dark ground instead of glowing.

### Neutral
- **Paper** (`paper`): page ground, tool cards, panels, the land fill on maps (`--land` resolves to the same pair).
- **Paper Two** (`paper-2`): alternate section bands, input wells, hover and selected rows, active nav link.
- **Slate Water** (`water`): the hero and replay map stage; the city sits on it.
- **Coastline** (`coast`): shoreline strokes and the 1px border on every overlay that floats over the map (triage card, scrubber, legend, replay bar), plus the dividers in the hero figure strip.
- **Ink** (`ink`): text, the 2px top rule over figure strips, primary and play buttons, the tooltip ground, the footer ground, the rider-flow particles on the map.
- **Ink Two / Ink Three** (`ink-2`, `ink-3`): secondary text and every non-finding data series. Ink-2 for causes that rise in rank, ink-3 for the rest, baselines and comparison bars.
- **Rule / Rule Two** (`rule`, `rule-2`): hairlines. Rule for section borders, axes, table heads and panel outlines; Rule Two for row dividers, chart grids and empty bar tracks.

### Functional
- **Live Green** (`ok`): only the live-AI status dot. **Focus Blue** (`focus`): only focus outlines. Neither appears as decoration.
- **Route colours** (published GTFS values, in `ROUTE_COLOR` in `js/util.js`): line identity only. Bullets always carry the route letter; N, Q, R, W and L take ink text on their light fills.

### Named Rules
**The One Heat Rule.** The amber-vermilion-crimson ramp means rider-hours lost and nothing else. No other quantity, category or decoration may use it.

**The Vermilion Verdict Rule.** In any chart, exactly one series is the finding and it is vermilion; every other series is ink-2 or ink-3. If two things are vermilion, one of them is wrong.

**The Route Colour Is Identity Rule.** Route colours appear only as thin network strokes (1.6px on the hero map at alpha 230 light / 200 dark) and as lettered bullets. They never encode data. In replay, the affected routes stay coloured at 2px and the rest dim to near-transparent.

## Typography

**Display Font:** Libre Franklin (with Helvetica Neue, Arial)
**Narrative Font:** Source Serif 4 (with Georgia)

**Character:** A news grotesk set heavy and tight for headlines, figures and every control, so numbers hit like headlines; a quiet text serif reserved for the sentences that explain them.

### Hierarchy
- **Billboard** (900, clamp(64px, 9vw, 128px), 0.9, -0.05em, vermilion): reserved, at most one on the whole page. Currently unused: key multiples are written as on-chart annotations instead, so no figure competes with a section headline.
- **Display** (800, clamp(32px, 3.7vw, 48px), 1.04, -0.032em, max 19ch): the hero finding only; `em` inside it is upright vermilion, not italic.
- **Headline** (800, clamp(30px, 3.6vw, 46px), 1.06, -0.025em, max 22ch, balanced): each section's finding, stated as a sentence.
- **Figure** (800, clamp(26px, 2.6vw, 34px), 1.05, -0.03em): hero figure strip; model cards step up to 900 at clamp(30px, 3.2vw, 42px); in-tool results at 22px.
- **Title** (700, 18px, 1.25, -0.01em): chart and panel titles, written as a plain description of what is plotted.
- **Body** (400, 16px, 1.55): UI and short copy.
- **Narrative** (Source Serif 4, 400, 18px, 1.55 to 1.6, max 62ch, ink-2 for ledes): section ledes and the AI brief. The hero lede steps down to 16px / 48ch.
- **Note** (400, 13px, 1.45, ink-3, max 70ch): chart notes, method captions, chips, tooltips.
- **Label** (400 to 700, 11 to 12px, ink-2 or ink-3): chart text, legend, table heads (600, 12px), map borough names (600, 11px, +0.02em).

### Named Rules
**The Two Voices Rule.** If it is a number, a control, a label or a headline, it is Franklin. If it is a paragraph that explains, it is Source Serif 4. Serif never sets a figure or a button.

**The Tabular Rule.** The body runs `tabular-nums`; figures align in every strip, table and ranking.

## Layout

The hero is full-bleed and fills at least the viewport (min 720px): the map covers it, the copy column floats over the left (width min(560px, 44vw)), and the map's fit shifts the city into the remaining right portion, rotated 29 degrees so Manhattan's grid stands upright. The hour scrubber floats at the map's foot, the legend at its top right. Below 760px the hero stacks: copy, legend, map (62vh, min 420px), scrubber, and the map drops its rotation and on-map callouts.

Below the hero, a sticky 52px translucent nav, then full-width section bands (padding clamp(56px, 8vw, 104px) by the page gutter clamp(16px, 4vw, 48px), 1px rule between, alternate bands on paper-2) holding content at max 1240px. A section head is a two-column grid (1.25fr headline, 1fr lede, aligned to the baseline); evidence sits in 1:1 or 1.3:1 two-column grids with gaps of clamp(28px, 4vw, 56px). Everything collapses to one column at 980px.

Internal rhythm is tight and small-stepped: 6, 8, 10, 12, 14px inside tools and lists; section-head margin clamp(32px, 4vw, 52px). Figure strips are equal columns divided by 1px vertical rules, never boxed.

## Elevation & Depth

The page is flat paper. Depth exists only where something floats over the map: those overlays are translucent paper (88 to 95% via `color-mix`) with a 1px coastline border and a light backdrop blur (6px; 8px on the sticky nav). The triage card, the hero's primary action, is the single surface that carries a shadow. Map labels lift off the geography with a land-coloured text halo, not a box shadow.

### Shadow Vocabulary
- **Tool lift** (`box-shadow: 0 10px 30px -12px rgb(17 20 24 / .28)`): the triage card only.
- **Live halo** (`box-shadow: 0 0 0 3px color-mix(in srgb, var(--ok) 25%, transparent)`): the live-AI status dot.
- **Map label halo** (`text-shadow: 0 0 2px var(--land), 0 0 4px var(--land), 0 0 7px var(--land)`): callouts and borough names on the map.

### Named Rules
**The Flat Paper Rule.** Content on paper never casts a shadow. Lift is reserved for things that float over the map, and a shadow for the one primary tool.

## Shapes

Small, practical corners. Bars, heat cells and inline label backings take 2 to 3px; buttons, inputs, nav links and the tooltip 6px; the legend, ask input and replay bar 8px; map overlays and the triage card 10px; the replay and ask panels 12px; chips, tags and route bullets are full pills or circles. Lines on the map use rounded joints; heat strokes keep square caps so segments butt cleanly. Rules are 1px hairlines, with a 2px ink rule as the one heavy line that opens a figure strip.

## Components

### Pipeline
The prediction section shows the three models as a number-free sequence: three columns under a 2px ink rule, joined by ink arrowheads on the rule. Each step has a title, one serif sentence on what it does, and its accuracy as a Franklin sentence with the figure in 800 ink, not as a big number.

### Buttons
Decisive and ink-solid.
- **Shape:** gently rounded (6px); play buttons are 38 to 40px ink circles with a filled triangle or pause glyph drawn as inline SVG.
- **Primary ("Size it"):** ink ground, paper text, 700 weight, 44px min height, 0 18px padding. Hover turns it vermilion with white text. Disabled drops to 55% opacity with a progress cursor.
- **Focus:** a 2.5px focus-blue outline at 2px offset, everywhere.

### Chips
- **Style:** paper ground, 1px rule border, ink-2 text at 13px, pill, 36px min height.
- **Hover:** border to ink-3, text to ink. Used for the triage examples and suggested questions.

### Cards / Containers
- **Tool card (triage):** paper, 1px coastline border, 10px corners, 14px padding, the tool-lift shadow.
- **Panels (replay, ask):** paper, 1px rule border, 12px corners, no shadow.
- **Figure strips:** not cards. A 2px ink top rule, equal columns split by 1px rules, figure over a 13px caption; change values in 700 vermilion.

### Inputs / Fields
- **Style:** paper-2 well, 1px rule border, 6px corners (8px on the ask field), 16px text, 44px min height.
- **Focus:** 2px focus-blue outline at zero offset and the well brightens to paper.

### Navigation
- **Style:** sticky 52px bar, 94% paper with 8px blur and a rule underline; the Ripple mark at 17px 900, then 14px ink-2 links with 8px 10px padding and 6px corners. Hover and the active section take ink text on paper-2. Scrolls horizontally on narrow screens.

### Map Overlays (signature)
The scrubber and legend float over the slate water: translucent paper, 1px coastline border, 10px (scrubber) or 8px (legend) corners. The scrubber pairs an ink play circle with a label row (13px ink-2, current hour in 800 ink) and a vermilion-accented range. The legend shows the four-stop heat ramp as an 8px bar with "fewer" and "more" at its ends.

### On-Graphic Callouts (signature)
Annotations live on the map: a station name in bold over a one-line ink-2 caption, each on a 90% land-coloured backing with 3px corners and a land halo, joined to its point by a 1px ink leader that bends to the label when labels are pushed apart to avoid collisions. Borough names are 11px 600 ink-3 and hide when a callout covers them.

### Ranked Rows
HTML bar rows: a route bullet or rank, a 22px bar on a rule-2 track (3px corners) with its label set inside in 12px 600 ink, and the value right-aligned in 700. Bars grow from the left with the long ease-out. The finding row is vermilion; the rest are heat-3 for rider-hours or ink-3 for comparisons.

### Tooltip
Ink ground, paper text, 13px, 6px corners, 8px 10px padding, max 280px, fading in over 0.12s. The map's deck.gl tooltip matches it.

### Motion
One easing, a long ease-out (`cubic-bezier(.16, 1, .3, 1)`): sections reveal by rising 18px over 0.8s; tool results rise 8px over 0.5s; bars and the percentile bar grow over 0.8 to 0.9s. The hero map autoplays the day (about 96 seconds per day) with rider-flow trails and two staggered ripple rings per hot station. Reduced motion stops all CSS animation and transitions, does not autoplay the map, and freezes the in-hour drift.

## Do's and Don'ts

### Do:
- **Do** state each section's finding as a full-sentence headline (800, clamp(30px, 3.6vw, 46px)) before any chart.
- **Do** colour exactly one series vermilion per chart and set the rest in ink-2 / ink-3.
- **Do** draw lost time with the four-stop heat ramp, as thick translucent strokes whose width also scales with value.
- **Do** write annotations directly on the graphic, with a 1px ink leader and a land-coloured halo.
- **Do** open figure strips with a 2px ink rule and divide columns with 1px rules.
- **Do** give every colour a `light-dark()` pair and resolve it at draw time for canvas and WebGL layers.
- **Do** show the route letter in every route bullet; use ink text on the yellow and grey lines.

### Don't:
- **Don't** use the heat ramp for anything other than rider-hours lost.
- **Don't** use route colours to encode data or as decoration; they are line identity only.
- **Don't** box figures in equal KPI cards on a grey ground; figures sit in ruled strips on paper.
- **Don't** set figures, labels or controls in Source Serif 4.
- **Don't** add shadows to content on paper; the triage card is the only shadowed surface.
- **Don't** use any MTA logo, wordmark or official visual identity.
