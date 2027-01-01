"""
Starting jobs over several seasons, measured like the NFL snap counts (benching.py).

    python tools/jobs_probe.py [seasons] [seed]       (~20 s a season; the first two are skipped)

Starter season: 50%+ of his unit's snaps in 9+ games (K/P left out). Prints starter seasons by years in
the league and by age, the share of starters who start again next season, in-game QB benchings and
job changes on tape a season. NFL 2016-25 (nflverse snap counts, research/benching/nfl_jobs.py) beside them.
"""
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

NFL_EXP = (8.9, 12.8, 13.1, 12.9, 12.0, 10.4, 9.0, 6.9, 5.0, 3.2, 5.8)     # % of starter seasons, years 0-10+
NFL_RETAINED = 65.8
OFF = {"QB", "RB", "FB", "WR", "TE", "OT", "IOL"}


def main(n, seed, skip=2):
    try:
        import benching
    except ImportError:                  # an older build, for before/after comparisons
        benching = None
    from season import advance
    from worldgen import new_league
    random.seed(seed)
    tape_changes = Counter()
    real = benching.changes if benching else None

    def counted(team, old, slots, starters_n):
        out = real(team, old, slots, starters_n)
        for slot, _p, _new in out:
            tape_changes[slot] += 1
        return out
    if benching:
        benching.changes = counted
    lg = new_league(user_abbr=None, seed=seed)
    exp, ages, prev, kept, seasons, starts, pulls = Counter(), Counter(), None, [0, 0], 0, 0, 0
    for s in range(n):
        while lg.phase != "season_end":
            advance(lg)
        if s >= skip:
            seasons += 1
            pulls += sum(len(getattr(g, "benched", ())) for w in lg.results.values() for g in w)
            unit = Counter()
            roster = [(t.abbr, p) for t in lg.teams.values() for p in t.roster]
            for abbr, p in roster:
                for wk, _o, _h, _r, line in p.game_log:
                    k = (abbr, wk, p.position in OFF)
                    unit[k] = max(unit[k], line["off_snaps"] if k[2] else line["def_snaps"])
            now = set()
            for abbr, p in roster:
                if p.position in ("K", "P"):
                    continue
                o = p.position in OFF
                big = sum(1 for wk, _o, _h, _r, line in p.game_log if str(wk).startswith("Wk")
                          and (line["off_snaps"] if o else line["def_snaps"]) >= 0.5 * max(1, unit[(abbr, wk, o)]))
                if big >= 9:
                    now.add(p.id)
                    starts += 1
                    exp[min(p.years_pro - 1, 10)] += 1
                    ages[p.age] += 1
            if prev is not None:
                kept[0] += len(prev & now)
                kept[1] += len(prev)
            prev = now
        print(f"season {s + 1}/{n}", flush=True)
        while s < n - 1 and lg.phase != "regular":
            advance(lg)
    if benching:
        benching.changes = real
    print(f"\n{seasons} seasons, {starts / seasons:.0f} starter seasons a season")
    print("  by years in the league (game / NFL %): " +
          ", ".join(f"{k}{'+' if k == 10 else ''}: {100 * exp[k] / starts:.1f}/{NFL_EXP[k]}" for k in range(11)))
    print(f"  mean starter age {sum(a * c for a, c in ages.items()) / starts:.1f}")
    print(f"  starters who start again next season: {100 * kept[0] / max(1, kept[1]):.0f}% (NFL {NFL_RETAINED:.0f}%)")
    print(f"  in-game QB benchings a season: {pulls / seasons:.1f}")
    print(f"  job changes on tape a season: {sum(tape_changes.values()) / n:.1f} "
          f"(QB {tape_changes['QB'] / n:.1f})")


if __name__ == "__main__":
    nums = [int(x) for x in sys.argv[1:] if x.isdigit()]
    main(nums[0] if nums else 6, nums[1] if len(nums) > 1 else 1)
