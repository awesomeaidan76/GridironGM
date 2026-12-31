"""
Season wear and resting starters over a few seasons: how far tired and fresh legs spread, what they are worth to a club,
who hits the rookie wall, and which clubs sit their starters in the last game (NFL 2020-25: about 4 a season).

    python tools/legs_probe.py [seasons] [seed]      (~25 s a season; run seeds in parallel)
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import legs
from season import advance
from worldgen import new_league


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))] if v else 0.0


def main(seasons, seed):
    random.seed(seed)
    lg = new_league(user_abbr=None, seed=seed)
    for _ in range(seasons):
        while lg.phase != "regular":
            advance(lg)
        while lg.phase == "regular":
            last = legs.last_week(lg)
            if last:
                legs.weekly(lg)
                men = [p for t in lg.teams.values() for p in t.roster if p.season_stats.get("gs", 0) >= 10]
                v = [p.legs for p in men]
                rook = [p.legs for p in men if p.years_pro == 0]
                clubs = [sum(p.legs for p in t.roster if p in set(men)) / 22 for t in lg.teams.values()]
                old = [p.legs for p in men if p.age >= 31]
                print(f"{lg.year}: {len(v)} starters, legs mean {sum(v) / len(v):+.2f}, 5%..95% {pct(v, .05):+.2f}.."
                      f"{pct(v, .95):+.2f}; 31+ {sum(old) / max(1, len(old)):+.2f}; rookies {len(rook)}, mean "
                      f"{sum(rook) / max(1, len(rook)):+.2f}, walls {sum(x <= legs.WALL for x in rook)}; clubs "
                      f"{min(clubs):+.2f}..{max(clubs):+.2f}")
                seeds = legs.outlook(lg)
                what = [legs.settled(lg, s) for s in seeds.values()]
                started = {a: set(p.id for ps in t.starters().values() for p in ps) for a, t in lg.teams.items()}
                week = lg.week
                n_news = len(lg.news)
            advance(lg)
            if last:
                sat = [n for n in lg.news[n_news:] if "other starters in the final week" in n[3]]
                print(f"      settled seed {what.count('seed')}, bracket {what.count('bracket')}; rested: {len(sat)}")
                for n in sat:
                    g = next(g for g in lg.results[week] if n[4] in (g.home, g.away))
                    out = sum(pid not in g.starters for pid in started[n[4]])
                    sitters = [p for p in lg.teams[n[4]].roster if legs.sat(lg, lg.teams[n[4]], p)]
                    snaps = [sum(g.player_stats.get(p.id, {}).get(k, 0) for k in ("off_snaps", "def_snaps"))
                             for p in sitters]
                    print(f"        snaps of the men who sat: {sorted(snaps)[::-1]}")
                    print(f"        {n[3]} ({out} of {len(started[n[4]])} regulars did not start; {g.summary()})")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2, int(sys.argv[2]) if len(sys.argv) > 2 else 1)
