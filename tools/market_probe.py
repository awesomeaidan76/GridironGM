"""
market_probe.py - how free agency goes over some seasons, against the NFL.

    python tools/market_probe.py [seasons] [seed] [--save f.pkl]     (~20 s a season; run seeds in parallel)
    python tools/market_probe.py --report f1.pkl f2.pkl ...          pool leagues

Nobody runs the user's club here. The first three offseasons of a new league are left out when there are more.
NFL deal lengths by yearly pay (signings 2021-2025): $20M+ 3.7 years, $15-20M 3.4, $10-15M 2.7, $5-10M 2.3, $2-5M 1.5.
"""
import os
import pickle
import random
import statistics as st
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import contracts                                # noqa: E402
import free_agency as fa                        # noqa: E402
import front_office as fo                       # noqa: E402
import season                                   # noqa: E402
import worldgen                                 # noqa: E402

GOOD, STAR = 77, 84
BANDS = [("$20M+ of a $265M cap", .075, 9), ("$15-20M", .056, .075), ("$10-15M", .038, .056), ("$5-10M", .019, .038),
         ("$2-5M", .008, .019), ("near the minimum", 0, .008)]
WARM_UP = 3


def run(seasons, seed):
    random.seed(seed)
    lg = worldgen.new_league(user_abbr="DAL", seed=seed)
    years, now = [], None
    real = fa.sign

    def sign(lg_, team, p, salary, years_, *a, **k):
        if now is not None:
            cap = lg.salary_cap
            now["signed"].append({"phase": lg.phase, "round": lg.fa_wave, "ovr": p.ovr, "age": p.age, "years": years_,
                                  "share": salary / cap, "value": contracts.market_value(p, cap) / cap,
                                  "big": fo.big_year(lg, p), "out": lg.playoff_exit.get(team.abbr, -1) < 0})
        return real(lg_, team, p, salary, years_, *a, **k)
    fa.sign = sign
    try:
        while len(years) < seasons or lg.phase != "regular" or lg.week < 4:
            was = lg.phase
            season.advance(lg)
            if lg.phase == "free_agency" and was != lg.phase:
                now = {"signed": [], "open": [p.ovr for p in lg.free_agents]}
                years.append(now)
            if now is not None and lg.phase == "regular" and lg.week == 0:
                now["left"] = [p.ovr for p in lg.free_agents]
    finally:
        fa.sign = real
    return years


def report(leagues):
    rows = [y for years in leagues for y in (years[WARM_UP:] if len(years) > WARM_UP else years)]
    n = len(rows)
    print(f"{n} offseasons, per offseason:")
    for name, low in ((f"{GOOD}+", GOOD), (f"{STAR}+", STAR)):
        got = [s for y in rows for s in y["signed"] if s["ovr"] >= low]
        market = [s for s in got if s["phase"] in ("free_agency", "draft")]
        by = Counter(s["round"] + 1 if s["phase"] == "free_agency" else "late" for s in market)
        cheap = sum(s["share"] < 0.35 * s["value"] for s in got)
        print(f"  {name}: {sum(o >= low for y in rows for o in y['open']) / n:.1f} on the market, unsigned at kickoff "
              f"{sum(o >= low for y in rows for o in y['left']) / n:.1f}, signed under 35% of value {cheap / n:.1f}")
        print("      signed by round " + ", ".join(f"{k}: {by[k] / n:.1f}" for k in (1, 2, 3, 4, 5, "late")))
        if market:
            q = sorted(s["share"] / s["value"] for s in market)
            print(f"      price against market value: 10% {q[len(q) // 10]:.2f}, median {q[len(q) // 2]:.2f}, "
                  f"90% {q[len(q) * 9 // 10]:.2f}")
    big = [s for y in rows for s in y["signed"] if s.get("big", 0) >= 0.5 and s["phase"] in ("free_agency", "draft")]
    if big:
        over = [s for s in big if s["share"] >= s["value"] * fo.BIG_YEAR_NEWS]
        print(f"  coming off a big year: {len(big) / n:.1f} signed, overpaid by 12%+ {len(over) / n:.1f}"
              + (f" ({sum(s['out'] for s in over) / len(over):.0%} by clubs that missed the playoffs)" if over else ""))
    deals = [s for y in rows for s in y["signed"] if s["phase"] in ("free_agency", "draft")]
    print("  deals by yearly pay:")
    for name, low, high in BANDS:
        g = [s["years"] for s in deals if low <= s["share"] < high]
        if g:
            print(f"      {name:22s} {len(g) / n:5.1f} a year, {st.mean(g):.1f} years on average")


def main(argv):
    if argv and argv[0] == "--report":
        leagues = []
        for path in argv[1:]:
            with open(path, "rb") as f:
                leagues.append(pickle.load(f))
        return report(leagues)
    save = None
    if "--save" in argv:
        i = argv.index("--save")
        save = argv[i + 1]
        del argv[i:i + 2]
    years = run(int(argv[0]) if argv else 5, int(argv[1]) if len(argv) > 1 else 1)
    if save:
        with open(save, "wb") as f:
            pickle.dump(years, f)
    report([years])


if __name__ == "__main__":
    main(sys.argv[1:])
