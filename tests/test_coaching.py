"""
Coaches and executives (coaching.py): job security, in-season firings and interim coaches, buy-in, the coach-GM
working relationship, power struggles and the final say, the user's coach, coaches growing and ageing, old saves.

    python -m pytest tests/test_coaching.py     (or: python tests/test_coaching.py)
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import coaching                                  # noqa: E402
import front_office as fo                        # noqa: E402
from coach import Coach                          # noqa: E402
from season import advance                       # noqa: E402
from team import Team                            # noqa: E402
from worldgen import new_league                  # noqa: E402

_LG = None


def league():
    global _LG
    if _LG is None:
        _LG = new_league(seed=61)
        for _ in range(4):
            advance(_LG)                             # into the season
        while _LG.phase == "regular" and _LG.week < 6:
            advance(_LG)
    return _LG


def cpu_team(lg):
    return next(t for t in lg.teams.values() if t.abbr != lg.user_abbr and not t.coach.interim)


def test_old_saves_have_defaults():
    assert Team.buy_in is None and Team.working is None and Team.coach_heat is None
    assert Team.staff_log is None and Team.staff_shock == 0.0 and Team.office_shock == 0.0
    assert Team.interim_base is None and Team.force_gm_out is False
    assert Coach.interim is False and Coach.club_games is None and Coach.hired_by is None


def test_old_save_upgrade():
    lg = league()
    t = cpu_team(lg)
    saved = (t.buy_in, t.working, t.coach_heat, t.coach.club_games, lg.preseason_order)
    try:
        for k in ("buy_in", "working", "coach_heat"):
            t.__dict__.pop(k, None)
        t.coach.__dict__.pop("club_games", None)
        lg.preseason_order = None
        coaching.ensure(lg)
        assert 5 <= t.buy_in <= 97 and 5 <= t.working <= 97 and 0 <= t.coach_heat <= 100
        assert t.coach.club_games == t.coach.team_seasons * 17 + lg.standings[t.abbr].games and lg.preseason_order
    finally:
        t.buy_in, t.working, t.coach_heat, t.coach.club_games, lg.preseason_order = saved


def test_every_club_has_numbers_in_range():
    lg = league()
    for t in lg.teams.values():
        assert 5 <= t.buy_in <= 97 and 5 <= t.working <= 97 and 0 <= t.coach_heat <= 100
        assert coaching.buy_label(t.buy_in) and coaching.work_label(t.working) and coaching.heat_label(t.coach_heat)


def test_losing_against_the_bar_heats_the_seat_and_new_coaches_get_time():
    lg = league()
    t = cpu_team(lg)
    rec = lg.standings[t.abbr]
    saved = (rec.w, rec.l, rec.t, t.coach.team_seasons)
    try:
        rec.w, rec.l, rec.t = 6, 0, 0
        good = coaching.heat_value(lg, t)
        rec.w, rec.l, rec.t = 0, 6, 0
        t.coach.team_seasons = 3
        bad = coaching.heat_value(lg, t)
        t.coach.team_seasons = 0
        rookie = coaching.heat_value(lg, t)
        assert good < bad and rookie < bad
    finally:
        rec.w, rec.l, rec.t, t.coach.team_seasons = saved


def test_hot_seat_coach_plays_veterans():
    t = cpu_team(league())
    saved = t.coach_heat
    try:
        t.coach_heat = 50
        assert coaching.youth_pressure(t) == 0.0
        t.coach_heat = 95
        assert coaching.youth_pressure(t) > 1.5
    finally:
        t.coach_heat = saved


def test_midseason_firing_names_an_interim_who_keeps_the_system():
    lg = league()
    t = cpu_team(lg)
    old = t.coach
    oc, dc = t.staff["OC"], t.staff["DC"]
    pool = len(lg.coach_pool)
    rec = lg.standings[t.abbr]
    played = (old.off_scheme, old.def_scheme)       # partly his coordinators' systems, which he leaves behind
    coaching.fire_midseason(lg, t)
    new = t.coach
    assert new is not old and new.interim and new.name in (oc.name, dc.name)
    assert (new.off_scheme, new.def_scheme) == played
    assert t.staff["OC"] is not oc or t.staff["DC"] is not dc          # his old job was filled
    assert old.history[-1][-1] == "Fired in season" and len(lg.coach_pool) == pool + (old.age < 64)
    assert t.interim_base == (rec.w, rec.l, rec.t)
    assert coaching.credit_season(t, rec) == (0, 0, 0)
    assert any("interim head coach" in n[3] for n in lg.news[-3:])


def test_buy_in_follows_results_and_clashes():
    lg = league()
    t = cpu_team(lg)
    rec = lg.standings[t.abbr]
    saved = (rec.w, rec.l, rec.t, t.staff_shock)
    try:
        rec.w, rec.l, rec.t = 6, 0, 0
        up = coaching.buy_target(lg, t)
        rec.w, rec.l, rec.t = 0, 6, 0
        down = coaching.buy_target(lg, t)
        t.staff_shock = -8.0
        assert up > down > coaching.buy_target(lg, t)
    finally:
        rec.w, rec.l, rec.t, t.staff_shock = saved


def test_trading_a_starter_in_season_hurts_the_relationship():
    lg = league()
    t = cpu_team(lg)
    pid = next(iter(t.starter_ids()))
    p = next(x for x in t.roster if x.id == pid)
    before = t.office_shock or 0.0
    coaching.on_departure(lg, t, p, "trading")
    assert (t.office_shock or 0.0) < before
    t.office_shock = before


def test_philosophy_gap_and_plan_follow():
    lg = league()
    t = cpu_team(lg)
    g = fo.gm_of(t)
    assert 0.0 <= coaching.philosophy_gap(g, t.coach) <= 2.0
    saved = t.working
    try:
        t.working = 70
        assert coaching.plan_follow(t) == 1.0
        t.working = 15
        assert 0.3 <= coaching.plan_follow(t) < 0.5
    finally:
        t.working = saved


def test_power_struggle_ends_with_someone_gone():
    lg = league()
    t = cpu_team(lg)
    saved = (t.working, coaching.STRUGGLE_CHANCE)
    try:
        t.working = 10
        coaching.STRUGGLE_CHANCE = 1.0
        random.seed(3)
        fired = coaching.power_struggles(lg)
        assert t.abbr in fired or t.force_gm_out
        assert any("power struggle" in e[3] for e in t.staff_log)
    finally:
        t.working, coaching.STRUGGLE_CHANCE = saved
        t.force_gm_out = False


def test_coaches_grow_young_and_slow_down_old():
    lg = league()
    random.seed(5)
    young, old = Coach(age=38), Coach(age=66)
    young.seasons, old.seasons = 1, 20
    for c in (young, old):
        c.ratings = {k: 10 for k in c.ratings}
    lg.coach_pool.extend([young, old])
    try:
        for _ in range(20):
            coaching.offseason(lg)
        assert sum(young.ratings.values()) > 70 > sum(old.ratings.values())
        assert all(1 <= v <= 20 for c in (young, old) for v in c.ratings.values())
    finally:
        lg.coach_pool.remove(young)
        lg.coach_pool.remove(old)


def test_user_coach_stays_with_trust():
    lg = league()
    t = lg.user_team
    if t is None:
        return
    saved = t.working
    try:
        t.working = 80
        assert coaching.user_coach_leaves(lg) is None
    finally:
        t.working = saved


def test_new_coach_is_not_blamed_for_the_last_ones_record():
    lg = league()
    t = cpu_team(lg)
    rec = lg.standings[t.abbr]
    saved = (rec.w, rec.l, rec.t, t.coach, t.interim_base)
    try:
        rec.w, rec.l, rec.t = 0, 6, 0
        coaching.leave_in_season(lg, t)
        t.coach = Coach(age=45)
        coaching.new_coach(lg, t)
        assert not any(k in ("season", "streak") for k, _l, _v in coaching.heat_factors(lg, t))
        assert dict((k, v) for k, _l, v in coaching.buy_factors(lg, t))["results"] == 0.0
        rec.w = 2                                    # he wins his first two games
        t.coach.club_games = 2
        assert coaching.credit_season(t, rec) == (2, 0, 0)
        assert dict((k, v) for k, _l, v in coaching.work_factors(lg, t))["results"] > 0
    finally:
        rec.w, rec.l, rec.t, t.coach, t.interim_base = saved


def test_carousel_never_rehires_the_man_it_just_fired():
    from season import _coaching_carousel
    lg = league()
    old = {a: t.coach for a, t in lg.teams.items() if a != lg.user_abbr}
    for c in old.values():
        c.reputation, c.ratings = 100, {k: 20 for k in c.ratings}     # the best man on any market
        c.interim = False
    random.seed(9)
    _coaching_carousel(lg, set(old))                                  # every club changes coach
    assert all(lg.teams[a].coach is not c for a, c in old.items())
    assert len({id(t.coach) for t in lg.teams.values()}) == len(lg.teams)


def _fire_sale(seed):
    lg = new_league(seed=seed, user_abbr="NOL")
    while lg.phase != "regular" or lg.week < 2:
        advance(lg)
    t = lg.user_team
    before = t.working
    for pid in list(t.starter_ids())[:7]:
        coaching.on_departure(lg, t, next(p for p in t.roster if p.id == pid), "trading")
    for _ in range(8):
        advance(lg)
    assert t.working < before - 15
    return lg


def test_a_fire_sale_can_cost_you_your_coach():
    # how far it falls also depends on the coach and the results, so not every sale ends in a break
    broken = [lg for lg in map(_fire_sale, range(60, 65)) if lg.user_team.working < coaching.USER_LEAVE]
    assert broken, "five fire sales and every coach stays"
    lg = broken[0]
    lg.user_team.coach.reputation, lg.user_team.coach.team_seasons = 70, 3
    random.seed(1)
    assert any(coaching.user_coach_leaves(lg) for _ in range(20))


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v()
            print("ok", k)
