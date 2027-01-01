"""
Rebuild nfl_history.py, the NFL reference figures the sim is checked against, from
nflverse's regular-season player stats (one CSV per season):

    https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_reg_<year>.csv

    python tools/nfl_history_build.py <folder with the CSVs> [first year] [last year]

Counting stats are scaled to a 17-game season (x17/16 before 2021). A season whose
source has no data for a stat (targets 2003-2008, tackles for loss before 2012) is left
out of that stat. The output is plain data only.
"""
import csv
import os
import statistics as st
import sys

RANKS = (1, 3, 5, 10, 20, 32, 50)


def f(r, k):
    return float(r.get(k) or 0)


def tackles(r):
    return f(r, "def_tackles_solo") + f(r, "def_tackle_assists")


# leaderboard stats: key -> (value of one player-season, position filter or None, thresholds)
LEADER_STATS = {
    "pass_yds": (lambda r: f(r, "passing_yards"), None, (4000, 5000)),
    "pass_td": (lambda r: f(r, "passing_tds"), None, (30, 40)),
    "pass_int": (lambda r: f(r, "passing_interceptions"), None, ()),
    "pass_att": (lambda r: f(r, "attempts"), None, ()),
    "rush_yds": (lambda r: f(r, "rushing_yards"), None, (1000, 1500)),
    "rush_att": (lambda r: f(r, "carries"), None, (300,)),
    "rush_td": (lambda r: f(r, "rushing_tds"), None, (10, 15)),
    "rec": (lambda r: f(r, "receptions"), None, (100,)),
    "rec_yds": (lambda r: f(r, "receiving_yards"), None, (1000, 1500)),
    "rec_td": (lambda r: f(r, "receiving_tds"), None, (10,)),
    "targets": (lambda r: f(r, "targets"), None, (150,)),
    "scrim_yds": (lambda r: f(r, "rushing_yards") + f(r, "receiving_yards"), None, (1500, 2000)),
    "tackles": (tackles, None, (100, 150)),
    "sacks": (lambda r: f(r, "def_sacks"), None, (10, 15)),
    "def_int": (lambda r: f(r, "def_interceptions"), None, (5, 8)),
    "pd": (lambda r: f(r, "def_pass_defended"), None, (15,)),
    "ff": (lambda r: f(r, "def_fumbles_forced"), None, ()),
    "tfl": (lambda r: f(r, "def_tackles_for_loss"), None, (15,)),
    "fgm": (lambda r: f(r, "fg_made"), None, ()),
    "kr_yds": (lambda r: f(r, "kickoff_return_yards"), None, ()),
    "pr_yds": (lambda r: f(r, "punt_return_yards"), None, ()),
    "rb_rush_yds": (lambda r: f(r, "rushing_yards"), "RB", (1000, 1500)),
    "wr_rec_yds": (lambda r: f(r, "receiving_yards"), "WR", (1000, 1500)),
    "te_rec_yds": (lambda r: f(r, "receiving_yards"), "TE", (1000,)),
    "rb_rec": (lambda r: f(r, "receptions"), "RB", ()),
}
MISSING = ("targets", "tfl")            # stats some seasons of the source did not record


def season_rows(folder, year):
    with open(os.path.join(folder, f"stats_player_reg_{year}.csv"), newline="") as fh:
        return list(csv.DictReader(fh))


def league_rates(rows, games):
    s = lambda k: sum(f(r, k) for r in rows)
    att, cmp_, sacks = s("attempts"), s("completions"), s("sacks_suffered")
    car = s("carries")
    fga, xpa, pts = s("fg_att"), s("pat_att"), s("pt_att")
    return {
        "comp_pct": 100.0 * cmp_ / att,
        "ypa": s("passing_yards") / att,
        "ypc": s("rushing_yards") / car,
        "sack_rate": 100.0 * sacks / (att + sacks),
        "int_rate": 100.0 * s("passing_interceptions") / att,
        "pass_att": att / games,
        "rush_att": car / games,
        "pass_yds": s("passing_yards") / games,
        "rush_yds": s("rushing_yards") / games,
        "pass_td": s("passing_tds") / games,
        "rush_td": s("rushing_tds") / games,
        "turnovers": (s("passing_interceptions") + s("fumbles_lost_total")) / games,
        "fg_pct": 100.0 * s("fg_made") / fga if fga else 0.0,
        "xp_pct": 100.0 * s("pat_made") / xpa if xpa else 0.0,
        "punt_avg": s("pt_yards") / pts if pts else 0.0,
        "tackles": (s("def_tackles_solo") + s("def_tackle_assists")) / games,
        "sacks": s("def_sacks") / games,
        "pd": s("def_pass_defended") / games,
    }


# within-team concentration: share of a team's total held by its top n players
USAGE_STATS = {
    "carries": (lambda r: f(r, "carries"), (1, 2, 3)),
    "targets": (lambda r: f(r, "targets"), (1, 3, 5)),
    "tackles": (tackles, (1, 3, 6)),
    "sacks": (lambda r: f(r, "def_sacks"), (1, 3)),
    "pd": (lambda r: f(r, "def_pass_defended"), (1, 3)),
}


def usage(rows, skip=()):
    teams = {}
    for r in rows:
        teams.setdefault(r["recent_team"], []).append(r)
    out = {}
    for k, (val, tops) in USAGE_STATS.items():
        if k in skip:
            continue
        for n in tops:
            xs = []
            for ps in teams.values():
                v = sorted((val(r) for r in ps), reverse=True)
                tot = sum(v)
                if tot > 0:
                    xs.append(sum(v[:n]) / tot)
            if xs:
                out[f"{k}_top{n}"] = st.mean(xs)
    return out


def build(folder, first, last):
    use = {}
    leaders = {k: {"ranks": [[] for _ in RANKS], "over": {t: [] for t in v[2]}} for k, v in LEADER_STATS.items()}
    league = {}
    for year in range(first, last + 1):
        rows = season_rows(folder, year)
        scale = 17.0 / 16.0 if year < 2021 else 1.0
        games = 32 * (17 if year >= 2021 else 16)
        skip = set()
        for k, (val, pos, ths) in LEADER_STATS.items():
            vals = sorted((val(r) * scale for r in rows if pos is None or r["position"] == pos), reverse=True)
            vals += [0.0] * (max(RANKS) - len(vals))
            if k in MISSING and vals[19] == 0:
                skip.add(k)
                continue                        # the source did not record this stat that season
            for i, rk in enumerate(RANKS):
                leaders[k]["ranks"][i].append(vals[rk - 1])
            for t in ths:
                leaders[k]["over"][t].append(sum(v >= t for v in vals))
        for k, v in league_rates(rows, games).items():
            league.setdefault(k, []).append(v)
        for k, v in usage(rows, skip).items():
            use.setdefault(k, []).append(v)

    def band(xs, nd):
        return (round(st.mean(xs), nd), round(min(xs), nd), round(max(xs), nd))
    out_leaders = {}
    for k, d in leaders.items():
        out_leaders[k] = {
            "ranks": {rk: band(d["ranks"][i], 0) for i, rk in enumerate(RANKS)},
            "over": {t: band(v, 1) for t, v in d["over"].items()},
        }
    out_league = {k: band(v, 2) for k, v in league.items()}
    out_use = {k: band(v, 3) for k, v in use.items()}
    return out_leaders, out_league, out_use


def write(path, first, last, leaders, league, use):
    lines = [
        '"""',
        "nfl_history.py - NFL reference figures for the stat checks (plain data, no logic).",
        "",
        f"Built by tools/nfl_history_build.py from nflverse regular-season player stats,",
        f"{first}-{last}. Every figure is (mean over the seasons, lowest season, highest season).",
        "Counting stats are per 17-game season (x17/16 before 2021).",
        "",
        "LEADERS[stat]['ranks'][n]: the n-th best player-season in the league that year",
        "LEADERS[stat]['over'][t]:  how many players reached t that year",
        "LEAGUE[stat]: league rates (per team-game unless a percentage or an average)",
        "USAGE['<stat>_top<n>']: share of a team's season total held by its top n players",
        '"""',
        "",
        f"SPAN = ({first}, {last})",
        "",
        "LEADERS = {",
    ]
    for k, d in leaders.items():
        lines.append(f'    "{k}": {{')
        lines.append('        "ranks": {' + ", ".join(f"{rk}: {v}" for rk, v in d["ranks"].items()) + "},")
        lines.append('        "over": {' + ", ".join(f"{t}: {v}" for t, v in d["over"].items()) + "},")
        lines.append("    },")
    lines.append("}")
    lines.append("")
    lines.append("LEAGUE = {")
    for k, v in league.items():
        lines.append(f'    "{k}": {v},')
    lines.append("}")
    lines.append("")
    lines.append("USAGE = {")
    for k, v in use.items():
        lines.append(f'    "{k}": {v},')
    lines.append("}")
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    folder = sys.argv[1]
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 1999
    last = int(sys.argv[3]) if len(sys.argv) > 3 else 2025
    leaders, league, use = build(folder, first, last)
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "game", "league", "nfl_history.py")
    write(out, first, last, leaders, league, use)
    print("wrote", out)
