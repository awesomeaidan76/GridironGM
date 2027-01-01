"""
cap_probe.py — the league's contract rules and money over several seasons.

Per season: the cap, franchise and transition tags, restricted free agents and their offer sheets,
fifth-year options, how much talent reaches free agency, payrolls against the cap, rollover and
league revenue. Compare against the NFL (about 5-8 franchise tags a year, 0-1 transition tags,
1-2 offer sheets, 50-60% of first-round picks get their option, cap +6-7% a year on average).

    python tools/cap_probe.py [seasons] [seed]
    python tools/cap_probe.py --caps [seasons]      # the cap alone over many seasons (seconds)
"""
import os
import statistics as st
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

from season import advance           # noqa: E402
from worldgen import new_league      # noqa: E402


def _count(lg, year, *words):
    return sum(1 for t in lg.transactions if t[0] == year and all(w in t[2] for w in words))


def _money(lg):
    b = getattr(lg, "revenue", None)
    if not b or not b["history"]:
        return {"rev": 0, "interest": 0, "rich": 0}
    inc = [t.income["total"] for t in lg.teams.values()]
    return {"rev": b["history"][-1]["total"] / 1e9, "interest": b["interest"], "rich": max(inc) / min(inc)}


def caps_only(seasons=100, seed=3):
    """The cap by itself over a century, with an average season on the field (no games are played)."""
    import revenue
    lg = new_league(user_abbr="DAL", seed=seed)
    caps = [lg.salary_cap]
    for _ in range(seasons):
        lg.year += 1
        caps.append(revenue.set_cap(lg))
    g = sorted(b / a - 1 for a, b in zip(caps, caps[1:]))
    print(f"seed {seed}: average {(caps[-1] / caps[0]) ** (1 / seasons) - 1:.1%} a year, lowest {g[0]:.1%}, "
          f"middle {g[len(g) // 2]:.1%}, highest {g[-1]:.1%}, falls {sum(x < 0 for x in g)}, jumps over 10% {sum(x > .1 for x in g)}")


def run(seasons=8, seed=3):
    lg = new_league(user_abbr="DAL", seed=seed)
    t0 = time.time()
    rows = []
    for _ in range(seasons):
        start = lg.year
        fa_top = None
        while True:
            ph = lg.phase
            advance(lg)
            if ph == "resign" and lg.phase == "free_agency" and fa_top is None:
                pool = [p for p in lg.free_agents]
                fa_top = (sum(1 for p in pool if p.grade >= 80), sum(1 for p in pool if p.grade >= 85))
            if lg.phase == "regular" and lg.week == 0:
                break
        cap = lg.salary_cap
        pays = [t.payroll / t.cap_limit(cap) if hasattr(t, "cap_limit") else t.payroll / cap
                for t in lg.teams.values() if t.abbr != lg.user_abbr]      # nobody runs the user's club here
        carry = [getattr(t, "cap_carry", 0) for t in lg.teams.values()]
        row = dict(year=lg.year, cap=cap / 1e6,
                   ftag=_count(lg, start, "franchise tag"), ttag=_count(lg, start, "transition tag"),
                   rfa=_count(lg, start, "tendered"), sheets=_count(lg, start, "to an offer sheet"),
                   opt=_count(lg, start, "picked up the fifth"), declined=_count(lg, start, "declined the fifth"),
                   lost=_count(lg, start, "declined to match"),
                   fa80=fa_top[0] if fa_top else 0, fa85=fa_top[1] if fa_top else 0,
                   pay=st.mean(pays), pmin=min(pays), pmax=max(pays), carry=st.mean(carry) / 1e6,
                   restr=_count(lg, start, "restructured"), dead=st.mean(t.dead_cap for t in lg.teams.values()) / cap,
                   **_money(lg))
        rows.append(row)
        print(f"{row['year']} cap {row['cap']:.1f}m  ftag {row['ftag']} ttag {row['ttag']} rfa {row['rfa']} "
              f"sheets {row['sheets']} (left {row['lost']}) opt {row['opt']}/{row['opt'] + row['declined']}  FA 80+ {row['fa80']} "
              f"85+ {row['fa85']}  payroll {row['pay']:.0%} ({row['pmin']:.0%}-{row['pmax']:.0%}) "
              f"carry {row['carry']:.1f}m restructures {row['restr']} dead {row['dead']:.1%} rev {row['rev']:.1f}bn "
              f"interest {row['interest']:.2f} rich {row['rich']:.2f}", flush=True)
    caps = [r["cap"] for r in rows]
    growth = [(b / a - 1) for a, b in zip(caps, caps[1:])]
    print(f"\nmeans: ftag {st.mean(r['ftag'] for r in rows):.1f} ttag {st.mean(r['ttag'] for r in rows):.1f} "
          f"rfa {st.mean(r['rfa'] for r in rows):.1f} sheets {st.mean(r['sheets'] for r in rows):.1f} "
          f"FA 80+ {st.mean(r['fa80'] for r in rows):.1f} 85+ {st.mean(r['fa85'] for r in rows):.1f} "
          f"payroll {st.mean(r['pay'] for r in rows):.1%} "
          f"cap growth {st.mean(growth) if growth else 0:.1%} (sd {st.pstdev(growth) if growth else 0:.1%})  "
          f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    if "--caps" in sys.argv:
        for s in range(1, 9):
            caps_only(int(sys.argv[2]) if len(sys.argv) > 2 else 100, s)
        sys.exit()
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 8, int(sys.argv[2]) if len(sys.argv) > 2 else 3)
