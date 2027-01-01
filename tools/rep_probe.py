"""
Reputation over several seasons: how fame is spread, who has it, how it moves.

    python tools/rep_probe.py [seasons] [seed] [--save f.pkl]      (~20 s a season; the first two are skipped)

Prints, per season-end snapshot pooled over the measured seasons: players at 50/60/70/80/90+ reputation, the
share of fame by position group, rookies' reputation, how reputation follows rating (Player.grade), and the
top names. Works on older builds for before/after comparisons.
"""
import os
import pickle
import random
import statistics as st
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

GROUPS = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR/TE", "TE": "WR/TE", "OT": "OL", "IOL": "OL",
          "DT": "DL", "EDGE": "DL", "LB": "LB", "CB": "DB", "S": "DB", "K": "K/P", "P": "K/P"}


def corr(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy) if sx and sy else 0.0


def snapshot(lg):
    rows = []
    for t in lg.teams.values():
        for p in t.roster:
            rows.append(dict(pid=p.id, name=p.name, pos=p.position, age=p.age, yrs=p.years_pro, grade=p.grade,
                             ovr=p.ovr, rep=p.reputation, team=t.abbr, gs=p.season_stats["gs"],
                             pct=lg.standings[t.abbr].pct, rnd=(p.draft or {}).get("round"),
                             sal=(p.contract or {}).get("salary", 0), hon=getattr(p, "college_honour", None),
                             inc=sum(1 for y in (getattr(p, "incidents", None) or []) if y == lg.year)))
    return rows


def report(snaps):
    rows = [r for s in snaps for r in s]
    n = len(snaps)
    print(f"\n{n} season-end snapshots, {len(rows) / n:.0f} rostered players a season")
    print("  players at reputation  " + "  ".join(f"{k}+: {sum(1 for r in rows if r['rep'] >= k) / n:.0f}"
                                                for k in (40, 50, 60, 70, 80, 90)))
    reps = sorted(r["rep"] for r in rows)
    print("  percentiles 50/75/90/99: " + " / ".join(str(reps[int(len(reps) * q)]) for q in (0.5, 0.75, 0.9, 0.99)))
    print(f"  corr(rep, grade) {corr([r['rep'] for r in rows], [r['grade'] for r in rows]):.2f};"
          f" starters (9+ GS) {corr([r['rep'] for r in rows if r['gs'] >= 9], [r['grade'] for r in rows if r['gs'] >= 9]):.2f}")
    by = defaultdict(list)
    for r in rows:
        by[GROUPS[r["pos"]]].append(r)
    print("  by group (players a season at 60+ / 80+, mean rep of 9+ GS starters):")
    for g, rs in by.items():
        st_ = [r["rep"] for r in rs if r["gs"] >= 9]
        print(f"    {g:6} {sum(1 for r in rs if r['rep'] >= 60) / n:5.1f} / {sum(1 for r in rs if r['rep'] >= 80) / n:4.1f}"
              f"   starters {st.mean(st_) if st_ else 0:5.1f}")
    rk = [r for r in rows if r["yrs"] <= 1]
    if rk:
        rr = sorted(r["rep"] for r in rk)
        print(f"  first-year players: mean rep {st.mean(rr):.1f}, 90th pct {rr[int(len(rr) * 0.9)]}, max {rr[-1]},"
              f" at 50+: {sum(1 for x in rr if x >= 50) / n:.1f} a season")
    hon = [r for r in rows if r.get("hon") and r["yrs"] <= 1]
    if hon:
        print(f"  college stars after their first season: {len(hon) / n:.1f} a season, mean rep {st.mean(r['rep'] for r in hon):.0f}"
              f" (range {min(r['rep'] for r in hon)}-{max(r['rep'] for r in hon)}), mean starts {st.mean(r['gs'] for r in hon):.1f},"
              f" mean OVR {st.mean(r['ovr'] for r in hon):.0f}")
    print(f"  off-field incidents a season: {sum(r.get('inc', 0) for r in rows) / n:.1f}")
    ag = defaultdict(list)
    for r in rows:
        ag[min(36, max(22, r["age"]))].append(r["rep"])
    print("  mean rep by age: " + " ".join(f"{a}:{st.mean(v):.0f}" for a, v in sorted(ag.items())))
    gb = defaultdict(list)
    for r in rows:
        gb[min(90, max(60, r["grade"] // 5 * 5))].append(r["rep"])
    print("  mean rep by grade: " + " ".join(f"{g}:{st.mean(v):.0f}" for g, v in sorted(gb.items())))
    w = [r for r in rows if r["gs"] >= 9]
    hi = [r["rep"] for r in w if r["pct"] >= 0.65]
    lo = [r["rep"] for r in w if r["pct"] <= 0.35]
    if hi and lo:
        print(f"  starters on winning (.650+) clubs mean rep {st.mean(hi):.1f}, losing (.350-) {st.mean(lo):.1f}")
    last = sorted(snaps[-1], key=lambda r: -r["rep"])[:15]
    print("  top names, last season: " + "; ".join(f"{r['name']} {r['pos']} {r['ovr']} ovr, rep {r['rep']}" for r in last))


def main(n, seed, save=None, skip=2):
    from season import advance
    from worldgen import new_league
    random.seed(seed)
    lg = new_league(user_abbr=None, seed=seed)
    snaps = []
    for s in range(n):
        while lg.phase != "season_end":
            advance(lg)
        if s >= skip:
            snaps.append(snapshot(lg))
        print(f"season {s + 1}/{n}", flush=True)
        while s < n - 1 and lg.phase != "regular":
            advance(lg)
    report(snaps)
    if save:
        with open(save, "wb") as f:
            pickle.dump(snaps, f)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    sv = sys.argv[sys.argv.index("--save") + 1] if "--save" in sys.argv else None
    if sv in a:
        a.remove(sv)
    main(int(a[0]) if a else 6, int(a[1]) if len(a) > 1 else 1, sv)
