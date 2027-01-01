"""
College careers for draft prospects (college.py): programs and seasons, careers, what production says once it
is put back in context, and what clubs and the media make of it.

    python -m pytest tests/test_college.py      (~15 s)
"""
import os
import random
import statistics as st
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import college                                     # noqa: E402
import draft                                       # noqa: E402
import names                                       # noqa: E402
from worldgen import new_league                    # noqa: E402

_LG = {}


def league(seed=3):
    if seed not in _LG:
        lg = new_league(seed=seed)
        random.seed(seed)
        draft.generate_class(lg)
        _LG[seed] = lg
    return _LG[seed]


def corr(x, y):
    mx, my = st.mean(x), st.mean(y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (len(x) * st.pstdev(x) * st.pstdev(y))


def test_every_school_has_a_program_and_seasons_make_sense():
    assert set(names.COLLEGES) == set(college.PROGRAMS)
    for year in (2026, 2027, 2040):
        s = college.season(77, year)
        assert sum(1 for x in s.values() if x["champ"]) == 1
        assert all(11 <= x["w"] + x["l"] <= 17 for x in s.values())
        assert sorted(x["rank"] for x in s.values() if x["rank"]) == list(range(1, 26))
        assert college.season(77, year) is s                 # the same season every time it is asked for
    # Programs rise and fall: no school wins every title
    champs = [college.champion(77, y) for y in range(2000, 2060)]
    assert max(champs.count(c) for c in set(champs)) <= 20 and len(set(champs)) >= 5


def test_every_prospect_has_a_career_and_nothing_else_moves():
    lg = league()
    cls = lg.draft_class
    assert cls and all(p.college_career and p.college_career["seasons"] for p in cls)
    for p in cls:
        rows = p.college_career["seasons"]
        assert rows[-1]["y"] == lg.year and rows[-1]["c"] == p.college
        assert len(rows) == college._seasons(p.age)
        assert all(r["gp"] <= r["w"] + r["l"] for r in rows)
    # Writing a career draws no shared random numbers and changes no rating
    p = cls[0]
    attrs, ca, pa = dict(p.attrs), p.ca, p.pa
    random.seed(9)
    a = random.random()
    random.seed(9)
    first = college.build(lg, p)
    assert random.random() == a
    assert p.attrs == attrs and p.ca == ca and p.pa == pa
    assert college.build(lg, p) == first                    # same league, same player: same career


def test_competition_and_help_shape_the_numbers():
    lg = league()
    p = next(x for x in lg.draft_class if x.position == "WR")
    lvl = 72.0

    def eff(sos, cast):
        edge = (lvl - college.opp_level(sos)) / college.EDGE_SCALE
        import math
        return college.EFF_TOP * math.tanh(college.EFF_BEND * (edge - 1)) + college.HELP["rec"] * cast
    assert eff(35, 0) > eff(68, 0) + 0.4            # an FCS schedule makes the same man look much better
    assert eff(60, 1.5) > eff(60, -1.5)             # so does a good quarterback
    # The read in context undoes both: it follows true ability better than the box score does
    truth, adj, raw = [], [], []
    for x in lg.draft_class:
        a, r = college.reads(x)
        if a is not None:
            truth.append(college.to_level(x, x.ca))
            adj.append(a)
            raw.append(r)
    assert corr(truth, adj) > 0.7
    assert corr(truth, adj) > corr(truth, raw) + 0.03
    del p


def test_box_scores_look_like_college_football():
    lg = league()
    best = {}
    for p in lg.draft_class:
        for r in p.college_career["seasons"]:
            for k in ("pass_yds", "rush_yds", "rec_yds", "sacks", "tkl", "ints"):
                best[k] = max(best.get(k, 0), r["st"].get(k, 0))
    assert 3200 <= best["pass_yds"] <= 6500
    assert 1300 <= best["rush_yds"] <= 3300      # the best of a class; one in ten leagues tops 2,700
    assert 1000 <= best["rec_yds"] <= 2000
    assert 8 <= best["sacks"] <= 20
    assert 90 <= best["tkl"] <= 170
    assert 3 <= best["ints"] <= 11
    small = [p for p in lg.draft_class if not college.fbs(p.college)]
    big = [p for p in lg.draft_class if college.conference(p.college) in ("SEC", "Big Ten")]
    assert small and big
    top64 = sorted(lg.draft_class, key=lambda p: p.proj_rank)[:64]
    assert sum(1 for p in top64 if college.conference(p.college) in ("SEC", "Big Ten")) >= 16


def test_clubs_read_it_and_the_media_like_big_numbers():
    lg = league()
    team = lg.user_team or next(iter(lg.teams.values()))
    shifts = [college.board_shift(lg, team, p, p.ca) for p in lg.draft_class]
    assert max(abs(s) for s in shifts) <= college.BOARD_MAX + 4.0
    assert any(s > 0.5 for s in shifts) and any(s < -0.5 for s in shifts)
    words = {college.production_word(p) for p in lg.draft_class}
    assert {"Dominant", "Big", "Solid", "Modest", "Little"} <= words
    reads = {college.context_read(lg, team, p, p.ca)[0] for p in lg.draft_class}
    assert {"Better than film", "Matches film", "Worse than film"} <= reads
    poy = next(p for p in lg.draft_class if p.college_honour == "College Player of the Year")
    assert poy.college_career["raw_last"] > 1.0          # awards go to big final seasons
    assert all(isinstance(n, str) for p in lg.draft_class[:40] for n in college.notes(lg, p))


def test_the_last_season_fills_in_and_old_players_get_a_career():
    lg = league()
    p = lg.draft_class[0]
    lg.phase, lg.week = "regular", 5
    part = college.shown_seasons(lg, p)[-1]
    assert part.get("live") and part["gp"] <= p.college_career["seasons"][-1]["gp"]
    assert not college.season_done(lg, p)
    lg.week = 15
    assert college.season_done(lg, p)
    vet = max(next(iter(lg.teams.values())).roster, key=lambda x: x.years_pro)
    vet.college_career = None
    school = vet.college
    cc = college.ensure(lg, vet)
    assert cc["seasons"][-1]["c"] == school and cc["seasons"][-1]["y"] < lg.year
    # A class from an older save
    for x in lg.draft_class[:5]:
        x.college_career = None
    college.ensure_class(lg)
    assert all(x.college_career and "pct" in x.college_career for x in lg.draft_class)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
