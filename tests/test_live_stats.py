"""Running totals of the match view, read from the play-by-play text (live_stats.py)."""
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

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


def test_a_fumble_returned_for_a_touchdown_is_a_turnover_not_a_conversion():
    res = SimpleNamespace(home="BUF", away="NOL", plays=[
        (2, "5:00", "BUF", "3rd & 3 at NOL 42",
         "L. Graves rush up the middle for 2 yards — FUMBLE recovered by K. Moss and returned for a TOUCHDOWN", "play")])
    live = live_stats.start("BUF", "NOL")
    live_stats.add(live, res, 0)
    assert (live["BUF"]["third"], live["BUF"]["third_made"], live["BUF"]["turnovers"]) == (1, 0, 1)


def test_a_touchdown_on_third_or_fourth_down_is_a_conversion():
    """The official box score counts every one, and the match view's running count agrees with it."""
    import random
    import engine
    from worldgen import new_league
    lg = new_league(user_abbr="NOL", seed=4)
    teams = list(lg.teams.values())
    random.seed(5)
    scores = {"3rd": 0, "4th": 0}
    for k in range(40):
        res = engine.simulate_game(teams[k % 32], teams[(k + 7) % 32], rules=lg.rules)
        live = live_stats.start(res.home, res.away)
        for j in range(len(res.plays)):
            live_stats.add(live, res, j)
        for club in (res.home, res.away):
            box, made = res.team_stats[club], {"3rd": 0, "4th": 0}
            for _q, _c, side, sit, text, kind in res.plays:
                if kind == "play" and side == club and sit[:3] in made and "TOUCHDOWN" in text and "PENALTY" not in text:
                    made[sit[:3]] += 1
            assert box["third_conv"] >= made["3rd"] and box["fourth_conv"] >= made["4th"], (club, made)
            assert box["third_conv"] <= box["third_att"] and box["fourth_conv"] <= box["fourth_att"]
            assert live[club]["third_made"] == box["third_conv"], (club, live[club], box["third_conv"])
            for d in scores:
                scores[d] += made[d]
    assert scores["3rd"] > 10 and scores["4th"] > 0, scores


def test_last_play_laterals_count():
    """The desperation play at the end of a game has words of its own."""
    from types import SimpleNamespace
    res = SimpleNamespace(plays=[
        (4, 0, "BUF", "3rd & 3 at BUF 29", "Lateral after lateral... M. Hopkins is finally dragged down after 6 yards", "play"),
        (4, 0, "BUF", "3rd & 9 at BUF 40", "Laterals! J. Poe breaks free on a multi-lateral play \u2014 60 yards, TOUCHDOWN", "play")])
    t = live_stats.start("BUF", "MIA")
    live_stats.add(t, res, 0)
    assert (t["BUF"]["rush"], t["BUF"]["pass"], t["BUF"]["third_made"], t["BUF"]["plays"]) == (6, 0, 1, 1)
    live_stats.add(t, res, 1)
    assert (t["BUF"]["rush"], t["BUF"]["pass"], t["BUF"]["third_made"], t["BUF"]["plays"]) == (6, 60, 2, 2)


def test_sack_fumbles_kneels_and_extra_points():
    """A sack keeps its yards when the ball comes out, a kneel is no third-down try, every extra point has a line."""
    import random
    import engine
    from worldgen import new_league
    lg = new_league(user_abbr="NOL", seed=4)
    teams = list(lg.teams.values())
    random.seed(9)
    fumbled = made = 0
    for k in range(30):
        res = engine.simulate_game(teams[k % 32], teams[(k + 7) % 32], rules=lg.rules)
        live = live_stats.start(res.home, res.away)
        for j, (_q, _c, _club, _sit, text, _kind) in enumerate(res.plays):
            live_stats.add(live, res, j)
            if "SACKED" in text and ("fumbled" in text or "FUMBLE" in text):
                fumbled += 1
                assert live_stats.gain(text) < 1, text
        made += sum("extra point is GOOD" in p[4] for p in res.plays)
        made -= sum(line["xpm"] for line in res.player_stats.values())
        official = live_stats.final(res)
        for club, totals in live.items():
            assert all(totals[key] == official[club][key] for key in ("pass", "third", "third_made")), (k, club)
    assert fumbled and made == 0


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
    live = live_stats.start(res.home, res.away)
    for j in range(len(res.plays)):             # the totals under the score and the box score never disagree
        live_stats.add(live, res, j)
        box = live_stats.box_at(res, j + 1)[1]
        for club in box:
            assert (live[club]["third"], live[club]["third_made"]) == (box[club]["third_att"], box[club]["third_conv"]), j
            assert live[club]["pass"] == box[club]["pass_yds"] - box[club]["sack_yds"], res.plays[j]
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
