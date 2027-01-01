"""
Is any position locked high or low? Who fills the top of the league, season by season.

    python tools/talent_probe.py [seasons] [seed] [--save f.json]        (~30 s a season)
    python tools/talent_probe.py --report f1.json f2.json ...
    python tools/talent_probe.py --fit f1.json f2.json ...               (a few seconds)

The report pools leagues: for each position the average starter, players at 90+ (fewest, usual, most), seasons
without a 95, places in the league's top 25 and how often its ten best are the strongest group. --fit refits
ratings.OVR_ANCHORS so that every position's average starter reads the same and 90+ players go with
starting jobs ** FLAT (QB, FB, K and P are kept), after fitting on half the leagues and judging on the other
half. Use at least eight leagues: they differ a lot. Run seeds in parallel.
"""
import json
import math
import os
import random
import statistics as st
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
import ratings                                                                  # noqa: E402

JOBS = {"QB": 1, "RB": 1, "WR": 3, "TE": 1, "OT": 2, "IOL": 3, "DT": 2, "EDGE": 2, "LB": 2, "CB": 3, "S": 2,
        "K": 1, "P": 1}
KEEP = ("QB", "K", "P")
FIT = [p for p in JOBS if p not in KEEP]
FLAT = 0.35
SETTLED = 4             # seasons left out of the fit


def run(seasons, seed):
    """[{position: [CA, best first]}] a season, opening day first."""
    from season import advance
    from worldgen import new_league
    random.seed(seed)
    lg = new_league(user_abbr="DAL", seed=seed)

    def snap():
        by = defaultdict(list)
        for t in lg.teams.values():
            for p in t.roster:
                by[p.position].append(round(p.ca, 1))
        return {p: sorted(by[p], reverse=True) for p in JOBS}
    out = [snap()]
    for s in range(seasons):
        t0 = time.time()
        while True:
            advance(lg)
            if lg.phase == "regular" and lg.week == 0:
                break
        out.append(snap())
        print(f"season {s + 1}/{seasons} ({time.time() - t0:.0f}s)", file=sys.stderr, flush=True)
    return out


def report(leagues):
    seasons = [s for lg in leagues for s in lg]
    pos = [p for p in JOBS if p not in ("K", "P")]
    n = len(seasons)
    top, lead, ninety, n95, start = Counter(), Counter(), defaultdict(list), defaultdict(list), defaultdict(list)
    n99 = []
    for s in seasons:
        ovr = {p: [ratings.ovr_from_ca(c, p) for c in s[p]] for p in JOBS}
        every = sorted(((v, s[p][i] - ratings.OVR_ANCHORS[p][0], p) for p in pos for i, v in enumerate(ovr[p])),
                       reverse=True)
        top.update(p for _, _, p in every[:25])
        lead[max(pos, key=lambda p: st.mean(ovr[p][:10]))] += 1
        n99.append(sum(v >= 99 for p in JOBS for v in ovr[p]))
        for p in JOBS:
            ninety[p].append(sum(v >= 90 for v in ovr[p]))
            n95[p].append(sum(v >= 95 for v in ovr[p]))
            start[p].append(st.mean(ovr[p][:JOBS[p] * 32]))
    print(f"{len(leagues)} leagues, {n} seasons; 90+ {sum(map(sum, ninety.values())) / n:.0f}, "
          f"95+ {sum(map(sum, n95.values())) / n:.0f}, 99 {sum(n99) / n:.1f} a season")
    print("       starter   90+ fewest/usual/most   95+  seasons without   in top 25   strongest group")
    for p in JOBS:
        a = sorted(ninety[p])
        print(f"{p:5s}  {st.mean(start[p]):6.1f}   {a[0]:7d} / {st.mean(a):4.1f} / {a[-1]:2d}     {st.mean(n95[p]):5.1f}"
              f"   {n95[p].count(0) / n:9.0%}   {top[p] / n:12.1f}   {lead[p] / n:12.0%}")


def _pool(leagues, p):
    """Ability of the starters, every league counting as one season."""
    h = Counter()
    for lg in leagues:
        for s in lg:
            for c in s[p][:JOBS[p] * 32]:
                h[round(c)] += 1.0 / len(lg) / len(leagues)
    return h


def _read(h, p, anchor):
    """(average starter, players at 90+, at 95+) with this anchor."""
    old = ratings.OVR_ANCHORS[p], ratings._REACH[p]
    ratings.OVR_ANCHORS[p] = anchor
    ratings._REACH[p] = ratings._reach(p)
    v = {c: ratings.ovr_from_ca(c, p) for c in h}
    ratings.OVR_ANCHORS[p], ratings._REACH[p] = old
    return (sum(v[c] * w for c, w in h.items()) / sum(h.values()),
            sum(w for c, w in h.items() if v[c] >= 90), sum(w for c, w in h.items() if v[c] >= 95))


def fit(leagues):
    """New anchors that keep the league's average starter and its number of 90+ and 95+ players."""
    pools = {p: _pool(leagues, p) for p in FIT}
    now = {p: _read(pools[p], p, ratings.OVR_ANCHORS[p]) for p in FIT}
    mean = sum(now[p][0] * JOBS[p] for p in FIT) / sum(JOBS[p] for p in FIT)
    share = sum(JOBS[p] ** FLAT for p in FIT)
    want90, want95 = (sum(now[p][i] for p in FIT) / share for i in (1, 2))
    new = {}
    for p in FIT:
        k = JOBS[p] ** FLAT
        mid = int(ratings.OVR_ANCHORS[p][0])

        def miss(a):
            m, n90, n95 = _read(pools[p], p, a)
            return ((m - mean) ** 2 + 4 * math.log((n90 + 0.1) / (want90 * k)) ** 2
                    + 2 * math.log((n95 + 0.1) / (want95 * k)) ** 2)
        new[p] = min(((float(mu), sd / 2) for mu in range(mid - 14, mid + 15) for sd in range(20, 41)), key=miss)
    return new


def uneven(leagues, anchors):
    """Spread of each position's 90+ players around its share (0 = perfectly even)."""
    r = [_read(_pool(leagues, p), p, anchors[p])[1] / JOBS[p] ** FLAT for p in FIT]
    return st.pstdev(r) / st.mean(r)


def main():
    args = sys.argv[1:]
    files = [a for a in args if a.endswith(".json") and "--save" not in args]
    if files:
        leagues = [json.load(open(f)) for f in files]
        if "--fit" not in args:
            return report(leagues)
        leagues = [lg[SETTLED:] or lg for lg in leagues]
        if len(leagues) > 1:
            for a, b in ((leagues[::2], leagues[1::2]), (leagues[1::2], leagues[::2])):
                print(f"judged on leagues not fitted: uneven {uneven(b, ratings.OVR_ANCHORS):.2f} now, "
                      f"{uneven(b, fit(a)):.2f} refitted")
        for p, a in fit(leagues).items():
            print(f'    "{p}": {a},     # now {ratings.OVR_ANCHORS[p]}')
        return None
    save = args[args.index("--save") + 1] if "--save" in args else None
    nums = [int(a) for a in args if a.isdigit()]
    league = run(nums[0] if nums else 6, nums[1] if len(nums) > 1 else 7)
    if save:
        with open(save, "w") as f:
            json.dump(league, f)
    return report([league])


if __name__ == "__main__":
    main()
