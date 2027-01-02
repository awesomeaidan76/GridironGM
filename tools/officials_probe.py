"""
officials_probe.py - how far officiating crews differ over some seasons, against the NFL's.

    python tools/officials_probe.py [seasons] [seed] [--save f.json]     (~25 s a season; run seeds in parallel)
    python tools/officials_probe.py --report f1.json f2.json ...         pool leagues

"Spread" is the true difference between crews in one season with one game's luck taken out, as a share of the average: the
same sum on the NFL's 2015-2025 games is printed beside it.
"""
import json
import os
import random
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import officials                                # noqa: E402
import season                                   # noqa: E402
import worldgen                                 # noqa: E402

NFL = {"all": (12.6, 6.3), "holding": (2.5, 14.3), "coverage": (2.3, 9.8), "rough": (1.7, 12.4), "presnap": (4.6, 2.7)}
KEYS = ("all",) + officials.KINDS


def run(seasons, seed):
    random.seed(seed)
    lg = worldgen.new_league(user_abbr="DAL", seed=seed)
    out = []
    while len(out) < seasons:
        was = lg.phase
        season.advance(lg)
        if lg.phase != was and lg.phase == "season_end":
            def row(g):
                return [g.officials["crew"], sum(int(t["penalties"]) for t in g.team_stats.values())] \
                    + [(g.flags or {}).get(k, 0) for k in officials.KINDS] + [g.home_score - g.away_score, g.home_score + g.away_score]
            out.append({"regular": [row(g) for w in lg.results.values() for g in w],
                        "playoffs": [row(g) for w in lg.playoff_results.values() for g in w],
                        "new": sum(c["since"] > lg.year for c in lg.crews),
                        "known": sum(bool(officials.known_for(lg, c)) for c in lg.crews)})
    return out


def spread(years, col):
    """True spread between crews within a season (the variance between their averages less one game's luck)."""
    between, luck = [], []
    for y in years:
        crews = {}
        for r in y["regular"]:
            crews.setdefault(r[0], []).append(r[col])
        crews = [c for c in crews.values() if len(c) > 1]
        v = st.mean(st.variance(c) for c in crews)
        luck.append(v / st.mean(len(c) for c in crews))
        between.append(st.variance([st.mean(c) for c in crews]))
    true = st.mean(between) - st.mean(luck)
    return (abs(true) ** 0.5) * (1 if true >= 0 else -1)


def report(leagues):
    years = [y for lg in leagues for y in lg]
    print(f"{len(years)} seasons, {sum(len(y['regular']) for y in years)} games. New referees a season "
          f"{sum(y['new'] for y in years) / len(years):.1f} (NFL 1.2); crews known for something "
          f"{sum(y['known'] for y in years) / len(years):.1f} of {officials.CREWS}")
    for i, k in enumerate(KEYS, 1):
        mean = st.mean(r[i] for y in years for r in y["regular"])
        po = st.mean(r[i] for y in years for r in y["playoffs"])
        print(f"  {k:9s} {mean:5.2f} a game (NFL {NFL[k][0]}), spread between crews {spread(years, i) / mean:6.1%} "
              f"(NFL {NFL[k][1]}%), playoffs {po / mean:.2f} of the season's rate")
    print(f"  home margin and total points by crew: true spread {spread(years, 6):.2f} and {spread(years, 7):.2f} points "
          f"(NFL 0.3 and none)")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--report"]:
        report([json.load(open(f)) for f in args[1:]])
    else:
        save = args[args.index("--save") + 1] if "--save" in args else None
        nums = [int(a) for a in args if a.isdigit()]
        got = run(nums[0] if nums else 3, nums[1] if len(nums) > 1 else 1)
        if save:
            json.dump(got, open(save, "w"))
        report([got])
