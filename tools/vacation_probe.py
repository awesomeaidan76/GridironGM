"""
Does the staff run the user's club like a CPU club? One full season away per seed:

    python tools/vacation_probe.py [seeds] [first seed]      (~1 min for 4 seeds on 4 cores)

Prints the user's club against the average CPU club: roster moves, weeks short of 53 or of healthy
starters, wins above what its talent predicts, and what happened to trade offers.
"""
import os
import random
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)


def run(job):
    seed, mode = job
    import free_agency as fa
    import season
    import vacation
    from position_fit import STARTERS, RETURN_SLOTS
    from settings import settings
    from worldgen import new_league
    random.seed(seed)
    lg = new_league(user_abbr="NOL", seed=seed)
    while lg.phase != "regular":
        season.advance(lg)
    ranks = lg.strength_order()
    user = lg.user_abbr
    if mode != "ignored":
        vacation.begin(lg, staff=True, trades="accept")
    slots = [s for s in STARTERS if s not in RETURN_SLOTS]
    short = {a: 0 for a in lg.teams}
    under = dict(short)
    joined = dict(short)
    ids = {a: {p.id for p in t.roster} for a, t in lg.teams.items()}
    while lg.phase == "regular":
        season.advance(lg)
        vacation.after_step(lg)
        for a, t in lg.teams.items():
            short[a] += sum(1 for s in slots if len(t.depth(s)) < STARTERS[s])
            under[a] += fa.active_count(t) != settings["roster_size"]
            now = {p.id for p in t.roster}
            joined[a] += len(now - ids[a])
            ids[a] = now
    offers = list(lg.vacation["offers"]) if lg.vacation else []
    s = vacation.end(lg)

    def cpu(d):
        return sum(v for a, v in d.items() if a != user) / (len(d) - 1)
    return {"seed": seed, "mode": mode, "rank": ranks.index(user) + 1, "wins": lg.standings[user].w,
            "short": (short[user], cpu(short)), "under": (under[user], cpu(under)),
            "joined": (joined[user], cpu(joined)), "offers": offers,
            "lines": (len(s["depth"]), len(s["roster"])) if s else None}


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    jobs = [(first + i, m) for i in range(n) for m in ("away", "ignored")]
    with Pool(min(len(jobs), os.cpu_count() or 1)) as pool:
        rows = pool.map(run, jobs, chunksize=1)
    for mode in ("away", "ignored"):
        mine = [r for r in rows if r["mode"] == mode]
        print(f"\n{'Staff in charge' if mode == 'away' else 'No staff, nobody home'} ({len(mine)} seasons)")
        for key, text in (("joined", "players added in season"), ("short", "slot-weeks short of healthy starters"),
                          ("under", "weeks not at the roster limit")):
            print(f"  {text:40} yours {sum(r[key][0] for r in mine) / len(mine):5.1f}   "
                  f"CPU clubs {sum(r[key][1] for r in mine) / len(mine):5.1f}")
        print("  wins (preseason rank): " + ", ".join(f"{r['wins']} ({r['rank']})" for r in mine))
    offers = [o for r in rows for o in r["offers"]]
    yes = [o for o in offers if o.startswith("Accepted")]
    print(f"\nTrade offers {len(offers)}, accepted {len(yes)}")
    for o in offers[:12] + yes[:6]:
        print("  " + o)


if __name__ == "__main__":
    main()
