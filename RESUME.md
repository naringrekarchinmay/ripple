# Resume note — Ripple build

If the session stopped because the 5-hour token limit ran out: **after 4:30–4:31 am, open this session and say "continue where you left off"** (or start a new session in this folder and say "read RESUME.md and continue").

## Done so far
- Data pipeline, AI alert labels, cause classifier, location parser, rider-impact engine, duration model, ridership model, sensitivity test, validation — all in `pipeline/`, data in `data/web/` (copied to `dashboard/data/`).
- Dashboard in `dashboard/`, verified locally in light, dark and mobile. Serve: `python3 tools/serve.py 8765`.
- Artifact created (private): https://claude.ai/artifact/St1j24AadnXeCcyfANTQDR — slug `d193d860-e9a7-4adb-9b2f-dfe4060d5c8c`, `sample` capability declared.
- Everything committed to the local git repo (no remote).

## Left to do (in order)
1. Apply the independent design review's fixes (impeccable finish reviewer). If its result is lost, re-run the review: screenshots are in `.impeccable/review/`, direction contract in `.impeccable/surfaces/dashboard-index-html.md`.
2. Small local fixes already made but not yet in the artifact: figure-caption size, tag padding.
3. Republish the artifact with `publish_files` (same slug; get the live version with `get_artifact` first; keep `sample` declared).
4. Write DESIGN.md (impeccable documenter) from the finished build.
5. Final check, then send the link and summary.
