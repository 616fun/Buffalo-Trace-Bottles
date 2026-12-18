#!/usr/bin/env python3
"""
analyze_history.py — Reproduce every figure in the guide
"How Predictable Is the Buffalo Trace Gift Shop?" from tracker_data.json.

Not part of the daily pipeline. Run by hand when refreshing that guide:

    python scripts/analyze_history.py [--tracker-data tracker_data.json]

Conventions (same as the site's own analytics):
  * Closure days are excluded. "Next open day" bridges a closure, exactly as the
    streak counter does, so a holiday neither breaks a run nor counts as a miss.
  * Prediction scoring uses the same rule as build_data_json.compute_prediction_accuracy:
    rows with an actual result, excluding correct == "N/A" (closure days), one
    yes/no call per bottle per day (predicted-listed vs actually-listed).
  * Baselines use ONLY information available before the day being scored:
      "yesterday"  = the bottle's status on the previous open day
      "usual"      = listed if the bottle had been listed on at least half of the
                     open days so far (first day: listed)
  * Probability quality (Brier score) uses the per-bottle chances stored with each
    prediction (available from 2026-04-17), skipping the first 14 open days, and
    compares them with a smoothed expanding base rate.
"""

import argparse
import json
import math
from pathlib import Path

BOTTLES = ["blantons", "weller107", "ehtaylor_sb", "eagle_rare"]
NAMES = {
    "blantons": "Blanton's Single Barrel",
    "weller107": "Weller Antique 107",
    "ehtaylor_sb": "E.H. Taylor Small Batch",
    "eagle_rare": "Eagle Rare 10 Year",
}


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "n/a"


def median(xs):
    s = sorted(xs)
    n = len(s)
    return None if not n else (s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracker-data", default=str(Path(__file__).resolve().parent.parent / "tracker_data.json"))
    args = ap.parse_args()
    d = json.loads(Path(args.tracker_data).read_text())
    log = d["daily_log"]
    rows = [r for r in log if not r.get("is_closure")]
    closures = [r["date"] for r in log if r.get("is_closure")]
    print(f"AS OF {log[-1]['date']}: {len(log)} days logged, {len(rows)} open, closures {closures}")

    # ---- 1. How sticky is each bottle? ---------------------------------------
    pairs = list(zip(rows, rows[1:]))
    print(f"\n1. TRANSITIONS between consecutive open days (n={len(pairs)})")
    for k in BOTTLES:
        on = [(a, b) for a, b in pairs if a[k] == 1]
        off = [(a, b) for a, b in pairs if a[k] == 0]
        stay = sum(1 for a, b in on if b[k] == 1)
        back = sum(1 for a, b in off if b[k] == 1)
        print(f"  {NAMES[k]:26s} listed->listed {stay}/{len(on)} = {pct(stay, len(on))}"
              f" | unlisted->listed {back}/{len(off)} = {pct(back, len(off))}")

    # ---- 2. Run lengths (open days, closures bridged) --------------------------
    print("\n2. RUNS (consecutive open days with the same status)")
    for k in BOTTLES:
        runs, cur, n, start = [], rows[0][k], 1, rows[0]["date"]
        for r in rows[1:]:
            if r[k] == cur:
                n += 1
            else:
                runs.append((cur, n, start))
                cur, n, start = r[k], 1, r["date"]
        runs.append((cur, n, start))
        on = [n for v, n, s in runs if v == 1]
        off = [n for v, n, s in runs if v == 0]
        print(f"  {NAMES[k]:26s} listed runs {len(on)} (median {median(on)}, longest {max(on) if on else None})"
              f" | unlisted runs {len(off)} (median {median(off)}, longest {max(off) if off else None})"
              f" | current run {runs[-1][1]} {'listed' if runs[-1][0] else 'unlisted'}")

    # ---- 3. Eagle Rare days: what else was on the shelf? -----------------------
    er_days = [r for r in rows if r["eagle_rare"] == 1]
    others = [sum(r[k] for k in BOTTLES if k != "eagle_rare") for r in er_days]
    print(f"\n3. EAGLE RARE listed on {len(er_days)} open days; other three all listed on "
          f"{sum(1 for o in others if o == 3)}, two of three on {sum(1 for o in others if o == 2)}, "
          f"one or none on {sum(1 for o in others if o <= 1)}")
    never_er = [r for r in rows if r["eagle_rare"] == 0]
    print(f"   days without Eagle Rare: {len(never_er)}; of those, all three others listed on "
          f"{sum(1 for r in never_er if r['blantons'] + r['weller107'] + r['ehtaylor_sb'] == 3)}")

    # ---- 4. Scorecard -----------------------------------------------------------
    idx = {r["date"]: i for i, r in enumerate(log)}
    preds = [p for p in d["predictions"] if p.get("actual_bottles") is not None and p.get("correct") != "N/A"]
    print(f"\n4. SCORECARD: {len(preds)} scored days, {len(preds) * 4} yes/no calls "
          f"({preds[0]['date']} to {preds[-1]['date']})")
    res = {k: {"model": 0, "yesterday": 0, "usual": 0, "n": 0} for k in BOTTLES}
    for p in preds:
        hist = [r for r in log[: idx[p["date"]]] if not r.get("is_closure")]
        for k in BOTTLES:
            actual = 1 if k in p["actual_bottles"] else 0
            model = 1 if k in p["predicted_bottles"] else 0
            yesterday = hist[-1][k] if hist else 1
            usual = 1 if (not hist or sum(r[k] for r in hist) / len(hist) >= 0.5) else 0
            res[k]["n"] += 1
            res[k]["model"] += model == actual
            res[k]["yesterday"] += yesterday == actual
            res[k]["usual"] += usual == actual
    tot = {m: sum(res[k][m] for k in BOTTLES) for m in ("model", "yesterday", "usual", "n")}
    for k in BOTTLES:
        r = res[k]
        print(f"  {NAMES[k]:26s} model {pct(r['model'], r['n'])} ({r['model']}/{r['n']})"
              f" | yesterday {pct(r['yesterday'], r['n'])} | usual {pct(r['usual'], r['n'])}")
    print(f"  {'ALL BOTTLES':26s} model {pct(tot['model'], tot['n'])} ({tot['model']}/{tot['n']})"
          f" | yesterday {pct(tot['yesterday'], tot['n'])} | usual {pct(tot['usual'], tot['n'])}")

    # ---- 5. Probability quality -------------------------------------------------
    def brier(ps, xs):
        return sum((p - x) ** 2 for p, x in zip(ps, xs)) / len(ps)

    mp, bp, xs, cal = [], [], [], []
    ndays = 0
    for p in preds:
        pb = p.get("per_bottle_pct")
        hist = [r for r in log[: idx[p["date"]]] if not r.get("is_closure")]
        if not pb or len(hist) < 14:
            continue
        ndays += 1
        for k in BOTTLES:
            x = 1 if k in p["actual_bottles"] else 0
            m = pb[k] / 100
            b = (sum(r[k] for r in hist) + 1) / (len(hist) + 2)
            mp.append(m); bp.append(b); xs.append(x); cal.append((pb[k], x))
    print(f"\n5. PROBABILITY QUALITY over {ndays} days / {len(xs)} bottle-days")
    print(f"  Brier score (lower is better): model {brier(mp, xs):.4f} vs expanding base rate {brier(bp, xs):.4f}"
          f"  ({100 * (1 - brier(mp, xs) / brier(bp, xs)):.1f}% lower)")
    for lo, hi in [(0, 20), (20, 40), (40, 60), (60, 80), (80, 90), (90, 101)]:
        s = [(q, x) for q, x in cal if lo <= q < hi]
        if s:
            print(f"  said {lo}-{min(hi, 100)}%: n={len(s)}, average said {sum(q for q, x in s) / len(s):.1f}%,"
                  f" happened {100 * sum(x for q, x in s) / len(s):.1f}%")


if __name__ == "__main__":
    main()
