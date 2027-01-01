"""
Injuries over regular seasons: the three outcomes calibrated separately.

    python tools/injury_probe.py [seasons] [seed]

Frequency    time-loss injuries and knocks per team-game, share by position, by body part
Severity     the tiers (minor / moderate / serious / season-ending), games lost per injury,
             torn ACLs and Achilles per season
Availability games week-1 starters miss to injury (an adjusted-games-lost proxy) per team and
             by position, how many starters play all 17, players slowed after coming back,
             lasting damage, recurrences, and the clubs' roster responses (signings, IR)
"""
import os
import random
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
from worldgen import new_league
from season import advance
from position_fit import STARTERS
import injuries as inj_mod

# NFL reference (approximate, 2015-2025): FTN/Football Outsiders adjusted games lost ~77 a team
# (range ~15-140), most of it starters; ~30-40 torn ACLs and ~8-12 Achilles tears in regular-season
# games; starting WR/TE/CB/S play 13-15 of 17 games on average.
NFL = {"agl": 77, "acl": 35, "achilles": 10}
KEY = ("QB", "RB", "WR", "TE", "OT", "IOL", "DT", "EDGE", "LB", "CB", "S")


def tier_of(name, weeks):
    t = getattr(inj_mod, "tier_of", None)
    if t is not None:
        return t(name, weeks)
    if weeks <= 0:
        return "knock"
    if weeks <= 2:
        return "minor"
    if weeks <= 5:
        return "moderate"
    return "serious" if weeks <= 17 else "season"


def one_season(lg, out):
    while lg.phase != "regular":
        advance(lg)
    key = {}
    for t in lg.teams.values():
        for pos in KEY:
            for p in t.depth(pos)[:STARTERS.get(pos, 1)]:
                if p.position == pos:
                    key[p.id] = (t.abbr, pos, p)
    missed = Counter()
    played = Counter()
    while lg.phase == "regular":
        week = lg.week
        advance(lg)
        for res in lg.results.get(week, []):
            out["games"] += 1
            for pid, name, abbr, iname, weeks in res.injuries:
                pos = res.player_meta.get(pid, ("", "?"))[1]
                out["inj"] += 1
                out["region"][inj_mod.region_of(iname)] += 1
                tr = tier_of(iname, weeks)
                out["tiers"][tr] += 1
                if tr != "knock":
                    out["pos"][pos] += 1
                    out["types"][iname] += 1
                    out["weeks"].append(min(weeks, 18))
                    if weeks >= 4:
                        out["ir4"] += 1
                if "ACL" in iname:
                    out["acl"] += 1
                if "Achilles" in iname:
                    out["achilles"] += 1
            for abbr in (res.home, res.away):
                for pid, (tabbr, pos, p) in key.items():
                    if tabbr != abbr:
                        continue
                    if pid in res.player_stats:
                        played[pid] += 1
                    elif p.team == abbr and (p.injury is not None or p.ir):
                        missed[(abbr, pos)] += 1
                        out["missed_pos"][pos] += 1
            for p in (pp for t in lg.teams.values() for pp in t.roster):
                if getattr(p, "recovery", None) and p.id in res.player_stats:
                    out["slowed"] += 1
    for t in lg.teams.values():
        out["agl"].append(sum(n for (a, _), n in missed.items() if a == t.abbr))
    for pid, (abbr, pos, p) in key.items():
        out["gp"][pos].append(played[pid])
    out["signed"] += sum(1 for tx in getattr(lg, "transactions", []) if tx[0] == lg.year and "injury replacement" in str(tx))
    out["dmg"] += sum(1 for t in lg.teams.values() for p in t.roster for h in (getattr(p, "lasting", None) or [])
                      if h[0] == lg.year)
    # play out the rest of the year
    while lg.phase != "preseason" and lg.phase != "regular":
        advance(lg)


def main(seasons, seed):
    random.seed(seed)
    lg = new_league(user_abbr=None, seed=seed)
    out = defaultdict(int)
    for k in ("tiers", "pos", "types", "missed_pos", "region"):
        out[k] = Counter()
    out["weeks"], out["agl"] = [], []
    out["gp"] = defaultdict(list)
    t0 = time.time()
    for _ in range(seasons):
        one_season(lg, out)
    g = out["games"]
    tl = sum(n for k, n in out["tiers"].items() if k != "knock")
    print(f"{seasons} season(s), {g} games, {time.time() - t0:.0f}s")
    print("FREQUENCY")
    print(f"  time-loss injuries per team-game {tl / (2 * g):.2f}, knocks {out['tiers']['knock'] / (2 * g):.2f}")
    print("  by position: " + ", ".join(f"{p} {n / tl:.0%}" for p, n in out["pos"].most_common()))
    ri = out["inj"]
    print("  body region (all, knocks too): " + ", ".join(f"{r} {n / ri:.0%}" for r, n in out["region"].most_common()))
    print("    NFL 2012-14: knee 18%, ankle 12%, hamstring 9%, shoulder 8%, head 7%")
    print("    NFL shares: DB 22%, LB 15%, OL 15%, DL 15%, WR 14%, RB 10%, TE 6%, QB 3%")
    print("  top types: " + ", ".join(f"{n} {c}" for n, c in out["types"].most_common(12)))
    print("SEVERITY")
    print("  tiers: " + ", ".join(f"{k} {n / max(1, tl):.0%}" for k, n in out["tiers"].items() if k != "knock"))
    w = sorted(out["weeks"])
    if w:
        print(f"  games lost per time-loss injury: mean {sum(w) / len(w):.1f}, median {w[len(w) // 2]}")
    print(f"  injuries costing 4+ games (IR length) per team-season {out['ir4'] / seasons / len(lg.teams):.1f}")
    print(f"  torn ACLs {out['acl'] / seasons:.0f} a season (NFL ~{NFL['acl']}), "
          f"Achilles {out['achilles'] / seasons:.0f} (NFL ~{NFL['achilles']})")
    print("AVAILABILITY (week-1 starters)")
    a = sorted(out["agl"])
    print(f"  games lost per team: mean {sum(a) / len(a):.0f} (NFL AGL ~{NFL['agl']}), "
          f"min {a[0]}, median {a[len(a) // 2]}, max {a[-1]}")
    print("  games played of 17 by position: " + ", ".join(
        f"{p} {sum(v) / len(v):.1f}" for p, v in out["gp"].items()))
    allg = [x for v in out["gp"].values() for x in v]
    print(f"  starters who played every game: {sum(1 for x in allg if x >= 17) / len(allg):.0%}")
    print(f"  games played while still recovering: {out['slowed']}, lasting damage {out['dmg']}, "
          f"injury signings {out['signed'] / seasons:.0f} a season")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1, int(sys.argv[2]) if len(sys.argv) > 2 else 7)
