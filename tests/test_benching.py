"""
Benching on tape (benching.py): the staff's read on recent games, depth-chart credit,
in-game quarterback pulls, and old saves.

    python -m pytest tests/test_benching.py     (or: python tests/test_benching.py)
"""
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import benching                                  # noqa: E402
import grades                                    # noqa: E402
from coach import Coach                          # noqa: E402
from player import Player                        # noqa: E402
from worldgen import new_league                  # noqa: E402

_LG = None


def league():
    global _LG
    if _LG is None:
        _LG = new_league(seed=31)
    return _LG


def cpu_team():
    lg = league()
    return next(t for t in lg.teams.values() if t.tactics is None)


def line_with_grade(g, n=60):
    return Counter({"grade_pts": g * n, "grade_n": n})


def test_old_saves_have_defaults():
    assert Player.tape_s == 0.0 and Player.tape_w == 0.0
    assert Coach.tape_trust is None and Coach.star_lean is None
    from team import Team
    assert Team.cpu_starters is None


def test_tape_is_shrunk_and_forgets():
    p = next(q for q in cpu_team().roster if q.position == "QB")
    p.tape_s = p.tape_w = 0.0
    assert benching.tape(p) == 0.0
    e = benching.expected(p)
    benching.record(p, line_with_grade(e - 20))
    one = benching.tape(p)
    assert -20 < one < -3                   # one bad game says something, not everything
    for _ in range(6):
        benching.record(p, line_with_grade(e - 20))
    many = benching.tape(p)
    assert many < one                       # a run of them says more
    for _ in range(12):
        benching.record(p, line_with_grade(e))
    assert abs(benching.tape(p)) < abs(many) * 0.2      # and it fades once he plays to his rating
    benching.record(p, Counter({"grade_n": 0}))         # no snaps: no evidence
    p.tape_s, p.tape_w = -30.0, 5.0
    benching.new_season(p)
    assert p.tape_w == 5.0 * benching.TAPE_CAMP


def test_coach_traits_are_stable_and_leave_the_sim_alone():
    c = Coach()
    state = random.getstate()
    a, b = benching.coach_tape_trust(c), benching.coach_star_lean(c)
    assert random.getstate() == state
    c.tape_trust = c.star_lean = None
    assert (benching.coach_tape_trust(c), benching.coach_star_lean(c)) == (a, b)
    assert 0.0 <= a <= 1.0 and 0.0 <= b <= 1.0


def test_tape_moves_cpu_depth_but_not_the_users():
    lg = league()
    t = cpu_team()
    p = max((q for q in t.roster if q.position == "WR"), key=lambda q: q.ca)
    p.tape_s = p.tape_w = 0.0
    base = t.depth_score(p, "WR")
    p.tape_s, p.tape_w = -15.0 * 6, 6.0
    assert t.depth_score(p, "WR") < base - 3
    assert base - t.depth_score(p, "WR") <= benching.TAPE_MAX + 1e-9
    p.tape_s = p.tape_w = 0.0
    user = lg.teams[lg.user_abbr] if lg.user_abbr else None
    if user is not None:
        u = max((q for q in user.roster if q.position == "WR"), key=lambda q: q.ca)
        before = user.depth_score(u, "WR")
        u.tape_s, u.tape_w = -90.0, 6.0
        assert user.depth_score(u, "WR") == before
        u.tape_s = u.tape_w = 0.0


def test_high_picks_get_the_investment():
    t = cpu_team()
    p = next(q for q in t.roster if q.position == "LB")
    keep = (p.draft, p.on_rookie_deal, p.years_pro)
    try:
        p.draft, p.on_rookie_deal, p.years_pro = {"year": 2026, "round": 1, "pick": 3, "team": t.abbr}, True, 0
        top = benching.invest_credit(t, p)
        p.draft = {"year": 2026, "round": 6, "pick": 190, "team": t.abbr}
        late = benching.invest_credit(t, p)
        p.draft = {"year": 2026, "round": 1, "pick": 3, "team": t.abbr}
        p.years_pro = 4
        gone = benching.invest_credit(t, p)
        assert top > 4 and late < top * 0.06 and gone == 0.0
    finally:
        p.draft, p.on_rookie_deal, p.years_pro = keep


def test_pull_chance_rules():
    t = cpu_team()
    qbs = sorted((q for q in t.roster if q.position == "QB"), key=lambda q: -q.ca)
    qb = qbs[0]

    class Backup:                                    # a backup not much worse than him
        def rating_at(self, slot):
            return qb.rating_at(slot) - 2.0
    backup = Backup()
    qb.tape_s = qb.tape_w = 0.0
    bad = Counter({"pass_att": 25, "pass_cmp": 9, "pass_epa": -14.0, "pass_int": 3, "sacked": 4,
                   "off_snaps": 40})
    good = Counter({"pass_att": 25, "pass_cmp": 19, "pass_epa": 9.0, "off_snaps": 40})
    assert grades.game_grade(bad, "QB") < grades.game_grade(good, "QB")
    c = t.coach
    assert benching.pull_chance(qb, None, bad, 3, -14, c) == 0.0       # nobody to bring in
    assert benching.pull_chance(qb, backup, bad, 1, -14, c) == 0.0      # too early
    assert benching.pull_chance(qb, backup, good, 3, -14, c) == 0.0
    assert benching.pull_chance(qb, backup, bad, 3, -14, c) > benching.pull_chance(qb, backup, bad, 3, 10, c)
    assert benching.pull_chance(qb, backup, bad, 3, -14, c) <= benching.PULL_MAX


def test_weekly_news_and_snapshot():
    import front_office as fo
    lg = league()
    t = cpu_team()
    fo.tape_jobs(lg, t, news=False)
    snap = t.cpu_starters
    assert snap and len(snap["QB"]) == 1 and len(snap["WR"]) == 3
    qb = t.get_player(snap["QB"][0])
    keep = (qb.tape_s, qb.tape_w, getattr(lg, "phase", None))
    try:
        qb.tape_s, qb.tape_w = -400.0, 20.0           # a miserable month
        nxt = t.depth("QB")[0]
        found = benching.changes(t, snap, ["QB"], {"QB": 1})
        if nxt is not qb:
            assert found and found[0][1] is qb and found[0][2] is nxt
    finally:
        qb.tape_s, qb.tape_w = keep[0], keep[1]
        t.cpu_starters = None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
