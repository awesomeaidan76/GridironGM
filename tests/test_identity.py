"""
Team identities: named from results, traditions that build and fade, coaches changing systems.

    python -m pytest tests/test_identity.py
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import identity                                                 # noqa: E402
import inbox                                                    # noqa: E402
from coach import DEFENSIVE_SCHEMES, OFFENSIVE_SCHEMES, generate_coach      # noqa: E402
from season import advance                                      # noqa: E402
from worldgen import new_league                                 # noqa: E402


def _league(user=None, seed=3):
    random.seed(seed)
    lg = new_league(user_abbr=user, seed=seed)
    lg.phase, lg.week = "regular", 0
    return lg


def _season(lg, team, off, dfn, pct=0.6):
    """One season's identities for one club, without playing it."""
    real = identity.league_identities
    identity.league_identities = lambda _lg, _g=None: {team.abbr: (off, dfn)}
    rec = lg.standings[team.abbr]
    rec.w, rec.l = round(10 * pct), 10 - round(10 * pct)
    try:
        identity.record_season(lg, [])
    finally:
        identity.league_identities = real
    lg.year += 1


def test_every_system_has_a_family():
    assert set(identity.OFF_FAMILY) == set(OFFENSIVE_SCHEMES)
    assert set(identity.DEF_FAMILY) == set(DEFENSIVE_SCHEMES)
    assert set(identity.AFFINITY) <= set(identity.OFF_IDENTITIES) | set(identity.DEF_IDENTITIES)


def test_tradition_builds_and_fades():
    lg = _league()
    team = next(iter(lg.teams.values()))
    _season(lg, team, "Ground and Pound", identity.BALANCED)
    assert not identity.known_for(team)
    for _ in range(3):
        _season(lg, team, "Ground and Pound", identity.BALANCED)
    assert identity.known_for(team)[0][:2] == ("Ground and Pound", 4)
    ground, air = generate_coach(10), generate_coach(10)
    ground.tendencies.update(pass_lean=-0.5, heavy=0.8)
    air.tendencies.update(pass_lean=0.5, heavy=0.0)
    team.last_coach = None
    assert identity.hire_appeal(team, ground) > 0 > identity.hire_appeal(team, air)
    for _ in range(5):
        _season(lg, team, "Air Show", identity.BALANCED)
    assert [k[0] for k in identity.known_for(team)] == ["Air Show"]


def test_switch_keeps_tendencies_legal():
    random.seed(1)
    for new in OFFENSIVE_SCHEMES:
        c = generate_coach(10)
        identity.apply_switch(c, "off", new)
        assert c.off_scheme == new
        assert all(-1.0 <= v <= 1.0 for v in c.tendencies.values() if not isinstance(v, str))
    for new in DEFENSIVE_SCHEMES:
        c = generate_coach(10)
        identity.apply_switch(c, "def", new)
        assert c.tendencies["front"] == DEFENSIVE_SCHEMES[new]["front"]


def test_cpu_coaches_change_and_settle():
    lg = _league()
    for t in lg.teams.values():
        t.coach.team_seasons = 3
        t.history = [{"w": 3, "l": 14, "t": 0}] * 2
        t.coach.ratings["adaptability"] = 20
    first = identity.offseason(lg)
    assert first and all(old != new for _t, _s, old, new in first)
    lg.year += 1
    changed = {t.abbr for t, *_ in first}
    assert not changed & {t.abbr for t, *_ in identity.offseason(lg)}


def _ask(lg):
    team, c = lg.user_team, lg.user_team.coach
    new = next(s for s in OFFENSIVE_SCHEMES if s != c.off_scheme)
    team.system_ask = {"year": lg.year, "coach": c.name, "side": "off", "old": c.off_scheme, "new": new,
                       "why": "after a losing season", "gap": 1.0}
    return c, c.off_scheme, new, next(i for i in inbox.action_items(lg) if i["kind"] == "system")


def test_your_coach_asks_first():
    lg = _league(user="NOL")
    if lg.user_team.tactics is None:
        lg.user_team.tactics = {}
    before = (lg.user_team.coach.off_scheme, lg.user_team.coach.def_scheme)
    lg.user_team.coach.team_seasons = 3
    lg.user_team.coach.ratings["adaptability"] = 20
    lg.user_team.history = [{"w": 1, "l": 16, "t": 0}] * 2
    for i in range(40):
        identity.offseason(lg, random.Random(i))
        assert (lg.user_team.coach.off_scheme, lg.user_team.coach.def_scheme) == before
        if lg.user_team.system_ask:
            break
    assert identity.pending_ask(lg)
    c, old, new, item = _ask(lg)
    assert inbox.act(lg, item, "system_no")[0] and c.off_scheme == old
    c, old, new, item = _ask(lg)
    assert inbox.act(lg, item, "system_yes")[0] and c.off_scheme == new
    _ask(lg)
    lg.week = 1
    assert identity.pending_ask(lg) is None


def test_named_from_real_games_without_touching_the_sim():
    lg = _league()
    while lg.week < identity.MIN_GAMES + 1:
        advance(lg)
    state = random.getstate()
    ids = identity.league_identities(lg)
    assert random.getstate() == state
    assert len(ids) == len(lg.teams)
    assert len({o for o, _d in ids.values()}) >= 5
