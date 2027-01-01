"""
Home field over a few seasons: how often the home team wins (against the NFL's 1999-2025 rate), home edge by
stadium atmosphere, travel and rest, pre-snap flags on each side, and how crowds rise and fade with results.

    python tools/crowd_probe.py [seasons] [seed] [--json out.json]
    python tools/crowd_probe.py --report a.json b.json      (pools leagues)

Runs on older builds too (without crowds it reports the flat home edge), for before/after comparisons.
"""
import json
import os
import random
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
from worldgen import new_league
from season import advance

try:
    import crowd
except ImportError:           # an older build
    crowd = None

NFL_HOME_WIN = 56.0           # 1999-2025 regular seasons, ties as half (about 57 before 2020, 54 since)


def _false_starts(res):
    out = {res.home: 0, res.away: 0}
    for play in res.plays:
        text = play[4]
        if text.startswith("PENALTY: False start") or text.startswith("PENALTY: Delay of game"):
            for abbr in out:
                if f", {abbr} (" in text:
                    out[abbr] += 1
    return out


def main(seasons, seed):
    random.seed(seed)
    lg = new_league(user_abbr=None, seed=seed)
    games = []
    crowds = []
    t0 = time.time()
    for season in range(seasons):
        while lg.phase != "regular":
            advance(lg)
        if crowd is not None:
            crowd.ensure(lg)
            crowds.append({a: round(t.crowd, 1) for a, t in lg.teams.items()})
        while lg.phase == "regular":
            week = lg.week
            loud = {}
            if crowd is not None:
                for home, away in lg.schedule[week]:
                    loud[home] = crowd.venue(lg, home, away)
            advance(lg)
            for res in lg.results.get(week, []):
                v = loud.get(res.home) or {}
                fs = _false_starts(res)
                games.append({"s": season, "h": res.home, "a": res.away, "hw": 1.0 if res.home_score > res.away_score else 0.5 if res.home_score == res.away_score
                              else 0.0, "margin": res.home_score - res.away_score,
                              "pts": res.home_score + res.away_score,
                              "pen": sum(res.team_stats[a]["penalties"] for a in (res.home, res.away)),
                              "fs_home": fs[res.home], "fs_away": fs[res.away],
                              "loud": v.get("loud"), "zones": v.get("zones", 0),
                              "rest": v.get("rest", 0)})
    return games, crowds, time.time() - t0


def _adjust(games):
    """Home margin with both clubs' strength taken out (each club-season's average margin, a few passes)."""
    r = defaultdict(float)
    edge = sum(g["margin"] for g in games) / len(games)
    for _ in range(30):
        got = defaultdict(list)
        for g in games:
            h, a = (g["s"], g["h"]), (g["s"], g["a"])
            got[h].append(g["margin"] - edge + r[a])
            got[a].append(edge - g["margin"] + r[h])
        r = defaultdict(float, {k: sum(v) / len(v) for k, v in got.items()})
    for g in games:
        g["adj"] = g["margin"] - r[(g["s"], g["h"])] + r[(g["s"], g["a"])]


def report(games, crowds):
    """games: one seed's list, or several joined (season numbers must differ between seeds)."""
    n = len(games)
    _adjust(games)
    hw = 100.0 * sum(g["hw"] for g in games) / n
    print(f"{n} games. Home teams won {hw:.1f}% (NFL 1999-2025: about {NFL_HOME_WIN:.0f}%), "
          f"average margin {sum(g['margin'] for g in games) / n:+.2f}, points {sum(g['pts'] for g in games) / n:.1f}, "
          f"flags {sum(g['pen'] for g in games) / n:.1f} a game")
    print(f"False starts and delays a game: home offense {sum(g['fs_home'] for g in games) / n:.2f}, "
          f"visiting offense {sum(g['fs_away'] for g in games) / n:.2f}")
    with_loud = [g for g in games if g["loud"] is not None]
    if with_loud:
        with_loud.sort(key=lambda g: g["loud"])
        q = len(with_loud) // 4
        for i, name in enumerate(("quietest", "quiet", "loud", "loudest")):
            part = with_loud[i * q:(i + 1) * q] if i < 3 else with_loud[3 * q:]
            print(f"  {name:9s} quarter (atmosphere {part[0]['loud']:.0f}-{part[-1]['loud']:.0f}): home won "
                  f"{100.0 * sum(g['hw'] for g in part) / len(part):.1f}%, margin "
                  f"{sum(g['margin'] for g in part) / len(part):+.2f} ({sum(g['adj'] for g in part) / len(part):+.2f} "
                  f"adjusted for team strength), visiting false starts "
                  f"{sum(g['fs_away'] for g in part) / len(part):.2f}")
        by = defaultdict(list)
        for g in with_loud:
            by[min(g["zones"], 3)].append(g)
        print("  adjusted margin by time zones the visitors crossed: " + ", ".join(
            f"{z}: {sum(g['adj'] for g in gs) / len(gs):+.2f} ({len(gs)})" for z, gs in sorted(by.items())))
        by = defaultdict(list)
        for g in with_loud:
            by[g["rest"]].append(g)
        print("  adjusted margin by rest (+1 home off a bye, -1 visitors off a bye): " + ", ".join(
            f"{r:+d}: {sum(g['adj'] for g in gs) / len(gs):+.2f} ({len(gs)})" for r, gs in sorted(by.items())))
    if crowds:
        first, last = crowds[0], crowds[-1]
        spread = sorted(last.values())
        print(f"  atmosphere by club, last season: low {spread[0]}, median {spread[len(spread) // 2]}, high {spread[-1]}; "
              f"biggest change since the first season: "
              f"{max(abs(last[a] - first[a]) for a in last):.0f} points")


if __name__ == "__main__":
    if "--report" in sys.argv:
        pooled = []
        for i, path in enumerate(sys.argv[sys.argv.index("--report") + 1:]):
            with open(path) as f:
                pooled += [dict(g, s=100 * i + g["s"]) for g in json.load(f)["games"]]
        report(pooled, [])
        sys.exit()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    seasons = int(args[0]) if args else 3
    seed = int(args[1]) if len(args) > 1 else 1
    games, crowds, secs = main(seasons, seed)
    if "--json" in sys.argv:
        with open(sys.argv[sys.argv.index("--json") + 1], "w") as f:
            json.dump({"games": games, "crowds": crowds}, f)
    report(games, crowds)
    print(f"({secs:.0f} s)")
