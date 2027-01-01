"""
Locker rooms over several seasons: how chemistry is spread, what drives it, what it does.

    python tools/room_probe.py [seasons] [seed]      (~25 s a season)

Prints: chemistry by week pooled over clubs (mean, spread, labels), the average size of each part of the target,
how chemistry follows winning and what it adds beyond talent (win share against team rating and chemistry),
events a season by kind, players-only meetings, clubs that quit, captains, morale, partnerships (the average
familiarity on every pass thrown and of starting lines, which RAPPORT_MID and OL_MID are centred on).
"""
import os
import random
import statistics as st
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)


def ols(xs, ys):
    """Least squares y = a + b1 x1 + b2 x2 (two predictors)."""
    n = len(ys)
    m1, m2, my = (sum(x[0] for x in xs) / n, sum(x[1] for x in xs) / n, sum(ys) / n)
    s11 = sum((x[0] - m1) ** 2 for x in xs)
    s22 = sum((x[1] - m2) ** 2 for x in xs)
    s12 = sum((x[0] - m1) * (x[1] - m2) for x in xs)
    s1y = sum((x[0] - m1) * (y - my) for x, y in zip(xs, ys))
    s2y = sum((x[1] - m2) * (y - my) for x, y in zip(xs, ys))
    d = s11 * s22 - s12 * s12
    b1 = (s1y * s22 - s2y * s12) / d
    b2 = (s2y * s11 - s1y * s12) / d
    return b1, b2


def corr(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy) if sx and sy else 0.0


def main(n, seed, skip=0, exp=False):
    import locker_room as lr
    from season import advance
    from worldgen import new_league
    random.seed(seed)
    lg = new_league(user_abbr=None, seed=seed)
    fam = []
    orig = lr.comp_edge

    def edge(qb, rec):
        fam.append(lr.familiarity(qb, rec))
        return orig(qb, rec)
    lr.comp_edge = edge
    if exp:                     # each club plays with a fixed room form, to measure what form is worth
        rng = random.Random(seed)
        fixed = {a: rng.choice((-lr.FORM, lr.FORM)) for a in lg.teams}

        def set_form(lg_, team, gone=False):
            team.room_form = fixed[team.abbr]
            team.room_quit = False
        lr.set_form = set_form
    weekly, parts, seasons, events, quits = [], defaultdict(list), [], Counter(), 0
    lines, morale = [], []
    for s in range(n):
        measure = s >= skip
        seen_log = {a: len(t.room_log or []) for a, t in lg.teams.items()}
        while lg.phase != "season_end":
            was = lg.phase
            advance(lg)
            if measure and was == "regular":
                for t in lg.teams.values():
                    weekly.append(t.chemistry)
                    quits += bool(t.room_quit)
                    if lg.week % 6 == 0:
                        for k, _l, v in lr.factors(lg, t):
                            parts[k].append(v)
                        ol = [p for p in t.roster if p.position in ("OT", "IOL")]
                        st_ol = [p for p in ol if p.id in t.starter_ids()]
                        lines.append(lr.line_cohesion(st_ol))
                        morale += [p.morale for p in t.roster]
        if measure:
            for a, t in lg.teams.items():
                r = lg.standings[a]
                seasons.append((lg.team_rating(t, "OVR"), t.chemistry, r.pct, (r.pf - r.pa) / max(1, r.games)))
                for e in (t.room_log or [])[seen_log.get(a, 0):]:
                    if e[0] == lg.year:
                        events[e[2]] += 1
        print(f"season {s + 1}/{n}", flush=True)
        while s < n - 1 and lg.phase != "regular":
            advance(lg)
    m = max(1, n - skip)
    print(f"\n{m} seasons measured, {len(lg.teams)} clubs")
    ws = sorted(weekly)
    print(f"weekly chemistry: mean {st.mean(ws):.1f}, sd {st.pstdev(ws):.1f}, "
          f"10/50/90th {ws[len(ws) // 10]:.0f} / {ws[len(ws) // 2]:.0f} / {ws[len(ws) * 9 // 10]:.0f}, "
          f"min {ws[0]:.0f}, max {ws[-1]:.0f}")
    lab = Counter(lr.label(c) for c in ws)
    print("  labels: " + ", ".join(f"{k} {lab[k] / len(ws) * 100:.0f}%" for _lo, k in lr.LABELS))
    print("parts of the target (mean, sd): " + "; ".join(f"{k} {st.mean(v):+.1f} ({st.pstdev(v):.1f})"
                                                          for k, v in parts.items()))
    chem = [x[1] for x in seasons]
    print(f"season end: corr(chemistry, win%) {corr(chem, [x[2] for x in seasons]):.2f}, "
          f"corr(chemistry, team OVR) {corr(chem, [x[0] for x in seasons]):.2f}")
    if exp:
        hi = [x[3] for x, a in zip(seasons, [a for _ in range(m) for a in lg.teams]) if fixed[a] > 0]
        lo = [x[3] for x, a in zip(seasons, [a for _ in range(m) for a in lg.teams]) if fixed[a] < 0]
        print(f"  experiment: clubs at +{lr.FORM} form {st.mean(hi):+.2f} pts/game, at -{lr.FORM} {st.mean(lo):+.2f}")
    b1, b2 = ols([(x[0], x[1]) for x in seasons], [x[3] for x in seasons])
    print(f"  points a game per 10 chemistry, with team OVR held: {b2 * 10:+.2f} (per OVR point {b1:+.2f})")
    print(f"events a season: " + ", ".join(f"{k} {v / m:.1f}" for k, v in events.most_common()))
    print(f"club-weeks playing out the string: {quits / m:.1f} a season")
    print(f"morale: mean {st.mean(morale):.1f}, under 35: {sum(1 for x in morale if x < 35) / len(morale) * 100:.1f}%")
    if fam:
        print(f"familiarity on passes: mean {st.mean(fam):.2f} (RAPPORT_MID {lr.RAPPORT_MID}), "
              f"first-game pairs {sum(1 for f in fam if f == 0) / len(fam) * 100:.0f}%")
    if lines:
        print(f"starting line cohesion: mean {st.mean(lines):.2f} (OL_MID {lr.OL_MID}), sd {st.pstdev(lines):.2f}")
    caps = Counter(len(t.captains or []) for t in lg.teams.values())
    print(f"captains per club: {dict(caps)}")
    best = sorted(lg.teams.values(), key=lambda t: -t.chemistry)
    for t in best[:3] + best[-3:]:
        print(f"  {t.abbr} {t.chemistry:.0f} {lr.label(t.chemistry)}: " +
              ", ".join(f"{l} {v:+.1f}" for _k, l, v in lr.factors(lg, t)))


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(int(a[0]) if a else 4, int(a[1]) if len(a) > 1 else 1, exp="--experiment" in sys.argv)
