"""
rivalry_probe.py - rivalries, trades between division opponents, GMs' grudges and games against old clubs over some seasons.

    python tools/rivalry_probe.py [seasons] [seed] [--save f.json]     (~25 s a season; run seeds in parallel)
    python tools/rivalry_probe.py --report f1.json f2.json ...         pool leagues

Nobody runs the user's club here. NFL, 2002-2026: 3.5% of two-club trades were between division opponents (9.7% of pairs of
clubs share a division).
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import front_office as fo                       # noqa: E402
import rivalry                                  # noqa: E402
import season                                   # noqa: E402
import trades                                   # noqa: E402
import worldgen                                 # noqa: E402


def run(seasons, seed):
    random.seed(seed)
    lg = worldgen.new_league(user_abbr="DAL", seed=seed)
    years, now = [], {"trades": 0, "division": 0}
    real = trades.execute

    def execute(lg_, a, b, *args, **k):
        now["trades"] += 1
        now["division"] += rivalry.same_division(lg, a.abbr, b.abbr)
        return real(lg_, a, b, *args, **k)
    trades.execute = execute
    import market
    market.execute = execute
    try:
        while len(years) < seasons:
            was = lg.phase
            season.advance(lg)
            if lg.phase != was and lg.phase == "season_end":
                hot = sorted(lg.rivals.items(), key=lambda kv: -kv[1]["heat"])
                held = [(m["w"], m["why"]) for t in lg.teams.values() if fo.gm_of(t) for m in fo.gm_of(t).memory or []]
                asks = [fo.deal_ask(lg, a, b) for a in lg.teams.values() for b in lg.teams.values()
                        if a is not b and fo.gm_of(a) and fo.grudges(lg, a, b)]
                news = [n[3] for n in lg.news if n[0] == lg.year and n[2] == "Rivalry"]
                years.append(dict(now, news=news, levels={name: sum(rivalry.level(r["heat"]) == name for _k, r in hot)
                                                          for _f, name in rivalry.LEVELS},
                                  outside=sum(r["heat"] >= 30 and not rivalry.same_division(lg, *k) for k, r in hot),
                                  top=[(" - ".join(k), round(r["heat"])) for k, r in hot[:5]],
                                  held=len(held), sample=[w for _, w in sorted(held, reverse=True)[:4]], asks=asks))
                now = {"trades": 0, "division": 0}
    finally:
        trades.execute = market.execute = real
    return years


def report(leagues):
    rows = [y for years in leagues for y in years]
    n = len(rows)
    total = sum(y["trades"] for y in rows)
    print(f"{n} seasons. Trades a season {total / n:.1f}, between division opponents "
          f"{sum(y['division'] for y in rows) / max(1, total):.1%} (NFL 3.5%)")
    for name in rows[0]["levels"]:
        print(f"  {name}: {sum(y['levels'][name] for y in rows) / n:.1f} pairs of clubs")
    print(f"  rivals from different divisions: {sum(y['outside'] for y in rows) / n:.1f}")
    print(f"  grudges held: {sum(y['held'] for y in rows) / n:.1f}; stories: {sum(len(y['news']) for y in rows) / n:.1f} a season")
    asks = sorted(a for y in rows for a in y["asks"])
    if asks:
        print(f"  extra asked where there is a grudge: median {asks[len(asks) // 2]:.0%}, highest {asks[-1]:.0%}")
    last = rows[-1]
    print("  last season's fiercest: " + ", ".join(f"{k} {v}" for k, v in last["top"]))
    for w in last["sample"]:
        print("   -", w)
    for t in random.Random(0).sample(last["news"], min(12, len(last["news"]))):
        print("   *", t)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--report"]:
        report([json.load(open(f)) for f in args[1:]])
    else:
        save = args[args.index("--save") + 1] if "--save" in args else None
        nums = [int(a) for a in args if a.isdigit()]
        got = run(nums[0] if nums else 4, nums[1] if len(nums) > 1 else 1)
        if save:
            json.dump(got, open(save, "w"))
        report([got])
