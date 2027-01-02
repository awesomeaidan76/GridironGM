"""
Scheme overalls over a few seasons (scheme_ovr.py).

    python tools/scheme_probe.py [seasons] [seed]
    python tools/scheme_probe.py --fit [leagues]

Prints, for an all-CPU league: how far scheme OVR sits from OVR on every club (by position, and the
widest gaps among good players), how many CPU starting jobs the fit decides (a lower-OVR natural
starting over a higher-OVR one at his own position), the starters' average fit each season (front
offices that value fit should build rosters that suit their systems), and whether the fit shows up on
the field: production per play against OVR and fit for backs and receivers.

--fit prints a fresh scheme_ovr.REF: what every attribute usually is for a man of a given ability, from new leagues and
the same ones three and five seasons on (~2 min a league). Needed when player creation or growth changes a lot.
"""
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
from worldgen import new_league            # noqa: E402
from season import advance                 # noqa: E402
from position_fit import STARTERS          # noqa: E402
import scheme_ovr                          # noqa: E402

POS = ["QB", "RB", "FB", "WR", "TE", "OT", "IOL", "DT", "EDGE", "LB", "CB", "S"]


def gaps(lg):
    print("position  mean  sd   <=-4  >=+3   (own club's system, rostered players)")
    for pos in POS:
        d = [scheme_ovr.delta(p, t) for t in lg.teams.values() for p in t.roster if p.position == pos]
        if d:
            print(f"{pos:8} {st.mean(d):+5.2f} {st.pstdev(d):4.1f} {100 * sum(x <= -4 for x in d) / len(d):4.0f}% "
                  f"{100 * sum(x >= 3 for x in d) / len(d):4.0f}%")
    good = [(scheme_ovr.delta(p, t), p, t) for t in lg.teams.values() for p in t.roster if p.ovr >= 84]
    good.sort(key=lambda x: x[0])
    print("widest gaps among 84+ players:")
    for d, p, t in good[:4] + good[-4:]:
        print(f"  {p.position:4} {p.archetype:16} OVR {p.ovr} -> {scheme_ovr.scheme_ovr(p, t)} "
              f"({t.abbr} {scheme_ovr.scheme_for(t, p.position)})")


def starters_by_fit(lg):
    """Starting jobs at a player's own position where a lower-OVR player starts over a higher-OVR one."""
    jobs = flips = 0
    for t in lg.teams.values():
        for pos in POS:
            n = STARTERS.get(pos, 1)
            on = [p for p in t.depth(pos) if p.position == pos][:n]
            rest = [p for p in t.depth(pos) if p.position == pos][n:]
            jobs += len(on)
            if rest:
                best_bench = max(p.ovr for p in rest)
                flips += sum(1 for p in on if p.ovr < best_bench)
    return jobs, flips


def starter_fit(lg):
    vals = []
    for t in lg.teams.values():
        for pos in POS:
            for p in [p for p in t.depth(pos) if p.position == pos][:STARTERS.get(pos, 1)]:
                vals.append(scheme_ovr.delta(p, t))
    return st.mean(vals)


def _partial(rows):
    """Correlation of production with fit once OVR is accounted for (residual on OVR)."""
    if len(rows) < 10:
        return float("nan"), len(rows)
    xs = [r[0] for r in rows]
    ys = [r[2] for r in rows]
    mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / max(1e-9, sum((x - mx) ** 2 for x in xs))
    res = [y - (my + b * (x - mx)) for x, y in zip(xs, ys)]
    return st.correlation([r[1] for r in rows], res), len(rows)


def production(lg, acc):
    for t in lg.teams.values():
        for p in t.roster:
            s = p.season_stats
            d = scheme_ovr.delta(p, t)
            if p.position == "RB" and s.get("rush_att", 0) >= 80:
                acc["RB yards/carry"].append((p.ovr, d, s["rush_yds"] / s["rush_att"]))
            if p.position in ("WR", "TE") and s.get("targets", 0) >= 40:
                acc[f"{p.position} yards/target"].append((p.ovr, d, s["rec_yds"] / s["targets"]))
            if p.position == "QB" and s.get("pass_att", 0) >= 200:
                acc["QB yards/attempt"].append((p.ovr, d, s["pass_yds"] / s["pass_att"]))


def reference(leagues):
    """{position: (average CA, {attribute: (level there, points it rises per point of CA)})} over rostered players."""
    out = {}
    for pos, (_, attrs) in scheme_ovr.REF.items():
        ps = [p for lg in leagues for t in lg.teams.values() for p in t.roster if p.position == pos]
        ca = [p.ca for p in ps]
        mid = round(st.mean(ca))
        out[pos] = (mid, {})
        for k in attrs:
            rise, zero = st.linear_regression(ca, [p.attrs.get(k, 30) for p in ps])
            out[pos][1][k] = (round(zero + rise * mid, 1), round(rise, 3))
    return out


def print_reference(ref):
    print("REF = {")
    for pos, (mid, attrs) in ref.items():
        line = f'    "{pos}": ({mid}, {{'
        pad = " " * 11
        for i, (k, v) in enumerate(attrs.items()):
            item = f'"{k}": {v}' + ("})," if i == len(attrs) - 1 else ",")
            if len(line) + len(item) > 116:
                print(line.rstrip())
                line = pad
            line += item + " "
        print(line.rstrip())
    print("}")


def fit(n):
    import copy
    leagues = []
    for seed in range(1, n + 1):
        lg = new_league(seed=700 + seed)
        for year in range(6):
            while lg.phase != "regular":
                advance(lg)
            if year in (0, 3, 5):
                leagues.append(copy.deepcopy(lg))
            while lg.phase == "regular" and year < 5:
                advance(lg)
    print_reference(reference(leagues))


def main():
    if "--fit" in sys.argv:
        rest = [a for a in sys.argv[1:] if a != "--fit"]
        fit(int(rest[0]) if rest else 4)
        return
    seasons = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    lg = new_league(seed=seed)
    gaps(lg)
    acc = {"RB yards/carry": [], "WR yards/target": [], "TE yards/target": [], "QB yards/attempt": []}
    for i in range(seasons):
        while lg.phase == "preseason":
            advance(lg)
        jobs, flips = starters_by_fit(lg)
        fit = starter_fit(lg)
        while lg.phase == "regular":
            advance(lg)
        production(lg, acc)
        print(f"season {lg.year}: starters' average fit {fit:+.2f}; {flips} of {jobs} starting jobs go to a "
              f"lower-OVR player than a natural on the bench")
        if i < seasons - 1:
            while not (lg.phase == "regular" and lg.week == 0):
                advance(lg)
    print("production per play vs fit, OVR held level (partial correlation, n):")
    for k, rows in acc.items():
        r, n = _partial(rows)
        print(f"  {k:18} {r:+.2f}  ({n})")
    gaps(lg)


if __name__ == "__main__":
    main()
