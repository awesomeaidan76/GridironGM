"""
Reputation and fame (reputation.py): how fame moves, famous rookies, fan favourites, what a name buys
on a CPU depth chart (and that it never keeps a clearly better player on the bench for long), old saves.

    python -m pytest tests/test_reputation.py     (or: python tests/test_reputation.py)
"""
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import benching                                  # noqa: E402
import reputation as rep                         # noqa: E402
from coach import Coach                          # noqa: E402
from player import Player                        # noqa: E402
from team import Team                            # noqa: E402
from worldgen import new_league                  # noqa: E402

_LG = None


def league():
    global _LG
    if _LG is None:
        _LG = new_league(seed=41)
    return _LG


def cpu_team():
    return next(t for t in league().teams.values() if t.tactics is None)


def test_old_saves_have_defaults():
    assert Player.rep_carry == 0.0 and Player.rep_slump == 0
    assert Player.club_before is None and Player.college_honour is None and Player.incidents is None
    assert Team.fan_base is None and Coach.loyalty is None


def test_season_target_follows_rank_and_position():
    assert rep.season_target(1, 100, "QB") > rep.season_target(10, 100, "QB") > rep.season_target(50, 100, "QB")
    assert rep.season_target(1, 100, "QB") > rep.season_target(1, 100, "IOL") > rep.season_target(1, 100, "P")
    assert rep.season_target(1, 100, "QB") <= rep.TARGET_CAP * rep.vis("QB") + 1e-9
    assert 15 < rep.season_target(50, 100, "WR") < 35          # a mid-table player is no star


def test_buzz_carries_fractions():
    p = Player("Test Guy", "WR", 25)
    p.reputation = 40
    for _ in range(5):
        rep._add(p, 0.3)
    assert p.reputation == 41 and abs(p.rep_carry - 0.5) < 1e-9
    rep._add(p, -2.0)
    assert p.reputation == 40


def test_tenure_counts_unbroken_seasons():
    p = Player("Test Guy", "LB", 28)
    p.team = "AAA"
    p.career = {2020: {"team": "BBB"}, 2021: {"team": "AAA"}, 2022: {"team": "AAA"}}
    assert rep.tenure(p) == 3                    # two with them and the current one
    p.career = {2021: {"team": "AAA"}}
    p.club_before = ("AAA", 4)                   # a new league's veteran: four seasons before the records
    assert rep.tenure(p) == 6
    p.club_before = ("CCC", 4)
    assert rep.tenure(p) == 2
    p.team = None
    assert rep.tenure(p) == 0


def test_fan_favourite_needs_years_and_standing():
    p = Player("Test Guy", "QB", 31)
    p.team = "AAA"
    p.reputation = 70
    p.draft = {"team": "AAA", "year": 2015, "round": 1, "pick": 5}
    p.career = {y: {"team": "AAA"} for y in range(2016, 2023)}
    assert rep.fan_favourite(p)
    p.career = {2022: {"team": "AAA"}}
    assert not rep.fan_favourite(p)              # a new arrival is nobody's favourite yet


def test_patience_runs_out_on_bad_tape():
    p = Player("Test Guy", "WR", 27)
    assert rep.patience(p) == 1.0
    p.tape_s, p.tape_w = -6.0 * 4.5, 4.5         # about six grade points under his rating, over several games
    assert rep.patience(p) < 0.5


def test_name_weight_depends_on_the_coach():
    t = cpu_team()
    p = max(t.roster, key=lambda q: q.reputation)
    p.reputation = 90
    p.tape_s = p.tape_w = 0.0
    c = t.coach
    old = (c.star_lean, c.loyalty)
    try:
        c.star_lean, c.loyalty = 0.95, 0.95
        fan = rep.name_weight(t, p)
        c.star_lean, c.loyalty = 0.05, 0.05
        best_man = rep.name_weight(t, p)
        assert fan > best_man * 3
        c.star_lean, c.loyalty = 0.95, 0.95
        p.tape_s, p.tape_w = -8.0 * 5, 5.0
        assert rep.name_weight(t, p) < fan * 0.25      # a long bad run uses up the benefit of the doubt
    finally:
        c.star_lean, c.loyalty = old
        p.tape_s = p.tape_w = 0.0


def test_a_name_never_covers_a_big_gap():
    t = cpu_team()
    p = max(t.roster, key=lambda q: q.reputation)
    c = t.coach
    old = (c.star_lean, c.loyalty, c.team_seasons, p.reputation, p.career, p.draft, t.fan_support)
    try:
        # the most a name can count: a famous homegrown veteran, a coach who plays stars and his veterans,
        # half-empty stands
        c.star_lean, c.loyalty, c.team_seasons = 1.0, 1.0, 10
        p.reputation, t.fan_support = 100, 20
        p.draft = {"team": t.abbr, "year": 2010, "round": 1, "pick": 1}
        p.career = {y: {"team": t.abbr} for y in range(2015, 2025)}
        p.tape_s = p.tape_w = 0.0
        top = rep.depth_credit(t, p)
        assert top <= rep.NAME_MAX * 4.0 + 1e-9 <= 10.0 + 1e-9      # about 5 OVR at the very most
        p.tape_s, p.tape_w = -6.0 * 5, 5.0                         # a month of poor games
        assert rep.depth_credit(t, p) < top * 0.4
    finally:
        c.star_lean, c.loyalty, c.team_seasons, p.reputation, p.career, p.draft, t.fan_support = old
        p.tape_s = p.tape_w = 0.0


def test_prospect_hype_and_no_effect_on_random_numbers():
    lg = league()
    import draft
    random.seed(5)
    before = random.random()
    random.seed(5)
    lg.class_identity = None
    cls = draft.generate_class(lg)
    pois = [p for p in cls if p.college_honour == "College Player of the Year"]
    assert len(pois) == 1 and pois[0].reputation >= rep.POY_REP[0]
    stars = [p for p in cls if p.college_honour]
    assert rep.COLLEGE_STARS[0] <= len(stars) <= rep.COLLEGE_STARS[1]
    assert sum(1 for p in stars if p.position in ("QB", "RB", "WR")) >= len(stars) // 2
    top = min(cls, key=lambda p: p.proj_rank)
    late = [p for p in cls if p.proj_rank > 200 and not p.college_honour]
    assert top.reputation > max(p.reputation for p in late)
    # hype draws its own numbers: the class itself is the same with or without it
    lg.class_identity = None            # last year's class makes the same identity less likely this year
    random.seed(5)
    saved = rep.prospect_hype
    rep.prospect_hype = lambda lg_, ranked: None
    try:
        again = draft.generate_class(lg)
    finally:
        rep.prospect_hype = saved
    assert sorted(p.ca for p in again) == sorted(p.ca for p in cls)   # (the order follows college careers, by id)
    assert before is not None


def test_season_end_and_fan_support():
    lg = new_league(seed=43)
    from season import advance
    while lg.phase != "season_end":
        advance(lg)
    reps = [p.reputation for t in lg.teams.values() for p in t.roster]
    assert 1 <= min(reps) and max(reps) <= 100
    assert all(t.fan_base is not None for t in lg.teams.values())
    assert all(1 <= t.fan_support <= 100 for t in lg.teams.values())
    # the season's best at a position is better known than its worst regular
    qbs = sorted((p for t in lg.teams.values() for p in t.roster if p.position == "QB"
                  and p.season_stats["gs"] >= 12), key=lambda p: p.reputation)
    assert qbs[-1].reputation > qbs[0].reputation


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
