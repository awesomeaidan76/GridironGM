"""Season wear, the rookie wall and clubs that rest their starters in the last game (legs.py)."""
import copy
import os
import pickle
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import front_office as fo                    # noqa: E402
import inbox                                 # noqa: E402
import legs                                  # noqa: E402
import season                                # noqa: E402
from player import Player                    # noqa: E402
from worldgen import new_league              # noqa: E402

_BASE = {}


def league(last=False):
    """A new league in week 1, or the same league before its last week."""
    if "new" not in _BASE:
        lg = new_league(user_abbr="DAL", seed=5)
        while lg.phase != "regular":
            season.advance(lg)
        _BASE["new"] = pickle.dumps(lg)
    if last and "last" not in _BASE:
        lg = pickle.loads(_BASE["new"])
        while not legs.last_week(lg):
            season.advance(lg)
        _BASE["last"] = pickle.dumps(lg)
    return pickle.loads(_BASE["last" if last else "new"])


def settle(lg, abbr):
    """Make a club its conference's runaway first seed."""
    rec = lg.standings[abbr]
    rec.w, rec.l = 16, 0
    for a, r in lg.standings.items():
        if a != abbr and lg.division_of(a)[0] == lg.division_of(abbr)[0]:
            r.w = min(r.w, 13)


def test_nothing_early_and_zero_on_average_late():
    lg = league()
    for t in lg.teams.values():
        for p in t.roster:
            p.miles = random.uniform(0, 6)
    legs.weekly(lg)
    assert all(p.legs == 0 for t in lg.teams.values() for p in t.roster)
    lg = league(last=True)
    legs.weekly(lg)
    v = [p.legs for t in lg.teams.values() for p in t.roster if p.season_stats.get("gs", 0) >= 11]
    assert abs(sum(v) / len(v)) < 0.12
    assert min(v) < legs.TIRED and min(v) >= legs.WORST and max(v) <= legs.BEST


def test_body_age_and_conditioning():
    p = copy.copy(league().teams["DAL"].starters()["LB"][0])
    p.years_pro, p.cond, p.age = 4, legs.FIT, 24
    assert abs(legs.body(p) - 1.0) < 1e-6
    p.cond = 35
    vet = legs.body(p)
    p.years_pro = 0
    assert legs.body(p) > vet > 1.0               # a rookie's conditioning counts double
    p.cond = 80
    assert legs.body(p) < 1.0                     # a fit one has no wall
    p.years_pro, p.cond, p.age = 12, legs.FIT, 37
    assert legs.body(p) > 1.05


def test_offseason_and_old_saves():
    p = Player.__new__(Player)
    assert p.miles == p.legs == 0 and not p.rested
    p.miles, p.legs = 14.0, -0.6
    legs.offseason(p)
    assert p.miles == p.legs == 0


def test_outlook_changes_nothing():
    lg = league(last=True)
    before = pickle.dumps(lg.standings)
    keep, state = lg.standings, random.getstate()
    out = legs.outlook(lg)
    assert lg.standings is keep and pickle.dumps(lg.standings) == before and random.getstate() == state
    assert set(out) == set(lg.teams) and all(out.values())
    settle(lg, "DAL")
    assert legs.outlook(lg)["DAL"] == {1}


def test_settled():
    lg = league()
    assert legs.settled(lg, {3}) == "seed"
    assert legs.settled(lg, {0}) == "" and legs.settled(lg, {0, 7}) == ""
    assert legs.settled(lg, {1, 2}) == ""         # the bye is at stake
    assert legs.settled(lg, {2, 3}) == "bracket"
    assert legs.settled(lg, {4, 5}) == ""         # a home game is


def test_user_is_asked_and_answers():
    lg = league(last=True)
    settle(lg, "DAL")
    item = next(i for i in inbox.action_items(lg) if i["kind"] == "rest")
    lg2 = pickle.loads(pickle.dumps(lg))
    fo.game_week_prep(lg2, list(lg2.teams))
    assert not lg2.teams["DAL"].resting           # no answer: they play
    fo.end_gameday(lg2, list(lg2.teams))
    assert inbox.act(lg, item, "rest_yes")[0]
    team = lg.user_team
    men = {p.id for p in legs.question(lg)[2]}
    week = lg.week
    morale = {p.id: p.morale for p in team.roster}
    season.advance(lg)
    res = next(g for g in lg.results[week] if "DAL" in (g.home, g.away))
    assert not men & set(res.starters)
    snaps = [res.player_stats.get(i, {}).get("off_snaps", 0) + res.player_stats.get(i, {}).get("def_snaps", 0)
             for i in men]
    assert sum(snaps) / len(snaps) < 25
    assert not team.resting and not any(p.rested or p.inactive for p in team.roster)
    # sitting by plan is no lost job: nobody's morale collapses
    assert all(p.morale >= morale[p.id] - 8 for p in team.roster if p.id in men)


def test_only_men_with_backups_sit():
    lg = league(last=True)
    for t in lg.teams.values():
        men = {p.id for p in legs.rest_list(lg, t)}
        for group in legs.GROUPS:
            ready = [p for pos in group for p in t.depth(pos) if p.position == pos]
            assert len([p for p in ready if p.id not in men]) >= sum(legs.REGULARS[pos] for pos in group) \
                or not any(p.id in men for p in ready)


def test_protective_coach_rests_more():
    lg = league(last=True)
    t = lg.teams["DAL"]
    men = legs.rest_list(lg, t)
    t.coach.protect = 0.2
    low = legs.chance(t, "seed", men)
    t.coach.protect = 0.8
    assert legs.chance(t, "seed", men) > low > 0
    assert legs.chance(t, "bracket", men) < legs.chance(t, "seed", men)
