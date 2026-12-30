"""
Scheme overalls (scheme_ovr.py).

    python -m pytest tests/test_scheme_ovr.py     (or: python tests/test_scheme_ovr.py)
"""
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import scheme_ovr as so                          # noqa: E402
from coach import OFFENSIVE_SCHEMES, DEFENSIVE_SCHEMES   # noqa: E402
from development import SCHEME_FIT               # noqa: E402
from player import ARCHETYPES                    # noqa: E402
from worldgen import new_league                  # noqa: E402

_LG = None


def league():
    global _LG
    if _LG is None:
        _LG = new_league(seed=21)
    return _LG


def players():
    return [p for t in league().teams.values() for p in t.roster]


def test_every_system_has_fit_lists_of_real_roles():
    roles = {r for v in ARCHETYPES.values() for r in v}
    for s in list(OFFENSIVE_SCHEMES) + list(DEFENSIVE_SCHEMES):
        assert s in SCHEME_FIT, s
        assert (SCHEME_FIT[s]["+"] | SCHEME_FIT[s]["-"]) <= roles, s


def test_fit_is_centred_and_bounded():
    for pos in ("QB", "RB", "WR", "TE", "OT", "IOL", "DT", "EDGE", "LB", "CB", "S"):
        schemes = OFFENSIVE_SCHEMES if pos in so.OFF_POS else DEFENSIVE_SCHEMES
        d = [so.delta_for(p, s) for p in players() if p.position == pos for s in schemes]
        assert abs(st.mean(d)) < 1.0, (pos, st.mean(d))      # no system marks a whole position down
        assert max(d) <= so.MAX_UP and min(d) >= -so.MAX_DOWN


def test_receiving_back_fits_air_raid_better_than_power_run():
    rbs = [p for p in players() if p.position == "RB" and p.archetype == "Receiving Back" and p.ovr >= 70]
    assert rbs
    for p in rbs:
        assert so.delta_for(p, "Air Raid") > so.delta_for(p, "Power Run")
    power = [p for p in players() if p.position == "RB" and p.archetype == "Power Back" and p.ovr >= 70]
    assert st.mean(so.delta_for(p, "Power Run") for p in power) > st.mean(so.delta_for(p, "Air Raid") for p in power)


def test_kickers_and_free_agents_read_their_ovr():
    lg = league()
    k = next(p for p in players() if p.position == "K")
    assert so.scheme_ovr(k, lg.teams[k.team]) == k.ovr
    fa = lg.free_agents[0]
    assert so.scheme_ovr(fa, None) == fa.ovr


def test_follows_the_club_system_and_attribute_changes():
    lg = league()
    p = next(p for p in players() if p.position == "RB" and p.archetype == "Receiving Back")
    t = lg.teams[p.team]
    keep = t.coach.off_scheme
    t.coach.off_scheme = "Power Run"
    low = so.scheme_ovr(p, t)
    t.coach.off_scheme = "Air Raid"
    high = so.scheme_ovr(p, t)
    t.coach.off_scheme = keep
    assert high > low
    before = so.delta_for(p, "Air Raid")
    p.attrs["catching"] = max(1, p.attrs["catching"] - 25)
    p.recalc()
    assert so.delta_for(p, "Air Raid") < before


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
