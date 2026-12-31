"""Running totals of the match view, read from the play-by-play text (live_stats.py)."""
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import live_stats

PLAYS = [
    ("Q1", "15:00", "ABC", "", "K. One kicks off. T. Two returns to the ABC 25.", "note"),
    ("Q1", "14:55", "ABC", "1st & 10 at ABC 25", "R. Back rush inside zone left for 6 yards", "play"),
    ("Q1", "14:20", "ABC", "2nd & 4 at ABC 31", "Q. Back SACKED by D. End for -5", "play"),
    ("Q1", "13:40", "ABC", "3rd & 9 at ABC 26", "Q. Back pass left to W. Out for 12 yards", "play"),
    ("Q1", "13:00", "ABC", "1st & 10 at ABC 38", "Q. Back pass deep to W. Out for 30 yards — PENALTY: Holding, "
                                                 "ABC (G. Uard), 10 yards", "play"),
    ("Q1", "12:50", "ABC", "1st & 20 at ABC 28", "Q. Back pass middle to W. Out INTERCEPTED by S. Afe", "play"),
]


def totals(plays):
    res = SimpleNamespace(home="ABC", away="XYZ", plays=plays)
    t = live_stats.start("ABC", "XYZ")
    for j in range(len(plays)):
        live_stats.add(t, res, j)
    return t


def test_totals_leave_out_plays_a_penalty_wiped_out():
    t = totals(PLAYS)["ABC"]
    assert t == {"rush": 6, "pass": 7, "plays": 4, "turnovers": 1, "penalties": 1, "third": 1, "third_made": 1}, t


def test_yards_shown_beside_a_play():
    assert [live_stats.gain(p[4]) for p in PLAYS] == [None, 6, -5, 12, None, None]


def test_key_plays():
    assert [live_stats.is_key(p) for p in PLAYS] == [False, False, True, True, False, True]


def test_box_score_at_any_play():
    """A watched game's running box score adds up to the official one, and each play counts on its own line."""
    import random
    import engine
    from worldgen import new_league
    lg = new_league(user_abbr="NOL", seed=4)
    teams = list(lg.teams.values())
    random.seed(3)
    res = engine.simulate_game(teams[0], teams[1], rules=lg.rules, diagrams=True)
    players, clubs = live_stats.box_at(res, len(res.plays) + 1)
    for pid, line in res.player_stats.items():
        assert all(line[k] == players.get(pid, {}).get(k, 0) for k in live_stats.TAPE_PLAYER), pid
    for club in (res.home, res.away):
        assert all(res.team_stats[club][k] == clubs[club][k]
                   for k in live_stats.TAPE_TEAM | {"total_yds", "rz_td"}), club
    runs = 0
    for j, (_q, _c, club, _sit, text, kind) in enumerate(res.plays):
        if kind == "play" and " rush " in text and "PENALTY" not in text and "kneels" not in text:
            runs += 1
            before, after = live_stats.box_at(res, j)[1][club], live_stats.box_at(res, j + 1)[1][club]
            assert after["rush_att"] == before["rush_att"] + 1, text
    assert runs > 20
    kickoff = live_stats.box_at(res, 0)
    assert kickoff[0] == {} and not any(kickoff[1][res.home].values())
    cpu = engine.simulate_game(teams[2], teams[3], rules=lg.rules)
    assert not live_stats.has_tape(cpu)          # only watched games carry it
