"""Home crowds, rest and travel (crowd.py): the average stadium is worth the old flat edge, crowds follow results
over years, old saves get theirs, and none of it touches the sim's own random numbers."""
import os
import pickle
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import crowd                                 # noqa: E402
from engine import simulate_game             # noqa: E402
from schedule import build_schedule          # noqa: E402
from settings import settings                # noqa: E402
from worldgen import new_league              # noqa: E402

_BASE = {}


def league():
    if not _BASE:
        _BASE["lg"] = pickle.dumps(new_league(user_abbr="DAL", seed=5))
    return pickle.loads(_BASE["lg"])


def seasons(team, *records):
    team.history = [{"year": 2020 + i, "w": w, "l": 17 - w, "t": 0} for i, w in enumerate(records)]


def test_average_stadium_is_worth_the_old_edge():
    lg = league()
    games = [(h, a) for wk in build_schedule(lg.structure, lg.year, {}) for h, a in wk] \
        if not lg.schedule else [g for wk in lg.schedule for g in wk]
    f = [crowd.venue(lg, h, a)["factor"] for h, a in games]
    assert abs(sum(f) / len(f) - 1.0) < 0.04
    assert max(f) - min(f) > 0.25                    # stadiums differ
    assert all(crowd.FACTOR_RANGE[0] <= x <= crowd.FACTOR_RANGE[1] for x in f)


def test_a_neutral_field_has_no_crowd():
    lg = league()
    a, b = list(lg.teams)[:2]
    v = crowd.venue(lg, a, b, playoff=True, neutral=True)
    assert v["factor"] == 1.0 and v["loud"] is None and v["zones"] == 0
    assert crowd.noise_flags(v, True) == crowd.noise_flags(v, False) == 1.0


def test_crowds_follow_results_over_years():
    lg = league()
    crowd.ensure(lg)
    small, famous = lg.teams["BUF"], lg.teams["SEA"]
    small.crowd = small.crowd_tradition = 35.0
    famous.crowd = famous.crowd_tradition = 80.0
    for t in lg.teams.values():
        t.fan_support = 60
        seasons(t, 8, 9, 8)
    seasons(small, 11, 12, 13)
    seasons(famous, 4, 3, 2)
    one = None
    for i in range(6):
        crowd.season_end(lg)
        if i == 0:
            one = small.crowd - 35.0
    assert 2.0 < one < 12.0                          # one good year is a start, not a transformation
    assert small.crowd > 45.0 and famous.crowd < 70.0
    assert small.crowd_tradition > 35.0 and famous.crowd_tradition < 80.0
    assert abs(small.crowd_tradition - 35.0) < small.crowd - 35.0    # the tradition moves slower


def test_old_saves_get_crowds_without_the_sims_random_numbers():
    lg = league()
    for t in lg.teams.values():
        t.__dict__.pop("crowd", None)
        t.__dict__.pop("crowd_tradition", None)
    lg.__dict__.pop("playoff_rested", None)
    state = random.getstate()
    h, a = lg.schedule[0][0] if lg.schedule else list(lg.teams)[:2]
    crowd.venue(lg, h, a, playoff=True)
    crowd.season_end(lg)
    assert random.getstate() == state
    assert all(1.0 <= t.crowd <= 99.0 for t in lg.teams.values())


def test_flags_even_out_and_follow_the_switch():
    v = {"loud": 60, "factor": 1.2, "rest": 0, "zones": 3}
    assert abs(crowd.noise_flags(v, True) + crowd.noise_flags(v, False) - 2.0) < 1e-9
    assert crowd.noise_flags(v, False) > 1.0
    settings.set("home_field_advantage", False)
    try:
        assert crowd.noise_flags(v, False) == 1.0
        assert crowd.form_shift(v, False, 10) == 0.0
    finally:
        settings.set("home_field_advantage", True)


def test_rest_and_travel_are_small():
    home = {"loud": 50, "factor": 1.0, "rest": 1, "zones": 0}
    away = dict(home, rest=-1)
    assert crowd.form_shift(home, True, 20) > crowd.form_shift(home, True, 1) > 0
    assert crowd.form_shift(home, False, 10) == 0.0
    assert crowd.form_shift(away, False, 10) > 0
    far = crowd.form_shift(dict(home, rest=0, zones=3), False, 10)
    assert -0.15 < far < 0                           # travel stays minor
    assert abs(far) < crowd.form_shift(home, True, 10)


def test_bye_weeks_count_as_rest():
    lg = league()
    if not lg.schedule:
        lg.schedule = build_schedule(lg.structure, lg.year, {})
    found = False
    for w in range(1, len(lg.schedule)):
        off = set(lg.teams) - {a for g in lg.schedule[w - 1] for a in g}
        lg.week = w
        assert all(crowd.rested(lg, a) == (a in off) for a in lg.teams)
        found = found or bool(off)
    assert found
    lg.playoff_rested = ["BUF"]
    assert crowd.rested(lg, "BUF", playoff=True) and not crowd.rested(lg, "DAL", playoff=True)


def test_a_game_remembers_its_crowd():
    lg = league()
    a, b = lg.teams["SEA"], lg.teams["DAL"]
    res = simulate_game(a, b, week=1, season=lg.year, venue=crowd.venue(lg, "SEA", "DAL"))
    assert res.venue["label"] == crowd.label(res.venue["loud"])
    assert simulate_game(a, b, week=1, season=lg.year).venue is None
