"""
How many rookies become serviceable, by draft round, against the NFL.

    python tools/rookie_probe.py [seasons] [seed] [--save file.pkl]
    python tools/rookie_probe.py --report file.pkl [file2.pkl ...]

Serviceable: a regular starter (9+ starts) in at least 2 of his first 5 seasons; kickers and punters are
left out. NFL: rookies of 2013-20, 50%+ of offensive or defensive snaps in half his club's games
(nflverse snap counts). Needs 6+ seasons for one full class; ~20 s a season, run seeds in parallel.
"""
import os
import pickle
import random
import statistics as st
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

# origin: (serviceable a class, share of the round, players a class who appear in 3+ of 5 seasons)
NFL = {"R1": (26.9, .84, 30.9), "R2": (20.9, .66, 29.3), "R3": (17.4, .46, 32.9), "R4": (11.8, .31, 29.1),
       "R5": (8.5, .24, 24.3), "R6": (4.6, .12, 22.1), "R7": (2.8, .07, 16.8), "UDFA": (15.4, .05, 90.1)}
NFL_SEATS = {"R1-2": .476, "R3-4": .253, "R5-7": .149, "UDFA": .122}     # starter seasons, 2018-25
LATE = ("R5", "R6", "R7", "UDFA")


def seat(origin):
    return "UDFA" if origin == "UDFA" else "R1-2" if origin <= "R2" else "R3-4" if origin <= "R4" else "R5-7"


def simulate(n, seed):
    import draft
    from season import advance
    from worldgen import new_league
    random.seed(seed)
    rookies, talent = {}, []
    finish = draft.finish_draft

    def finish_draft(lg):
        cls = list(lg.draft_class) + [lg.find_player(x[3]) for x in lg.draft_log]
        finish(lg)
        for p in cls:
            if p is not None:
                rookies[p.id] = (p, lg.year + 1, f"R{p.draft['round']}" if p.draft else "UDFA")

    draft.finish_draft = finish_draft
    try:
        lg = new_league(user_abbr="DAL", seed=seed)
        for s in range(n):
            while lg.phase != "season_end":
                advance(lg)
            g = [p.grade for t in lg.teams.values() for p in t.roster] + [p.grade for p in lg.free_agents]
            talent.append([sum(x >= k for x in g) for k in (90, 82, 74)])
            print(f"season {s + 1}/{n}", flush=True)
            last = lg.year
            while s < n - 1 and lg.phase == "season_end" or lg.phase not in ("regular", "season_end"):
                advance(lg)
    finally:
        draft.finish_draft = finish
    rows = [{"origin": o, "rookie": y, "sleeper": p.overlooked > 0,
             "seasons": {k: (c["stats"]["gp"], c["stats"]["gs"]) for k, c in p.career.items()}}
            for p, y, o in rookies.values() if p.position not in ("K", "P")]
    return {"rows": rows, "last": last, "talent": talent}


def report(runs):
    by, classes, seats, talent = defaultdict(list), 0, Counter(), []
    for d in runs:
        done = {r["rookie"] for r in d["rows"] if r["rookie"] + 4 <= d["last"]}
        classes += len(done)
        talent += d["talent"][4:]
        for r in d["rows"]:
            for y, (_, gs) in r["seasons"].items():
                if gs >= 9 and y >= d["last"] - 1:
                    seats[seat(r["origin"])] += 1
            if r["rookie"] in done:
                first = [r["seasons"].get(y, (0, 0)) for y in range(r["rookie"], r["rookie"] + 5)]
                by[r["origin"]].append((sum(gs >= 9 for _, gs in first), sum(gp >= 1 for gp, _ in first), r["sleeper"]))
    if not classes:
        print("No class has five seasons behind it yet: simulate 6 or more.")
        return
    print(f"\n{classes} classes        serviceable a class (share)      in 3+ of 5 seasons, a class")
    for o, (n, share, seen) in NFL.items():
        m = by[o]
        k = sum(x[0] >= 2 for x in m)
        print(f"  {o:5} game {k / classes:5.1f} ({k / max(1, len(m)):4.0%})   NFL {n:5.1f} ({share:4.0%})"
              f"      game {sum(x[1] >= 3 for x in m) / classes:5.1f}   NFL {seen:5.1f}")
    late = sum(x[0] >= 2 for o in LATE for x in by[o]) / classes
    slp = sum(x[0] >= 2 for o in LATE for x in by[o] if x[2]) / classes
    print(f"  round 5 to undrafted: game {late:.1f} ({slp:.1f} of them sleepers), NFL {sum(NFL[o][0] for o in LATE):.1f}")
    tot = max(1, sum(seats.values()))
    print("  starter seasons by origin, last two seasons: " +
          ", ".join(f"{k} {seats[k] / tot:.0%} (NFL {v:.0%})" for k, v in NFL_SEATS.items()))
    if talent:
        print("  league talent from season 5: 90+, 82+, 74+: " + ", ".join(f"{st.mean(x):.0f}" for x in zip(*talent)))


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--report" in a:
        report([pickle.load(open(f, "rb")) for f in a[a.index("--report") + 1:]])
        sys.exit()
    save = a[a.index("--save") + 1] if "--save" in a else None
    nums = [int(x) for x in a if x.isdigit()]
    run = simulate(nums[0] if nums else 10, nums[1] if len(nums) > 1 else 1)
    if save:
        pickle.dump(run, open(save, "wb"))
    report([run])
