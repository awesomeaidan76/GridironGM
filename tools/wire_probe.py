"""
Waivers and practice squads over a few seasons: claims on cut day and during the season, players signed off other
clubs' practice squads, how good they are and what becomes of them, against the NFL.

    python tools/wire_probe.py [seasons] [seed]
"""
import os
import random
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
import front_office as fo      # noqa: E402
import roster_rules as rr      # noqa: E402
import waivers                 # noqa: E402
from season import advance     # noqa: E402
from worldgen import new_league  # noqa: E402


def main(seasons, seed):
    random.seed(seed)
    t0 = time.time()
    lg = new_league(user_abbr=None, seed=seed)
    got, count, clubs, played = [], Counter(), Counter(), {}
    award, sign_off, promote = waivers._award, waivers._sign_off, rr.promote

    def watch_award(lg, team, p, drop):
        kind, first = p.waived["kind"], bool(lg.ps_build)
        ok = award(lg, team, p, drop)
        if ok:
            got.append((lg.year, "cut day" if first else "season", kind, p, p.grade, p.years_pro, lg.week))
            clubs[(lg.year, team.abbr)] += 1
        return ok

    def watch_sign(lg, team, p):
        got.append((lg.year, "practice squad", "", p, p.grade, p.years_pro, lg.week))
        clubs[(lg.year, team.abbr)] += 1
        sign_off(lg, team, p)

    def watch_promote(lg, team, p, quiet=False):
        out = promote(lg, team, p, quiet)
        count["promoted"] += out[0]
        return out
    waivers._award, waivers._sign_off, rr.promote = watch_award, watch_sign, watch_promote
    for y in range(seasons + 1):                       # the first season has no cut day: left out
        while lg.phase != "regular":
            advance(lg)
        if lg.ps_build:
            count["on wire, cut day"] += len(waivers.wire(lg))
        while lg.phase == "regular":
            advance(lg)
            if y and lg.week > 1:
                count["on wire, season"] += len(waivers.wire(lg))
        played.update({(lg.year, g[3].id): (g[3].season_stats["gp"], g[3].season_stats["gs"]) for g in got if g[0] == lg.year})
        for t in lg.teams.values():
            count["ps men"] += len(rr.practice_squad(t))
    first = lg.year - seasons
    got = [g for g in got if g[0] > first]
    for kind, nfl in (("cut day", "about 27"), ("season", "30-45"), ("practice squad", "28-35")):
        g = [x for x in got if x[1] == kind]
        grades = sorted((x[4] for x in g), reverse=True)
        gp = [played[(x[0], x[3].id)] for x in g]
        print(f"{kind:15s} {len(g) / seasons:5.1f} a season (NFL {nfl}); grades {[round(v) for v in grades[:6]]} median "
              f"{round(grades[len(grades) // 2]) if grades else '-'}; years in league "
              f"{sum(x[5] for x in g) / max(1, len(g)):.1f}; played that season {sum(1 for a, _s in gp if a) / max(1, len(gp)):.0%}, "
              f"started {sum(1 for _a, s in gp if s) / max(1, len(gp)):.0%}")
    per = [clubs[(yr, a)] for yr in range(first + 1, lg.year + 1) for a in lg.teams]
    print(f"moves a club a season: {sum(per) / len(per):.1f}, most {max(per)}, none {per.count(0) / len(per):.0%}")
    print({k: round(v / (seasons + (k in ('ps men', 'promoted'))), 1) for k, v in count.items()}, f"({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(int(a[0]) if a else 3, int(a[1]) if len(a) > 1 else 1)
