"""
The play library hangs together: every play, scheme and call has its data, words and effects.

    python -m pytest tests/test_playbook.py     (or: python tests/test_playbook.py)
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import coach                                                    # noqa: E402
import defense as dfn                                           # noqa: E402
import development                                              # noqa: E402
import eras                                                     # noqa: E402
import playbook as pb                                           # noqa: E402
import specialteams as stl                                      # noqa: E402
from engine import GameSim                                      # noqa: E402

PLAYS = {p["name"]: p for p in pb.PASS_PLAYS}


def test_plays_are_complete_and_unique():
    assert len(PLAYS) == len(pb.PASS_PLAYS)
    for p in pb.PASS_PLAYS:
        assert pb.play_desc(p), p["name"]
        assert all(r in pb.ROUTES for r in p["routes"].values()), p["name"]
        assert all(f in pb.FORMATIONS for f in p.get("forms", ())), p["name"]


def test_formations_match_their_personnel():
    for name, f in pb.FORMATIONS.items():
        assert sorted(f["slots"]) == sorted(pb.PERSONNEL_SLOTS[f["pers"]]), name
    for table in (pb.RUN_FORMS, pb.PASS_FORMS):
        for pers, forms in table.items():
            assert all(pb.FORMATIONS[f]["pers"] == pers for f in forms)


def test_runs_have_blocking_words_and_a_path():
    for c in pb.RUN_CONCEPT_INFO:
        assert c in GameSim.RUN_BLOCK, c
        assert abs(sum(GameSim.RUN_BLOCK[c].values()) - 1.0) < 1e-6, c
        assert c in pb.RUN_PATHS or c == "triple option", c


def test_offensive_systems_are_in_every_table():
    for s in coach.OFFENSIVE_SCHEMES:
        for table in (coach.SCHEME_COMMITTEE, coach.SCHEME_CONCEPTS, coach.SCHEME_SITUATIONAL,
                      pb.SCHEME_CONCEPTS, pb.SCHEME_FORMS, pb.SCHEME_RUNS, pb.SCHEME_MOTION,
                      development.SCHEME_FIT, eras.BASE_SCHEMES):
            assert s in table, s
        assert set(pb.SCHEME_CONCEPTS[s]) <= set(PLAYS), s
        assert set(pb.SCHEME_FORMS[s]) <= set(pb.FORMATIONS), s
        assert set(pb.SCHEME_RUNS[s]) <= set(pb.RUN_CONCEPT_INFO), s


def test_defensive_systems_and_edges_use_real_names():
    for s in coach.DEFENSIVE_SCHEMES:
        assert s in development.SCHEME_FIT and s in eras.BASE_DEFENSES
        assert set(dfn.SCHEME_CALLS[s]) <= set(dfn.ALL_CALLS), s
    for cov, edges in dfn.COV_EDGE.items():
        assert cov in dfn.COVERAGES
        assert set(edges) <= set(pb.ROUTES), (cov, set(edges) - set(pb.ROUTES))


def test_situation_plays_are_saved_for_their_situation():
    rng = random.Random(3)

    def share(cls, tag, sit):
        got = [pb.choose_pass_play("Pro Style", cls, rng=rng, sit=sit) for _ in range(3000)]
        return sum(bool(p.get(tag)) for p in got) / len(got)
    assert share("short", "rz", {"rz": True}) > 3 * share("short", "rz", {"rz": False})
    assert share("medium", "two_min", {"hurry": True}) > 3 * share("medium", "two_min", {"hurry": False})


def test_every_call_can_be_played():
    """Force each special-teams call, pass play and defensive call through whole games."""
    sys.path.insert(0, os.path.join(HERE, "tools"))
    from calibrate import make_league
    from engine import simulate_game
    teams = make_league(4)
    a, b = teams[0], teams[1]
    calls = (["st:" + n for n in stl.ALL_CALLS] + ["def:" + n for n in dfn.ALL_CALLS]
             + ["run:" + n for n in pb.RUN_CONCEPT_INFO] + list(PLAYS))
    schemes = list(coach.OFFENSIVE_SCHEMES)
    for i in range(0, len(calls), 12):
        prefs = {c: 60.0 for c in calls[i:i + 12]}
        for t in (a, b):
            t.play_prefs = prefs
            t.coach.off_scheme = schemes[(i // 12) % len(schemes)]
            for p in t.roster:
                p.injury = None
        for rules in ({}, {"dynamic_kickoff": 1}):
            simulate_game(a, b, rules=rules)


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v()
            print("ok", k)
