"""
Team identities over several seasons: what clubs are named for, how long they keep it, traditions and how
often coaches change their own systems.

    python tools/identity_probe.py [seasons] [seed]      (~33 s a season; run seeds in parallel)

Prints, per season, how many clubs were each offensive and defensive identity and the system changes; then how
often a club keeps its identity from one season to the next (with the same head coach and with a new one), how
many clubs are "known for" something, how long traditions last, and the league's offense by season to see that
nothing drifts.
"""
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)


def main(n, seed):
    import identity
    from season import advance
    from worldgen import new_league
    random.seed(seed)
    lg = new_league(user_abbr=None, seed=seed)
    known_runs, known_now = [], []
    seen = {}
    for _ in range(n):
        while lg.phase != "season_end":
            advance(lg)
        year = lg.year
        ids = {t.abbr: t.identity_history[-1] for t in lg.teams.values() if t.identity_history
               and t.identity_history[-1]["year"] == year}
        off = Counter(h["off"] for h in ids.values())
        dfn = Counter(h["def"] for h in ids.values())
        sw = [x for t in lg.teams.values() for x in (t.coach.system_log or []) if x[0] == year]
        av = lg.history[-1]["averages"]
        print(f"{year}: pass rate {av['pass_rate']:.1f}  ppg {av['ppg']:.1f}  ypc {av['ypc']:.2f}  "
              f"ny/a {av['ny_a']:.2f}")
        print("   offense: " + ", ".join(f"{k} {v}" for k, v in off.most_common()))
        print("   defense: " + ", ".join(f"{k} {v}" for k, v in dfn.most_common()))
        print(f"   system changes before this season: {len(sw)}  "
              + "; ".join(f"{x[1]} {x[2]} {x[3]}->{x[4]} ({x[5]})" for x in sw))
        known = {t.abbr: [k[0] for k in identity.known_for(t)] for t in lg.teams.values()}
        known_now.append(sum(1 for v in known.values() if v))
        for a, names in known.items():
            for nm in names:
                seen[(a, nm)] = seen.get((a, nm), 0) + 1
        advance(lg)
    same_c = same_n = diff_c = diff_n = 0
    for t in lg.teams.values():
        h = t.identity_history or []
        for a, b in zip(h, h[1:]):
            kept = a["off"] == b["off"] and a["off"] != identity.BALANCED
            if a["coach"] == b["coach"]:
                same_n += 1
                same_c += kept
            else:
                diff_n += 1
                diff_c += kept
    print(f"offense identity kept next season: same coach {same_c / max(1, same_n):.0%} ({same_n}), "
          f"new coach {diff_c / max(1, diff_n):.0%} ({diff_n})")
    print(f"clubs known for something, by season: {known_now}")
    runs = Counter(seen.values())
    print("seasons a club stayed known for an identity: " + ", ".join(f"{k}: {v}" for k, v in sorted(runs.items())))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4, int(sys.argv[2]) if len(sys.argv) > 2 else 1)
