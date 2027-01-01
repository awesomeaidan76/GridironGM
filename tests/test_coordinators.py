"""
Coordinators with systems of their own: who runs a side, and what a change of coordinator or head coach does.

    python -m pytest tests/test_coordinators.py
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import coaching                                                 # noqa: E402
import coordinators as co                                       # noqa: E402
import identity                                                 # noqa: E402
import season                                                   # noqa: E402
import staff                                                    # noqa: E402
from coach import DEFENSIVE_SCHEMES, OFFENSIVE_SCHEMES, generate_coach      # noqa: E402
from worldgen import new_league                                 # noqa: E402


def _league(user="NOL", seed=5):
    random.seed(seed)
    lg = new_league(user_abbr=user, seed=seed)
    lg.phase = "season_end"
    return lg


def _hand_over(lg, team, side, own):
    """Make the head coach leave a side to a coordinator who runs what the club plays; he would run `own`."""
    c = team.coach
    co.release(c)
    c.hands = {**co.hands(c), side: True}
    m = team.staff[co.ROLE[side]]
    m.scheme, m.habits = co.running(c, side), co._habits_of(c, side)
    c.own = {side: (own, co.make_habits(side, own, random.Random(1)))}
    team.installed = {**(team.installed or {}), side: m.name}
    return c


def _man(role, scheme):
    m = staff.StaffMember(role, 14)
    m.scheme, m.habits = scheme, co.make_habits(co.SIDE[role], scheme, random.Random(2))
    return m


def test_every_coordinator_has_a_system_and_clubs_play_as_before():
    lg = _league()
    for t in lg.teams.values():
        assert t.staff["OC"].scheme in OFFENSIVE_SCHEMES and t.staff["DC"].scheme in DEFENSIVE_SCHEMES
        assert t.staff["QBC"].scheme is None
    before = {a: (t.coach.off_scheme, t.coach.def_scheme, dict(t.coach.tendencies)) for a, t in lg.teams.items()}
    # an old save: nobody has a system yet
    for m in [m for t in lg.teams.values() for m in t.staff.values()] + lg.staff_pool:
        m.scheme = m.habits = None
    for t in lg.teams.values():
        t.installed = t.coach.own = t.coach.hands = None
    lg.staff_pool = [m for m in lg.staff_pool if m.role != "OC"][:30]
    state = random.getstate()
    for t in lg.teams.values():
        co.hands(t.coach)
    assert random.getstate() == state
    staff.ensure_league(lg)
    co.sync(lg)
    assert before == {a: (t.coach.off_scheme, t.coach.def_scheme, dict(t.coach.tendencies))
                      for a, t in lg.teams.items()}
    differ = sum(co.own_system(t.coach, s) != co.running(t.coach, s) for t in lg.teams.values() for s in co.ROLE)
    assert 4 <= differ <= 40


def test_a_new_coordinator_brings_his_system_only_to_a_side_he_runs():
    lg = _league()
    team = lg.user_team
    c = _hand_over(lg, team, "off", "Wing-T")
    new = _man("OC", "Air Raid" if c.off_scheme != "Air Raid" else "Power Run")
    lg.staff_pool.append(new)
    assert new.scheme in co.effect_text(lg, team, new)
    staff.hire_staff(lg, team, new)
    assert c.off_scheme == new.scheme and c.tendencies["pass_lean"] == new.habits["pass_lean"]
    assert co.own_system(c, "off") == "Wing-T"
    # the side he runs himself does not follow the coordinator
    c.hands["def"] = False
    c.own.pop("def", None)
    was = c.def_scheme
    staff.hire_staff(lg, team, _man("DC", next(s for s in DEFENSIVE_SCHEMES if s != was)))
    assert c.def_scheme == was


def test_a_coordinator_hired_in_season_waits_for_the_next_one():
    lg = _league()
    team = lg.user_team
    c = _hand_over(lg, team, "def", "Tampa 2")
    was = c.def_scheme
    new = _man("DC", next(s for s in DEFENSIVE_SCHEMES if s != was))
    lg.phase = "regular"
    staff.hire_staff(lg, team, new)
    assert c.def_scheme == was
    lg.phase = "preseason"
    co.sync(lg)
    assert c.def_scheme == new.scheme


def test_a_fired_coach_leaves_with_his_own_systems():
    lg = _league()
    lg.phase, lg.week = "regular", 6
    team = next(t for t in lg.teams.values() if t.abbr != lg.user_abbr)
    own = "Tampa 2"
    old = _hand_over(lg, team, "def", own)
    played = team.coach.def_scheme
    old.age = 50
    habits = dict(old.tendencies)
    coaching.fire_midseason(lg, team)
    assert old in lg.coach_pool and old.def_scheme == own and not old.own
    assert team.coach.def_scheme == played and team.coach.tendencies == habits      # the interim changes nothing
    assert co.runner(team, "def") is None


def test_new_head_coach_and_promotion():
    lg = _league()
    team = lg.user_team
    keep = dict(team.staff)
    c = generate_coach(12)
    c.off_scheme, c.def_scheme = "Flexbone", "46 Blitz"
    c.set_tendencies()
    c.hands = {"off": True, "def": False}
    team.staff["OC"] = keep["OC"] = _man("OC", "Air Raid")
    coaching.note_departure(lg, team, team.coach)
    team.coach = c
    coaching.new_coach(lg, team, hired_by="user")
    assert team.staff == keep                                    # your staff is yours to change
    assert (c.off_scheme, c.def_scheme) == ("Air Raid", "46 Blitz")
    co.release(c)
    assert c.off_scheme == "Flexbone"
    pc = generate_coach(12)
    co.promoted(pc, team.staff["OC"])
    assert pc.off_scheme == "Air Raid" and co.hands(pc)["off"] is False


def test_changing_system_on_a_coordinators_side_changes_the_man():
    lg = _league()
    team = lg.user_team
    c = _hand_over(lg, team, "off", "Pro Style")
    old = team.staff["OC"]
    new = next(s for s in OFFENSIVE_SCHEMES if s != c.off_scheme)
    identity.make_change(lg, team, "off", new, "after a losing season")
    assert team.staff["OC"] is not old and team.staff["OC"].scheme == new == c.off_scheme
    assert old in lg.staff_pool
    co.sync(lg)
    assert c.off_scheme == new


def test_cpu_hires_settle_every_side():
    lg = _league()
    lg.phase = "regular"
    for t in list(lg.teams.values())[:12]:
        if t.abbr == lg.user_abbr:
            continue
        coaching.note_departure(lg, t, t.coach)
        c = season.hire_coach(lg, t)
        for side in co.ROLE:
            m = co.runner(t, side)
            if m is not None:
                assert m.scheme == co.running(c, side) and m not in lg.staff_pool
