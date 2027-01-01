"""
Coaches and executives over several seasons: job security, firings, the room's trust in its coach, coach-GM
working relationships, power struggles and how coaches grow.

    python tools/coach_probe.py [seasons] [seed]      (~22 s a season)

Prints a season-by-season count of head coach firings (after the season and in it), interim coaches kept,
retirements, GM firings, power struggles and clubs that change who controls the roster; then head coach and
GM tenures against the NFL (about 7 head coaching changes a season, 1-2 of them in the season; average tenure
about 4 years for coaches and 7 for GMs), the spread of buy-in and working relationships, and the league's
average coach ratings by season (to see that coaching does not drift better or worse on its own).
"""
import os
import random
import statistics as st
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)


def count(news, year, text):
    return sum(1 for n in news if n[0] == year and text in n[3])


def main(n, seed):
    from season import advance
    from worldgen import new_league
    random.seed(seed)
    lg = new_league(user_abbr=None, seed=seed)
    rows, buy, rel, heat, ratings = [], [], [], [], []
    hc_ten, gm_ten = [], []
    for s in range(n):
        year = lg.year
        while lg.phase != "season_end":
            was = lg.phase
            advance(lg)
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
        hc_ten += [t.coach.team_seasons for t in lg.teams.values()]
        gm_ten += [t.gm.seasons for t in lg.teams.values() if getattr(t, "gm", None) is not None]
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
    print(f"  head coach changes a season (fired, retired, stepped down, interim let go): "
          f"{sum(r['fired'] + r['retired'] + r['resign'] + r['interim_gone'] for r in rows) / m:.1f} (NFL about 7)")
    late = hc_ten[len(hc_ten) // 2:]
    print(f"head coach seasons with his club (second half): mean {st.mean(late):.1f} (NFL about 4.2)")
    late = gm_ten[len(gm_ten) // 2:]
    print(f"GM seasons with his club (second half): mean {st.mean(late):.1f} (NFL about 7)")
    for name, xs in (("buy-in", buy), ("working relationship", rel), ("coach heat", heat)):
        if xs:
            xs = sorted(xs)
            print(f"{name}: mean {st.mean(xs):.1f}, sd {st.pstdev(xs):.1f}, 10/50/90th "
                  f"{xs[len(xs) // 10]:.0f} / {xs[len(xs) // 2]:.0f} / {xs[len(xs) * 9 // 10]:.0f}")
    print("average head coach overall by season: " + ", ".join(f"{x:.2f}" for x in ratings))
    power = Counter(getattr(t, "power", None) or "GM-led" for t in lg.teams.values())
    print(f"who controls the roster now: {dict(power)}")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(int(a[0]) if a else 4, int(a[1]) if len(a) > 1 else 1)
