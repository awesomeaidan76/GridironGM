"""The OVR scale users read: 90+ kept for the truly elite, everyone below the stars raised, never reordering players."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
import talent_probe                                                             # noqa: E402
import scheme_ovr                                                               # noqa: E402
from player import generate_player                                              # noqa: E402
from ratings import (ELITE_GRADE, FIELD_ANCHORS, OVR_ANCHORS, SHOWN_TOP, ca_from_ovr, grade_from_ca, play_grade_from_ca,   # noqa: E402
                     grade_from_shown, ovr_from_ca, shown_from_grade)


def test_only_the_elite_read_90_and_players_below_the_stars_read_higher_than_their_grade():
    for pos in OVR_ANCHORS:
        for ca in range(1, 201):
            g, v = grade_from_ca(ca, pos), ovr_from_ca(ca, pos)
            assert g - 2 <= v <= g + 1 if g >= 86 else g <= v, (pos, ca, g, v)
            assert (v < SHOWN_TOP) if g < ELITE_GRADE - 1 else (v >= SHOWN_TOP or g <= ELITE_GRADE + 0.5)
            assert 1 <= v <= 99


def test_the_landmarks():
    show = lambda g: round(shown_from_grade(g))
    assert [show(g) for g in (99, 97, 95, 92, 82, 74, 64, 55)] == [99, 97, 95, 91, 83, 77, 71, 65]


def test_order_never_changes():
    for pos in OVR_ANCHORS:
        v = [ovr_from_ca(ca, pos) for ca in range(1, 201)]
        assert v == sorted(v)


def test_every_position_can_reach_99():
    for pos in OVR_ANCHORS:
        assert ovr_from_ca(200, pos) == 99
        assert ovr_from_ca(200, pos) > ovr_from_ca(180, pos) or pos == "FB"


def test_only_the_top_quarter_of_quarterbacks_is_raised():
    mu, sd = OVR_ANCHORS["QB"]
    assert grade_from_ca(mu, "QB") == 74                  # an average starter reads as before
    assert grade_from_ca(mu + 0.6 * sd, "QB") == 79       # so does one just inside the top third
    # further up he stands above a player as far ahead of his own position
    m, d = OVR_ANCHORS["OT"]
    assert grade_from_ca(mu + 1.5 * sd, "QB") >= grade_from_ca(m + 1.5 * d, "OT") + 3


def test_field_formulas_keep_the_scale_they_were_tuned_on(monkeypatch):
    """Target shares, expected game grades and star drops must not follow a refit of how players are rated."""
    before = {(pos, ca): play_grade_from_ca(ca, pos) for pos in OVR_ANCHORS for ca in range(1, 201)}
    for pos, (mu, _) in FIELD_ANCHORS.items():
        assert before[pos, round(mu)] == 74
        monkeypatch.setitem(OVR_ANCHORS, pos, (mu + 20, 10.0))
    assert before == {(pos, ca): play_grade_from_ca(ca, pos) for pos, ca in before}


def test_the_talent_probe_refits_a_position_that_runs_high():
    """Give every position the same standing but rate running backs too high: the fit brings them back in line."""
    random.seed(3)
    leagues = [[{p: sorted((OVR_ANCHORS[p][0] + 10 + OVR_ANCHORS[p][1] * random.gauss(0, 0.8)
                            for _ in range(n * 32)), reverse=True) for p, n in talent_probe.JOBS.items()}
                for _ in range(6)]]
    for s in leagues[0]:
        s["RB"] = [min(200, c + 15) for c in s["RB"]]
    new = talent_probe.fit(leagues)
    assert new["RB"][0] - OVR_ANCHORS["RB"][0] >= 10
    assert talent_probe.uneven(leagues, new) < talent_probe.uneven(leagues, OVR_ANCHORS) / 2


def test_the_two_scales_convert_both_ways():
    for g in range(20, 100):
        assert abs(grade_from_shown(shown_from_grade(g)) - g) < 1e-9
    for pos in OVR_ANCHORS:
        for ovr in range(45, 99):
            assert abs(ovr_from_ca(ca_from_ovr(ovr, pos), pos) - ovr) <= 1


def test_scheme_edge_moves_depth_players_on_the_same_slope():
    random.seed(1)
    p = generate_player("WR", 25, 100)
    old = scheme_ovr.delta
    try:
        scheme_ovr.delta = lambda player, team: 0.0
        assert scheme_ovr.scheme_ovr(p, None) == p.ovr
        scheme_ovr.delta = lambda player, team: -6.0
        assert -6 < scheme_ovr.scheme_ovr(p, None, 60) - 60 < 0
        assert scheme_ovr.scheme_ovr(p, None, 97) == 89
    finally:
        scheme_ovr.delta = old
