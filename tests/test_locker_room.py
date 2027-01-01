"""
Locker rooms (locker_room.py): chemistry and what moves it, captains, friction, events (lost jobs, players-only
meetings, departures, incidents), partnerships, what the room changes, CPU responses and old saves.

    python -m pytest tests/test_locker_room.py     (or: python tests/test_locker_room.py)
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import locker_room as lr                         # noqa: E402
from player import Player                        # noqa: E402
from season import advance                       # noqa: E402
from team import Team                            # noqa: E402
from worldgen import new_league                  # noqa: E402

_LG = None


def league():
    global _LG
    if _LG is None:
        _LG = new_league(seed=57)
        for _ in range(3):
            advance(_LG)                             # three weeks of games
    return _LG


def team():
    return next(iter(league().teams.values()))


def test_old_saves_have_defaults():
    assert Team.chemistry is None and Team.captains is None and Team.room_log is None
    assert Team.room_shock == 0.0 and Team.room_form == 0.0 and Team.room_quit is False
    assert Team.rapport_seeded is False and Team.user_captains is False
    assert Player.rapport is None and Player.wants_out is None and Player.mood_carry == 0.0


def test_old_save_upgrade():
    lg = league()
    t = team()
    saved = (t.chemistry, t.captains, t.rapport_seeded)
    try:
        for k in ("chemistry", "captains", "rapport_seeded"):
            t.__dict__.pop(k, None)               # as a save from before this system would load
        lr.ensure(lg)
        assert t.chemistry is not None and 5 <= t.chemistry <= 97
        assert len(t.captains) == 5 and t.rapport_seeded
    finally:
        t.chemistry, t.captains, t.rapport_seeded = saved


def test_every_club_has_a_room_and_captains():
    lg = league()
    for t in lg.teams.values():
        assert 5 <= t.chemistry <= 97
        assert 4 <= len(t.captains) <= lr.MAX_CAPTAINS
        starters = t.starter_ids()
        units = [lr.captain_unit(next(p for p in t.roster if p.id == i), starters)
                 for i in t.captains if any(p.id == i for p in t.roster)]
        assert units.count("offense") <= 4 and units.count("defense") <= 4   # starters change during a season
        assert "offense" in units or "defense" in units
    chems = [t.chemistry for t in lg.teams.values()]
    assert max(chems) - min(chems) > 8               # rooms differ


def test_friction_needs_a_short_fuse():
    p = Player("Calm Guy", "WR", 26)
    p.hidden = {"temperament": 70, "ambition": 90}
    p.morale = 20
    assert lr.friction(p) == 0
    p.hidden["temperament"] = 15
    hot = lr.friction(p)
    p.morale = 80
    assert 0 < lr.friction(p) < hot                  # happy, he is less trouble
    p.reputation = 90
    assert lr.friction(p) > lr.friction(Player("x", "WR", 26)) - 1


def test_target_follows_mood_and_friction():
    lg = league()
    t = team()
    base = lr.target(lg, t)
    saved = [(p, p.morale) for p in t.roster]
    try:
        for p in t.roster:
            p.morale = 90
        assert lr.target(lg, t) > base + 5
        for p in t.roster:
            p.morale = 25
        assert lr.target(lg, t) < base - 5
    finally:
        for p, m in saved:
            p.morale = m


def test_weekly_uses_its_own_random_numbers():
    lg = league()
    state = random.getstate()
    lr.weekly(lg, [])
    assert random.getstate() == state


def test_departure_of_a_captain_in_season():
    lg = league()
    t = team()
    cap = next(p for p in t.roster if p.id in t.captains)
    shock, caps, log = t.room_shock, list(t.captains), list(t.room_log or [])
    try:
        lr.on_departure(lg, t, cap, "trading")
        assert t.room_shock < shock and cap.id not in t.captains
        assert len(t.captains) >= 4                    # the coach names a new one
        assert t.room_log[-1][2] == "departure"
    finally:
        t.room_shock, t.captains, t.room_log = shock, caps, log


def test_players_only_meeting_after_a_losing_streak():
    lg = league()
    t = team()
    lead = max((p for p in t.roster if p.id in t.captains), key=lambda p: p.attrs.get("leadership", 40))
    old = (lead.attrs.get("leadership"), t.chemistry, t.room_meeting, t.room_shock, list(t.room_log or []))
    saved_streak = lr._losing_streak
    try:
        lead.attrs["leadership"] = 90
        t.chemistry = 45
        t.room_meeting = None
        lr._losing_streak = lambda lg_, a: 4
        hits = 0
        for i in range(40):
            t.room_meeting = None
            lr._events(lg, t, random.Random(i))
            hits += t.room_meeting == lg.year
        assert 5 < hits < 30                          # a chance, not a certainty
        t.room_meeting = lg.year
        before = t.room_shock
        lr._events(lg, t, random.Random(0))
        assert t.room_shock == before                 # once a season
    finally:
        lr._losing_streak = saved_streak
        lead.attrs["leadership"], t.chemistry, t.room_meeting, t.room_shock, t.room_log = old


def test_rapport_counts_games_together():
    lg = league()
    t = team()
    qb = t.depth("QB")[0]
    assert qb.rapport, "three weeks of games build partnerships"
    mate, n = lr.partners(qb, t, 1)[0]
    assert n >= 1 and lr.games_together(mate, qb) == n
    new = Player("New Guy", "WR", 24)
    assert lr.comp_edge(qb, new) < 0 < lr.RAPPORT_COMP * (1 - lr.RAPPORT_MID)
    lr._bump(qb, new, lr.RAPPORT_FULL)
    assert abs(lr.comp_edge(qb, new) - lr.RAPPORT_COMP * (1 - lr.RAPPORT_MID)) < 1e-9
    qb.rapport.pop(new.id)


def test_room_form_and_quitting():
    lg = league()
    t = team()
    old = t.chemistry
    try:
        t.chemistry = 85
        assert lr.form(lg, t) > 0.3
        t.chemistry = 25
        assert lr.form(lg, t) < -0.3
        assert lr.form(lg, t, gone=True) < lr.form(lg, t) - 0.3
        lr.set_form(lg, t, gone=True)
        assert t.room_quit
    finally:
        t.chemistry = old
        lr.set_form(lg, t)


def test_cpu_clubs_judge_character():
    lg = league()
    buyer, seller = list(lg.teams.values())[:2]
    p = next(x for x in seller.roster if x.position == "WR")
    saved = (dict(p.hidden), p.morale, p.wants_out)
    try:
        p.hidden["temperament"] = 10
        p.hidden["ambition"] = 90
        p.morale = 20
        assert lr.trade_mult(lg, buyer, p) < 0.95       # others pay less for trouble
        p.wants_out = lg.year
        assert lr.trade_mult(lg, seller, p) < 0.9       # his own club wants to move him
    finally:
        p.hidden, p.morale, p.wants_out = saved


def test_development_and_appeal_follow_the_room():
    lg = league()
    t = team()
    kid = min(t.roster, key=lambda p: p.age)
    old = t.chemistry
    try:
        t.chemistry = 85
        assert lr.development(kid, t) > 1.0 and lr.fa_appeal(t) > 0
        t.chemistry = 25
        assert lr.development(kid, t) < 1.0 and lr.fa_appeal(t) < 0
        t.chemistry = lr.BASE
        assert lr.development(kid, t) == 1.0
    finally:
        t.chemistry = old


def test_user_captains_are_kept():
    lg = league()
    t = team()
    old = (list(t.captains), t.user_captains)
    try:
        pick = [p.id for p in t.roster][:3]
        lr.set_captains(t, pick + pick)
        assert t.captains == pick and t.user_captains
    finally:
        t.captains, t.user_captains = old


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
