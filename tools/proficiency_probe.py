"""
Situational proficiency (proficiency.py): how the league reads, and the reference it is read against.

    python tools/proficiency_probe.py [leagues] [first seed]          # spread and examples
    python tools/proficiency_probe.py [leagues] [first seed] --fit    # print a new proficiency.REF

Starters of new leagues (which open at the settled talent level). ~5 s a league.
"""
import os
import statistics
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import proficiency as pf                                                            # noqa: E402
from position_fit import STARTERS                                                   # noqa: E402
from worldgen import new_league                                                     # noqa: E402


def starters(lg):
    for t in lg.teams.values():
        for pos in pf.SITUATIONS:
            n = STARTERS.get(pos, 1)
            for p in sorted((q for q in t.roster if q.position == pos), key=lambda q: -q.grade)[:n]:
                yield p


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = int(args[0]) if args else 4
    seed = int(args[1]) if len(args) > 1 else 11
    raw = defaultdict(lambda: defaultdict(list))
    players = []
    for s in range(seed, seed + n):
        lg = new_league(seed=s, user_abbr="DAL")
        for p in starters(lg):
            players.append(p)
            for k, v in pf.raw(p.attrs, p.position).items():
                raw[p.position][k].append(v)
    if "--fit" in sys.argv:
        print("REF = {")
        for pos, table in raw.items():
            items = ", ".join(f'"{k}": ({statistics.fmean(v):.2f}, {statistics.pstdev(v):.2f})'
                              for k, v in table.items())
            print(f'    "{pos}": {{{items}}},')
        print("}")
        return
    print(f"{len(players)} starters from {n} leagues")
    for pos in pf.SITUATIONS:
        group = [p for p in players if p.position == pos]
        if not group:
            continue
        tiers = Counter()
        per = []
        for p in group:
            good, bad = pf.highlights(p)
            per.append(len(good) + len(bad))
            for k, z in pf.scores(p.attrs, pos).items():
                tiers[pf.tier(z)] += 1
        tot = sum(tiers.values())
        print(f"{pos:5} n={len(group):4}  " + "  ".join(f"{t} {tiers[t] / tot:5.1%}" for t in
                                                    ("Specialty", "Strength", "Solid", "Weakness"))
              + f"  standouts a player {statistics.fmean(per):.1f}, none {sum(x == 0 for x in per) / len(per):.0%}")
    print()
    for pos in ("QB", "WR", "EDGE", "CB"):
        for p in [p for p in players if p.position == pos][:3]:
            print(f"{pos} {p.name:22} OVR {p.ovr}: {pf.summary(p)}")


if __name__ == "__main__":
    main()
