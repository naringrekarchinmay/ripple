"""Build-time brief. Text drafted by Claude; every figure is computed here from the pipeline outputs."""
import json
from datetime import date
from html import escape as e
from pathlib import Path

import pandas as pd

pd.set_option("future.infer_string", False)
ROOT = Path(__file__).resolve().parent.parent
PROC, WEB = ROOT / "data/processed", ROOT / "data/web"
LABEL = {"signals": "signal and switch failures", "weather": "weather", "track": "track defects", "brakes_activated": "brake activations",
         "power": "power problems", "train_mechanical": "train mechanical problems", "police": "police activity"}


def M(x):
    return f"{x/1e6:.1f} million" if x >= 1e6 else f"{x/1e3:,.0f},000" if x >= 1e4 else f"{x:,.0f}"


def main():
    s = json.loads((WEB / "summary.json").read_text())
    incs = sorted(json.loads((WEB / "incidents.json").read_text()), key=lambda x: -x["rh"])
    f = json.loads((WEB / "forecast.json").read_text())
    u = pd.read_parquet(PROC / "event_impacts.parquet")
    last = u.start.max()
    cur, prev = u[u.year == last.year], u[(u.year == last.year - 1) & (u.start.dt.dayofyear <= last.dayofyear)]
    k = s["kpi"]
    chg = k["rh_ytd"] / k["rh_prev_ytd"] - 1
    nchg = k["n_ytd"] / k["n_prev_ytd"] - 1
    per = cur.rider_hours.mean() / prev.rider_hours.mean() - 1
    esc_c, esc_p = cur.severity_max.isin(["major", "suspension"]).mean(), prev.severity_max.isin(["major", "suspension"]).mean()
    d = (cur.groupby("cause").rider_hours.sum() - prev.groupby("cause").rider_hours.sum()).sort_values()
    up, down = d.tail(2)[::-1], d.head(1)
    sig = next(c for c in s["causes"] if c["cause"] == "signals")
    mech = next(c for c in s["causes"] if c["cause"] == "train_mechanical")
    brk = next(c for c in s["causes"] if c["cause"] == "brakes_activated")
    st = s["stations"][:3]
    H = s["heat"]; tot = sum(map(sum, H)); am = sum(H[d_][h] for d_ in range(5) for h in range(7, 10))
    A = s["lines"][0]
    big = [l for l in s["lines"] if l["daily_riders"] > 100000]
    worst_per = max(big, key=lambda l: l["rh_per_1k_daily"])
    ex = f["explained"]

    worst = "".join(
        f"<li><strong>{e(pd.Timestamp(x['start']).strftime('%b %-d'))}, {e(' '.join(x['routes']))}</strong>"
        f"{(' between ' + ' and '.join(map(e, x['where'].split(' – ')))) if ' – ' in x['where'] else (' at ' + e(x['where'])) if x['where'] else ''}: {e(x['cause_label'].lower())}, "
        f"about {round(x['dur'] / 60, 1):g} hours, an estimated {M(x['rh'])} rider-hours.</li>" for x in incs[:3])

    html = f"""
<h3>What changed</h3>
<p>Through {e(k['through_date'])}, unplanned disruptions cost riders an estimated <strong>{M(k['rh_ytd'])} hours</strong>, {chg:+.0%} on the same period of 2025, while the number of disruptions rose only {nchg:.1%}. The difference is size, not frequency: the average disruption cost {per:.0%} more rider-hours, partly because more people are riding and partly because more disruptions escalated to suspensions or severe delays ({esc_c:.1%} of them, up from {esc_p:.1%}). Most of the increase came from {LABEL.get(up.index[0], up.index[0])} (+{M(up.iloc[0])}) and {LABEL.get(up.index[1], up.index[1])} (+{M(up.iloc[1])}); {LABEL.get(down.index[0], down.index[0])} improved ({M(-down.iloc[0])} fewer).</p>
<h3>Where to act</h3>
<ul>
<li><strong>Signals and switches.</strong> {sig['share_n']:.0%} of disruptions, {sig['share_rh']:.0%} of rider-hours. Each costs about {sig['rh_per']:,} rider-hours, {sig['rh_per']/mech['rh_per']:.1f} times a train mechanical problem, and they top the list under every delay assumption tested. This is the clearest case for state-of-good-repair money.</li>
<li><strong>Queens Boulevard and the trunk interlockings.</strong> {e(st[0]['name'].split(' / ')[-1])}, {e(st[1]['name'].split(' / ')[0])} and {e(st[2]['name'].split(' / ')[0])} are where the costliest disruptions start, mostly signal-related.</li>
<li><strong>Brake activations.</strong> The second-largest cost at {brk['share_rh']:.0%} of rider-hours, and the alerts rarely say why the brakes went on. A better cause code here would show whether the fix is equipment, passengers or track.</li>
<li><strong>The morning peak.</strong> Weekdays from 7 to 10 am hold {am/tot:.0%} of rider-hours lost. Response staffing and shuttle-bus readiness pay off most in those hours.</li>
</ul>
<h3>Worst disruptions this year</h3>
<ul>{worst}</ul>
<h3>What to watch</h3>
<p>The {e(A['route'])} line lost the most time in total ({M(A['rh'])} rider-hours){' and the most per rider' if worst_per['route'] == A['route'] else f", while the {e(worst_per['route'])} lost the most per rider"}. On the ridership side, {ex['none']:.0%} of station-days that fell well short of expected have no matching alert. Joining the MTA's General Orders (planned work) is the next step to sort planned closures from problems nobody reported.</p>
"""
    meta = f"Drafted by Claude on {date.today():%B %-d, %Y} from the figures on this page. Rider-hours are model estimates."
    (WEB / "brief.json").write_text(json.dumps({"html": " ".join(html.split()), "meta": meta}))
    print(" ".join(html.split())[:3000])


if __name__ == "__main__":
    main()
