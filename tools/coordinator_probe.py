"""
Coordinators with systems of their own, over several seasons.

    python tools/coordinator_probe.py [seasons] [seed]      (~30 s a season; run seeds in parallel)

Prints who runs each side of the ball, how often the system in place is not the head coach's own, system changes
a season and what caused them (new head coach, new coordinator, the head coach's own change), the spread of
systems, and the league's averages by season.
"""
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)


def main(n, seed):
    import coordinators as co
    from season import advance
    from worldgen import new_league
    random.seed(seed)
    lg = new_league(user_abbr=None, seed=seed)
    last = None
    for i in range(n):
        while lg.phase != "regular" or lg.week > 0:
            advance(lg)
        now = {(a, s): (co.running(t.coach, s), t.coach.name, t.staff[co.ROLE[s]].name)
               for a, t in lg.teams.items() for s in co.ROLE}
        why = Counter()
        if last:
            for k, (sch, hc, m) in now.items():
                if sch != last[k][0]:
                    why["new head coach" if hc != last[k][1] else "new coordinator" if m != last[k][2]
                        else "same men"] += 1
        men = sum(1 for k in now if last and now[k][2] != last[k][2])
        last = now
        given = {s: sum(co.hands(t.coach)[s] for t in lg.teams.values()) for s in co.ROLE}
        differ = sum(co.own_system(t.coach, s) != co.running(t.coach, s) for t in lg.teams.values() for s in co.ROLE)
        while lg.phase != "season_end":
            advance(lg)
        av = lg.history[-1]["averages"]
        print(f"{lg.year}: coordinators run {given['off']} offenses, {given['def']} defenses; {differ} of 64 sides not "
              f"the head coach's own system; system changes {dict(why)}, new coordinators {men}")
        print("   " + "  ".join(f"{k} {av[k]:.2f}" for k in ("pass_rate", "ppg", "ypc", "ny_a", "comp_pct", "pass_td",
                                                            "rush_td", "sack_rate", "int_rate")))
    for s in co.ROLE:
        print(s, Counter(co.running(t.coach, s) for t in lg.teams.values()).most_common())


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3, int(sys.argv[2]) if len(sys.argv) > 2 else 1)
