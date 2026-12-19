# Subway alert labeling spec

Each input line is one NYC subway service-alert event (its FIRST message):
`{"id", "routes", "status", "text"}`.

Output exactly one JSON object per input line, same order, to the output file:

```
{"id": "...", "cause": "...", "planned": true|false, "direction": "...",
 "loc_type": "...", "loc1": "...", "loc2": "...", "severity": "..."}
```

## cause (pick one)
- `signals` — signal problem, switch problem, track circuit, interlocking, "unable to move track switches", communication/CBTC equipment
- `track` — broken rail, track defect, track condition, rail/track repairs that are urgent (not scheduled)
- `power` — loss of power, power problem, third rail, electrical
- `train_mechanical` — train with a mechanical problem, door problem, disabled train, train needing repairs, train removed for cleaning
- `brakes_activated` — "train's brakes activated" / "investigate why brakes activated" with no other cause stated
- `medical` — EMS for a sick/injured person, someone in need of medical help
- `person_on_track` — person struck by a train, unauthorized person on tracks, person walking on tracks
- `police` — NYPD activity, disruptive person, investigation, police responding, suspicious package
- `fire_smoke_debris` — FDNY, fire, smoke, debris or object on tracks, downed tree, vandalism
- `crew` — crew/operator availability, "running as much service as we can with the crews we have"
- `weather` — flooding, snow, ice, heat, storm, high winds
- `planned_work` — scheduled/planned work, weekend/late-night changes, maintenance that was planned, schedule notices (weekday/weekend schedule, holiday schedule)
- `congestion` — delays from heavy ridership, train traffic ahead, residual delays from an earlier unnamed incident, special events
- `other` — none of the above or unclear

## planned
true only if this is scheduled/planned service change (planned work, schedule notices, holiday service). Unplanned incidents → false.

## direction
`north` (uptown, northbound, Bronx-bound, Manhattan-bound from Brooklyn, Queens-bound, Jamaica-bound, etc. — use the text's own words to decide; if the terminal named is the line's northern/eastern end treat as north), `south` (downtown, southbound, Brooklyn-bound, Coney Island-bound, etc.), `both` ("in both directions"), or `unknown`.
If unsure about compass direction for a "X-bound" phrase, put `bound:<terminal text>` e.g. `bound:Canarsie-Rockaway Pkwy`.

## loc_type / loc1 / loc2
- `at` — incident at one station: loc1 = station name exactly as written ("Broad St"), loc2 = ""
- `near` — near one station: loc1 = station
- `between` — between two stations: loc1, loc2
- `segment` — service changed over a span ("from Kings Hwy to Prospect Park", "between Chambers St and Broad St"): loc1 = start, loc2 = end
- `area` — a borough/area only ("in Manhattan", "between Queens and Manhattan"): loc1 = area text
- `none` — no location
Copy station names verbatim from the text (keep abbreviations). If the incident location differs from the affected span, prefer the incident location for loc1/loc2 when loc_type is at/near/between; use `segment` only when no incident point is named.

## severity
- `minor` — "some delays", "may experience longer waits", residual delays, informational
- `moderate` — "delays", "running with delays", stops skipped, express-to-local, reroute
- `major` — "severe delays", part of line suspended, "no service between", trains held
- `suspension` — entire route suspended

Be fast and consistent. Do not skip lines. Write valid JSONL only.
