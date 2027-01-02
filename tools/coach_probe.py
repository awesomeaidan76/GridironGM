"""
Coaches and executives over several seasons: job security, firings, the room's trust in its coach, coach-GM
working relationships, power struggles and how coaches grow.

    python tools/coach_probe.py [seasons] [seed] [--save f.json]      (~22 s a season; run seeds in parallel)
    python tools/coach_probe.py --report f1.json f2.json              (pools the tenures of several leagues)

Prints a season-by-season count of head coach firings (after the season and in it), interim coaches kept,
retirements, GM firings, power struggles and clubs that change who controls the roster; then head coach and
GM tenures against the NFL, measured as the NFL's are: completed seasons of the men in the job before a season
starts, so a new hire counts 0 (NFL_HC, NFL_GM below). New leagues open with such a mix (tenures.py), so the early
seasons should read like the later ones. Also the spread of buy-in and working relationships, and the league's
average coach ratings by season (to see that coaching does not drift better or worse on its own).
"""
import json
import os
import random
import statistics as st
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)


# The NFL's sitting men, before the season. Coaches 2017 (footballperspective.com). GMs 2017, 2022 and 2025
# (the same and profootballrumors.com), without Jerry Jones and Mike Brown, who own their clubs.
NFL_HC = "mean 4.2, median 2.5-3, 10 or more seasons 16%"
NFL_GM = "mean 5.1-6.3, median 3.5-4, 10 or more seasons 17-28%"
SETTLED = 0                  # seasons to leave out of the tenures


def causes(news):
    """{club: why its head coach or GM left} from one batch of news."""
    hc, gm = {}, {}
    for _y, _w, _c, text, abbr in ((n + (None,) * 5)[:5] for n in news):
        if "fire head coach" in text:
            hc[abbr] = ("in season" if "in the middle" in text else "new GM" if "wants his own man" in text
                        else "power struggle" if "power struggle" in text else "fired")
        elif "will not keep interim" in text:
            hc[abbr] = "interim"
        elif "head coach" in text and "retires" in text:
            hc[abbr] = "retired"
        elif "fire general manager" in text:
            gm[abbr] = "fired"
        elif "general manager" in text and "retires" in text:
            gm[abbr] = "retired"
    return hc, gm


def recent(team):
    h = team.history[-3:]
    return sum(x["w"] + 0.5 * x["t"] for x in h) / max(1, sum(x["w"] + x["l"] + x["t"] for x in h))


def tenures(leagues):
    """Sitting tenures and departures by cause, over several leagues."""
    for who, nfl in (("hc", NFL_HC), ("gm", NFL_GM)):
        sit = sorted(x for lg in leagues for row in lg[who][SETTLED:] for x in row)
        name = "head coaches" if who == "hc" else "GMs"
        if sit:
            print(f"{name}, seasons with their club before a season: mean {st.mean(sit):.1f}, "
                  f"median {st.median(sit):g}, 10 or more {sum(x >= 10 for x in sit) / len(sit):.0%}, "
                  f"longest {sit[-1]} (NFL {nfl})")
        outs = [x for lg in leagues for x in lg[who + "_out"] if x[0] >= SETTLED]
        n = sum(max(0, len(lg[who]) - SETTLED) for lg in leagues)
        for why in sorted({x[1] for x in outs}):
            ten = [x[2] for x in outs if x[1] == why]
            print(f"    {why}: {len(ten) / n:.1f} a season, after {st.mean(ten):.1f} seasons on average")
        good = [x for x in outs if x[1] in ("fired", "new GM") and x[3] >= 0.5]
        if n:
            print(f"    fired with a winning or even record over their last three seasons: {len(good) / n:.1f} a season")


def count(news, year, text):
    return sum(1 for n in news if n[0] == year and text in n[3])


def main(n, seed, save=None):
    import front_office as fo
    from season import advance
    from worldgen import new_league
    random.seed(seed)
    lg = new_league(user_abbr=None, seed=seed)
    rows, buy, rel, heat, ratings = [], [], [], [], []
    data = dict(seed=seed, hc=[], gm=[], hc_out=[], gm_out=[], clubs=[])
    for s in range(n):
        year = lg.year
        while lg.phase != "season_end":
            was = lg.phase
            old = {a: (t.coach, t.coach.team_seasons, fo.gm_of(t), getattr(fo.gm_of(t), "seasons", 0))
                   for a, t in lg.teams.items()}
            seen = len(lg.news)
            advance(lg)
            hc, gm = causes([x for x in lg.news if x[0] == year][-200:] if lg.phase == "season_end" else
                            lg.news[seen:])
            for a, t in lg.teams.items():
                if a in hc and t.coach is not old[a][0]:
                    data["hc_out"].append((s, hc[a], old[a][1] + 1, recent(t)))
                if a in gm and fo.gm_of(t) is not old[a][2]:
                    data["gm_out"].append((s, gm[a], old[a][3] + 1, recent(t)))
            if was == "regular" and lg.week % 4 == 0:
                for t in lg.teams.values():
                    if getattr(t, "buy_in", None) is not None:
                        buy.append(t.buy_in)
                    if getattr(t, "working", None) is not None:
                        rel.append(t.working)
                    if getattr(t, "coach_heat", None) is not None:
                        heat.append(t.coach_heat)
        news = [x for x in lg.news if x[0] == year]
        rows.append(dict(
            year=year,
            fired=count(news, year, "fire head coach"),
            mid=count(news, year, "in the middle of the season"),
            interim_kept=count(news, year, "keep interim") - count(news, year, "not keep interim"),
            interim_gone=count(news, year, "not keep interim"),
            retired=sum(1 for x in news if "head coach" in x[3] and "retires" in x[3]),
            gm_fired=count(news, year, "fire general manager"),
            struggle=count(news, year, "power struggle"),
            power=count(news, year, "control of the roster") + count(news, year, "final say"),
            **{k: sum(1 for t in lg.teams.values() for e in t.staff_log or [] if e[0] == year and e[2] == k)
               for k in ("clash", "lost", "backed")},
            resign=count(news, year, "steps down"),
        ))
        data["hc"].append([t.coach.team_seasons for t in lg.teams.values()])
        data["gm"].append([t.gm.seasons for t in lg.teams.values() if getattr(t, "gm", None) is not None])
        data["clubs"].append([(a, t.history[-1]["w"], t.history[-1]["l"], t.history[-1]["t"], t.history[-1]["exit"],
                               t.owner.patience, t.owner.ambition) for a, t in lg.teams.items()])
        if save:
            with open(save, "w") as f:
                json.dump(data, f)
        ratings.append(st.mean(t.coach.overall for t in lg.teams.values()))
        print(f"season {s + 1}/{n}: " + ", ".join(f"{k} {v}" for k, v in rows[-1].items() if k != "year"),
              flush=True)
        if s < n - 1:
            while lg.phase != "regular":
                advance(lg)
    m = len(rows)
    print(f"\n{m} seasons, {len(lg.teams)} clubs")
    for k in ("fired", "mid", "interim_kept", "interim_gone", "retired", "gm_fired", "struggle", "power", "clash", "lost", "backed", "resign"):
        print(f"  {k}: {sum(r[k] for r in rows) / m:.2f} a season")
    print(f"  clubs starting the next season with a new head coach: "
          f"{sum(x == 0 for row in data['hc'] for x in row) / m:.1f} a season (NFL about 7), a new GM: "
          f"{sum(x == 0 for row in data['gm'] for x in row) / m:.1f}")
    tenures([data])
    for name, xs in (("buy-in", buy), ("working relationship", rel), ("coach heat", heat)):
        if xs:
            xs = sorted(xs)
            print(f"{name}: mean {st.mean(xs):.1f}, sd {st.pstdev(xs):.1f}, 10/50/90th "
                  f"{xs[len(xs) // 10]:.0f} / {xs[len(xs) // 2]:.0f} / {xs[len(xs) * 9 // 10]:.0f}")
    print("average head coach overall by season: " + ", ".join(f"{x:.2f}" for x in ratings))
    power = Counter(getattr(t, "power", None) or "GM-led" for t in lg.teams.values())
    print(f"who controls the roster now: {dict(power)}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--report":
        pool = []
        for path in a[1:]:
            with open(path) as f:
                pool.append(json.load(f))
        tenures(pool)
    else:
        out = a[a.index("--save") + 1] if "--save" in a else None
        a = [x for x in a if not x.startswith("--") and x != out]
        main(int(a[0]) if a else 4, int(a[1]) if len(a) > 1 else 1, out)
