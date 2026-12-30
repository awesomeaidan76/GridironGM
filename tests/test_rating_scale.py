"""The OVR scale users read: the elite up a touch, everyone else raised, never reordering players."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import scheme_ovr                                                               # noqa: E402
from player import generate_player                                              # noqa: E402
from ratings import (OVR_ANCHORS, SHOWN_TOP, ca_from_ovr, grade_from_ca,         # noqa: E402
                     grade_from_shown, ovr_from_ca, shown_from_grade)


def test_nobody_reads_lower_and_the_elite_at_most_a_point_higher():
    for pos in OVR_ANCHORS:
        for ca in range(1, 201):
            g, v = grade_from_ca(ca, pos), ovr_from_ca(ca, pos)
            assert g <= v <= g + 1 if g >= SHOWN_TOP else g <= v <= SHOWN_TOP, (pos, ca, g, v)
            assert 1 <= v <= 99


def test_the_landmarks():
    show = lambda g: round(shown_from_grade(g))
    assert [show(g) for g in (97, 93, 90, 82, 74, 64, 55)] == [97, 94, 90, 84, 77, 71, 65]


def test_order_never_changes():
    for pos in OVR_ANCHORS:
        v = [ovr_from_ca(ca, pos) for ca in range(1, 201)]
        assert v == sorted(v)


def test_the_two_scales_convert_both_ways():
    for g in range(20, 100):
        assert abs(grade_from_shown(shown_from_grade(g)) - g) < 1e-9
    for pos in OVR_ANCHORS:
        for ovr in range(45, 87):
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
        assert scheme_ovr.scheme_ovr(p, None, 97) == 91
    finally:
        scheme_ovr.delta = old
