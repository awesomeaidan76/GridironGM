"""Pre-draft homework: character, medicals, visits and scouts who disagree (homework.py)."""
import copy
import os
import pickle
import random
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import draft                                 # noqa: E402
import homework as hw                        # noqa: E402
import inbox                                 # noqa: E402
import injuries                              # noqa: E402
import season                                # noqa: E402
from worldgen import new_league              # noqa: E402

_BASE = {}


def league():
    """The end of the first season, before the draft."""
    if not _BASE:
        lg = new_league(user_abbr="DAL", seed=5)
        while lg.phase != "season_end":
            season.advance(lg)
        _BASE["lg"] = pickle.dumps(lg)
    lg = pickle.loads(_BASE["lg"])
    random.seed(4)
    return lg


def _true(p):
    return hw.character(p.hidden["work_rate"], p.hidden["temperament"])


def test_visits_are_limited_and_only_before_the_draft():
    lg = league()
    team = lg.user_team
    assert hw.is_open(lg) and hw.visits_left(lg, team) == hw.VISITS
    assert any(i["kind"] == "visits" for i in inbox.action_items(lg))
    for p in lg.draft_class[:hw.VISITS]:
        assert hw.invite(lg, team, p)[0]
    assert not hw.invite(lg, team, lg.draft_class[0])[0]
    assert not hw.invite(lg, team, lg.draft_class[40])[0]
    assert not any(i["kind"] == "visits" for i in inbox.action_items(lg))
    lg.phase = "regular"
    lg.visits = {}
    assert not hw.invite(lg, team, lg.draft_class[0])[0]


def test_every_club_uses_its_visits():
    lg = league()
    assert all(len(hw.visits(lg, a)) == hw.VISITS for a in lg.teams if a != lg.user_abbr)
    hw.invite(lg, lg.user_team, lg.draft_class[3])
    while lg.phase != "draft":
        season.advance(lg)
    mine = hw.visits(lg, lg.user_abbr)
    assert len(mine) == len(set(mine)) == hw.VISITS and lg.draft_class[3].id in mine


def test_a_visit_brings_a_club_closer_to_the_truth():
    lg = league()
    team = lg.user_team
    cls = lg.draft_class[:200]
    before = [abs(hw.read(lg, team, p)[0] - _true(p)) for p in cls]
    lg.visits[team.abbr] = [p.id for p in cls]
    after = [abs(hw.read(lg, team, p)[0] - _true(p)) for p in cls]
    assert st.mean(after) < st.mean(before) * 0.7
    assert st.mean(after) > 1.0                             # still not the plain truth


def test_clubs_disagree_but_each_keeps_its_view():
    lg = league()
    a, b = list(lg.teams.values())[:2]
    p = lg.draft_class[0]
    assert hw.read(lg, a, p) == hw.read(lg, a, p)
    assert any(hw.read(lg, a, q)[0] != hw.read(lg, b, q)[0] for q in lg.draft_class[:20])


def test_unsigned_rookies_only_show_what_was_heard():
    lg = league()
    p = lg.draft_class[0]
    assert hw.seen_traits(lg, lg.user_team, p) != p.hidden
    veteran = lg.user_team.roster[0]
    assert hw.seen_traits(lg, lg.user_team, veteran) is veteran.hidden


def test_trouble_and_bad_medicals_cost_board_points():
    lg = league()
    team = next(t for t in lg.teams.values() if t.abbr != lg.user_abbr)
    p = next(x for x in lg.draft_class if not hw.old_scare(x) and not x.college_trouble)
    needs = team.needs()
    clean = draft.board_value(lg, team, p, needs)
    p.college_trouble = ("suspended", 2025, "Suspended 2 games")
    suspended = draft.board_value(lg, team, p, needs)
    assert suspended < clean
    p.college_trouble = None
    p.college_career = dict(p.college_career, injuries=[(2025, "Torn ACL", 12)])
    p.old_injury = {"region": "knee", "name": "Torn ACL", "year": 2025, "risk": 4.0}
    assert hw.medical(lg, team, p)[1] in ("Major concern", "Failed")
    assert draft.board_value(lg, team, p, needs) < clean


def test_an_old_injury_stays_for_good():
    lg = league()
    p = next(x for x in lg.draft_class if x.position == "WR")
    p.recur, p.old_injury = None, None
    sound = injuries.risk(p, "route")
    p.old_injury = {"region": "knee", "name": "Torn ACL", "year": 2025, "risk": 2.5}
    hurt = injuries.risk(p, "route")
    assert hurt > sound
    for _ in range(10):
        injuries.fade_recurrence(p, offseason=True)
    assert injuries.risk(p, "route") == hurt
    assert "knee" in injuries.prone_label(p)


def test_better_judges_win_more_arguments():
    lg = league()
    hw.record_arguments(lg)
    hw.record_arguments(lg)                                 # only once a class
    assert len(lg.scout_calls) == 1 and lg.scout_calls[0]["rows"]
    better = worse = 0
    for p, high, low, line in lg.scout_calls[0]["rows"]:
        right, wrong = (high, low) if p.pa >= line else (low, high)
        better += right.potential > wrong.potential
        worse += right.potential < wrong.potential
    assert better > worse * 1.2
    n = len(lg.scout_calls[0]["rows"])
    lg.year += hw.JUDGED_AFTER
    hw.judge_arguments(lg)
    scouts = {id(s): s for t in lg.teams.values() for s in t.scouts}.values()
    assert sum(s.right for s in scouts) == sum(s.wrong for s in scouts) == n and not lg.scout_calls


def test_homework_leaves_the_random_numbers_alone():
    lg = league()
    before = random.getstate()
    hw.build_class(lg, lg.draft_class)
    hw.staff_visits(lg, lg.user_team)
    hw.record_arguments(lg)
    hw.board_points(lg, lg.user_team, lg.draft_class[0])
    assert random.getstate() == before


def test_your_pick_keeps_the_report_of_the_day():
    lg = league()
    while lg.phase != "draft":
        season.advance(lg)
    draft.sim_until_user(lg)
    p = lg.draft_class[0]
    draft.make_pick(lg, lg.user_abbr, p)
    assert p.draft_report["year"] == lg.year + 1 and "Character" in hw.report_text(p.draft_report)
    for q in lg.draft_class[:5]:
        assert q.draft_report is None


def test_old_saves():
    lg = league()
    state = copy.copy(lg.__dict__)
    for k in ("visits", "scout_calls"):
        state.pop(k)
    old = type(lg).__new__(type(lg))
    old.__setstate__(state)
    assert old.visits == {} and old.scout_calls == []
    for p in old.draft_class:
        p.__dict__.pop("college_trouble", None)
        p.__dict__.pop("old_injury", None)
    while old.phase != "preseason":
        season.advance(old)
