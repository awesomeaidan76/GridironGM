"""Situational proficiency (proficiency.py): read from existing ratings, zero on average, shown and explained."""
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import glossary                                                                    # noqa: E402
import proficiency as pf                                                           # noqa: E402
from position_fit import STARTERS                                                  # noqa: E402
from ratings import ATTRIBUTES                                                     # noqa: E402
from worldgen import new_league                                                    # noqa: E402


def _starters(seeds=(901, 902)):
    out = []
    for s in seeds:
        lg = new_league(seed=s, user_abbr="DAL")
        for t in lg.teams.values():
            for pos in pf.SITUATIONS:
                group = sorted((p for p in t.roster if p.position == pos), key=lambda p: -p.grade)
                out += group[:STARTERS.get(pos, 1)]
    return out


def test_tables_are_blends_of_existing_ratings():
    for pos, table in pf.SITUATIONS.items():
        assert len(table) >= 3, pos
        assert set(table) == set(pf.REF[pos]), pos                 # the reference is fitted for every situation
        for key, (name, weights) in table.items():
            assert abs(sum(weights.values()) - 1.0) < 1e-9, (pos, key)
            assert set(weights) <= set(ATTRIBUTES), (pos, key)
            assert name in glossary.SITUATION_DESC, name
        assert pf.READ_ONLY.get(pos, set()) <= set(table), pos
    for route, fam in pf.ROUTE_FAMILY.items():
        import playbook
        assert route in playbook.ROUTES and fam in pf.SITUATIONS["QB"], route


def test_edges_add_nothing_on_average():
    """Read against his own game and the position, every situation averages about zero among starters."""
    players = _starters()
    by = {}
    for p in players:
        for k, v in pf.edges(p).items():
            by.setdefault((p.position, k), []).append(v)
    for (pos, k), vals in by.items():
        assert abs(statistics.fmean(vals)) < (0.6 if len(vals) > 100 else 0.9), (pos, k, statistics.fmean(vals))
        assert 1.0 < statistics.pstdev(vals) < 2.6, (pos, k)         # about EDGE_PER_SD wide
        assert max(abs(v) for v in vals) <= pf.Z_CAP * pf.EDGE_PER_SD + 1e-9
    # and a player's own situations add up to about nothing too
    for p in players[:300]:
        e = pf.edges(p)
        assert abs(statistics.fmean(e.values())) < 2.0, p.name


def test_most_starters_stand_out_somewhere_and_nobody_everywhere():
    players = _starters((903,))
    some = sum(1 for p in players if any(pf.highlights(p))) / len(players)
    assert some > 0.75
    for p in players:
        good, bad = pf.highlights(p)
        assert len(good) <= 3 and len(bad) <= 2
        assert not (set(r[0] for r in good) & set(r[0] for r in bad))


def test_two_passers_with_the_same_short_accuracy_differ():
    p = next(q for q in _starters((904,)) if q.position == "QB")
    a, b = dict(p.attrs), dict(p.attrs)
    a.update(short_accuracy=90, decision_making=85, progression_reads=85, anticipation=62, throw_power=72,
             medium_accuracy=74)
    b.update(short_accuracy=90, decision_making=70, progression_reads=72, anticipation=88, throw_power=92,
             medium_accuracy=86)
    sa, sb = pf.scores(a, "QB"), pf.scores(b, "QB")
    assert sa["quick_game"] > sb["quick_game"] and sa["underneath"] > sb["underneath"]
    assert sb["outside"] > sa["outside"] and sb["anticipation"] > sa["anticipation"]


def test_words_and_engine_lookup():
    import engine
    players = _starters((905,))
    p = next(q for q in players if q.position == "WR" and pf.summary(q))
    assert pf.summary(p)[0].isupper() and ";" not in pf.summary(p)[:3]
    assert all(pf.tier(z) in ("Specialty", "Strength", "Solid", "Weakness") for z in (-3, -0.9, 0, 0.9, 2))
    sim = engine.GameSim.__new__(engine.GameSim)
    sim._prof = {}
    assert sim.prof(None, "quick_routes") == 0.0
    assert sim.prof(p, "quick_routes") == pf.edges(p)["quick_routes"]
    assert sim.prof(p, "no_such_situation") == 0.0
    assert not pf.on_field("OT", "zone_run") and pf.on_field("OT", "vs_speed")
