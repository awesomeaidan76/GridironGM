"""
Player and league stats against NFL history: simulates full regular seasons and sets
the league's leaderboards (the 1st, 3rd, 5th, 10th, 20th, 32nd and 50th best season in
each stat, and how many players reach 1,000 yards and so on), its league rates and how
each team's carries, targets and tackles are spread against nfl_history.py
(NFL 1999-2025, per 17 games).

    python tools/stat_history.py [seasons] [seed]

A value outside the lowest-highest NFL season of the span is marked ^ (above) or v (below).
Check several seeds: league talent landscapes vary a lot.
"""
import os
import random
import statistics as st
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
from season import advance  # noqa: E402
from worldgen import new_league  # noqa: E402
import nfl_history as nh  # noqa: E402


def _tk(s):
    return s["tkl_solo"] + s["tkl_ast"]


LEADER_VALUE = {
    "pass_yds": lambda s: s["pass_yds"], "pass_td": lambda s: s["pass_td"], "pass_int": lambda s: s["pass_int"],
    "pass_att": lambda s: s["pass_att"], "rush_yds": lambda s: s["rush_yds"], "rush_att": lambda s: s["rush_att"],
    "rush_td": lambda s: s["rush_td"], "rec": lambda s: s["rec"], "rec_yds": lambda s: s["rec_yds"],
    "rec_td": lambda s: s["rec_td"], "targets": lambda s: s["targets"],
    "scrim_yds": lambda s: s["rush_yds"] + s["rec_yds"], "tackles": _tk, "sacks": lambda s: s["sacks"],
    "def_int": lambda s: s["def_int"], "pd": lambda s: s["pd"], "ff": lambda s: s["ff"], "tfl": lambda s: s["tfl"],
    "fgm": lambda s: s["fgm"], "kr_yds": lambda s: s["kr_yds"], "pr_yds": lambda s: s["pr_yds"],
    "rb_rush_yds": lambda s: s["rush_yds"], "wr_rec_yds": lambda s: s["rec_yds"],
    "te_rec_yds": lambda s: s["rec_yds"], "rb_rec": lambda s: s["rec"],
}
LEADER_POS = {"rb_rush_yds": "RB", "wr_rec_yds": "WR", "te_rec_yds": "TE", "rb_rec": "RB"}
USAGE_VALUE = {"carries": lambda s: s["rush_att"], "targets": lambda s: s["targets"], "tackles": _tk,
               "sacks": lambda s: s["sacks"], "pd": lambda s: s["pd"]}


def _flag(v, band):
    return "^" if v > band[2] else "v" if v < band[1] else " "


def season_lines(lg):
    ps = [p for t in lg.teams.values() for p in t.roster] + list(lg.free_agents)
    return [p for p in ps if p.season_stats.get("gp")]


def leaders(ps):
    out = {}
    for k, val in LEADER_VALUE.items():
        pos = LEADER_POS.get(k)
        vals = sorted((val(p.season_stats) for p in ps if pos is None or p.position == pos), reverse=True)
        vals += [0] * 60
        ref = nh.LEADERS[k]
        out[k] = ({rk: vals[rk - 1] for rk in ref["ranks"]},
                  {t: sum(v >= t for v in vals) for t in ref["over"]})
    return out


def usage(lg, ps):
    teams = {}
    for p in ps:
        if p.team in lg.teams:
            teams.setdefault(p.team, []).append(p)
    out = {}
    for key in nh.USAGE:
        stat, n = key.rsplit("_top", 1)
        val = USAGE_VALUE[stat]
        xs = []
        for mine in teams.values():
            v = sorted((val(p.season_stats) for p in mine), reverse=True)
            if sum(v):
                xs.append(sum(v[:int(n)]) / sum(v))
        out[key] = st.mean(xs)
    return out


def league(lg):
    t = Counter()
    games = 0
    for g in lg.all_results(include_playoffs=False):
        for ab in (g.home, g.away):
            t.update(g.team_stats[ab])
            games += 1
    att, car = t["pass_att"] or 1, t["rush_att"] or 1
    return {"comp_pct": 100.0 * t["pass_cmp"] / att, "ypa": t["pass_yds"] / att, "ypc": t["rush_yds"] / car,
            "sack_rate": 100.0 * t["sacked"] / (att + t["sacked"]), "pass_att": att / games,
            "rush_att": car / games, "pass_yds": t["pass_yds"] / games, "rush_yds": t["rush_yds"] / games,
            "turnovers": t["turnovers"] / games, "fg_pct": 100.0 * t["fgm"] / max(1, t["fga"])}


def run(seasons=2, seed=5):
    random.seed(seed)
    lg = new_league(user_abbr="DAL", seed=seed)
    reps = []
    for i in range(seasons):
        while lg.phase == "preseason":
            advance(lg)
        while lg.phase == "regular":
            advance(lg)
        ps = season_lines(lg)
        reps.append((leaders(ps), usage(lg, ps), league(lg)))
        if i < seasons - 1:
            while not (lg.phase == "regular" and lg.week == 0):
                advance(lg)
    print(f"seed {seed}, {seasons} season(s): sim / NFL {nh.SPAN[0]}-{nh.SPAN[1]} mean "
          "(^ above the NFL's highest season, v below its lowest)")
    print("\nLeaderboards: value of the n-th best season, and players reaching a mark")
    for k, ref in nh.LEADERS.items():
        cells = []
        for rk, band in ref["ranks"].items():
            v = st.mean(r[0][k][0][rk] for r in reps)
            cells.append(f"#{rk} {v:.0f}/{band[0]:.0f}{_flag(v, band)}")
        for t, band in ref["over"].items():
            v = st.mean(r[0][k][1][t] for r in reps)
            cells.append(f">={t}: {v:.1f}/{band[0]:.1f}{_flag(v, band)}")
        print(f"  {k:12s} " + "  ".join(cells))
    print("\nTeam usage: share of a team's total held by its top players")
    print("  " + "  ".join(f"{k} {st.mean(r[1][k] for r in reps):.3f}/{b[0]:.3f}"
                           f"{_flag(st.mean(r[1][k] for r in reps), b)}" for k, b in nh.USAGE.items()))
    print("\nLeague rates (per team-game unless a rate)")
    print("  " + "  ".join(f"{k} {st.mean(r[2][k] for r in reps):.2f}/{nh.LEAGUE[k][0]:.2f}"
                           f"{_flag(st.mean(r[2][k] for r in reps), nh.LEAGUE[k])}" for k in reps[0][2]))
    return lg


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    run(n, seed)
