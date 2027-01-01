"""
Scheme overalls (scheme_ovr.py).

    python -m pytest tests/test_scheme_ovr.py     (or: python tests/test_scheme_ovr.py)
"""
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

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


def test_running_offenses_look_harder_for_mobile_quarterbacks():
    import front_office as fo
    lg = league()
    t = next(t for t in lg.teams.values() if t.power != "Coach-led")
    keep = t.coach.off_scheme
    qbs = [p for p in players() if p.position == "QB"]
    runner = max(qbs, key=lambda p: so.delta_for(p, "Spread Option"))
    pocket = min(qbs, key=lambda p: so.delta_for(p, "Spread Option"))
    try:
        for s in OFFENSIVE_SCHEMES:
            t.coach.off_scheme = s
            assert fo.wants_mobile_qb(t) == (s in ("Spread Option", "Pistol", "Flexbone", "Veer and Shoot")), s
        t.coach.off_scheme = "Spread Option"
        assert fo.FIT_WEIGHT < fo.scheme_weight(t, "QB") < 1.0
        assert fo.scheme_weight(t, "WR") == fo.FIT_WEIGHT      # quarterbacks only
        assert fo.fit_ca(t, runner) > 0 > fo.fit_ca(t, pocket)
        t.coach.off_scheme = "Pro Style"
        assert fo.scheme_weight(t, "QB") == fo.FIT_WEIGHT
    finally:
        t.coach.off_scheme = keep


def test_new_leagues_give_running_offenses_more_mobile_quarterbacks():
    import worldgen
    lg = league()
    t = next(iter(lg.teams.values()))
    keep = t.coach.off_scheme
    usual = lg.archetype_weights["QB"]
    before = dict(usual)

    def share(w):
        return (w["Dual Threat"] + w["Scrambler"]) / sum(w.values())
    try:
        t.coach.off_scheme = "Pro Style"
        assert worldgen.quarterback_mix(t, usual) == usual
        t.coach.off_scheme = "Spread Option"
        assert share(usual) < share(worldgen.quarterback_mix(t, usual)) < 0.75
        assert worldgen.quarterback_mix(t, None)
        assert usual == before
    finally:
        t.coach.off_scheme = keep


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)


def test_fit_moves_game_day_form_by_who_runs_the_side():
    """A share of the fit edge reaches the field, read from the system the club plays, and the slider scales it."""
    import engine
    from settings import settings
    lg = league()
    t, opp = list(lg.teams.values())[:2]
    sim = engine.GameSim(t, opp)
    p = max((p for p in t.roster if p.position == "RB"), key=lambda p: abs(so.delta(p, t)))
    keep = t.coach.off_scheme
    try:
        for scheme in ("Power Run", "Air Raid"):
            t.coach.off_scheme = scheme          # the coordinator's system where he runs the offense
            assert abs(sim._fit_form(p, t) - engine.FIT_FORM * so.delta_for(p, scheme)) < 1e-9
        assert sim._fit_form(p, t) != 0.0
        old = settings["scheme_fit_strength"]
        settings.set("scheme_fit_strength", 0.0)
        try:
            assert sim._fit_form(p, t) == 0.0
        finally:
            settings.set("scheme_fit_strength", old)
        k = next(p for p in t.roster if p.position == "K")
        assert sim._fit_form(k, t) == 0.0
    finally:
        t.coach.off_scheme = keep
