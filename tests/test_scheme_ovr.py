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


def test_fit_says_what_kind_of_player_he_is_not_how_good():
    """No system marks a position's better players down (or up): speed systems once marked down nine starting backs in ten."""
    for pos in ("QB", "RB", "WR", "TE", "OT", "IOL", "DT", "EDGE", "LB", "CB", "S"):
        ps = [p for p in players() if p.position == pos]
        for s in OFFENSIVE_SCHEMES if pos in so.OFF_POS else DEFENSIVE_SCHEMES:
            d = [so.delta_for(p, s) for p in ps]
            if any(d):
                assert abs(st.correlation([p.ca for p in ps], d)) < 0.35, (pos, s)
    starters = [t.depth("RB")[0] for t in league().teams.values()]
    for s in ("Flexbone", "Veer and Shoot"):
        assert 0.15 < sum(so.delta_for(p, s) < 0 for p in starters) / len(starters) < 0.75, s


def test_focus_is_the_skills_a_system_leans_on():
    air, power = so.focus("Air Raid", "RB"), so.focus("Power Run", "RB")
    assert {"catching", "short_route_running"} <= set(air) and "break_tackle" not in air
    assert "break_tackle" in power and "catching" not in power
    for pos in so.REF:
        for s in OFFENSIVE_SCHEMES if pos in so.OFF_POS else DEFENSIVE_SCHEMES:
            f = so.focus(s, pos)
            assert bool(f) == (so.weights(s, pos) is not None), (pos, s)
            assert all(0 < v <= so.FOCUS_CAP for v in f.values()) and not so.OFF_FIELD & set(f)
            if f:
                usual = so.weights(s, pos)[1]
                assert sum(usual.get(k, 0.0) * v for k, v in f.items()) < 1.01      # never worth more than the edge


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


def test_fit_shows_in_the_skills_the_system_asks_for():
    """A share of the edge reaches the field, only in those skills, read from who runs the side; the slider scales it."""
    import engine
    from settings import settings
    lg = league()
    t, opp = list(lg.teams.values())[:2]
    p = max((p for p in t.roster if p.position == "RB" and not p.ps), key=lambda p: abs(so.delta_for(p, "Air Raid")))
    keep, old = t.coach.off_scheme, settings["scheme_fit_strength"]
    try:
        for scheme in ("Power Run", "Air Raid"):
            t.coach.off_scheme = scheme          # the coordinator's system where he runs the offense
            sim = engine.GameSim(t, opp)
            got, want = sim.fit_pts[p.id], so.focus(scheme, "RB")
            assert set(got) == set(want)
            for a, share in want.items():
                assert abs(got[a] - engine.FIT_FORM * so.delta_for(p, scheme) * share) < 1e-9
        with_fit = {a: sim.e(p, a) for a in ("catching", "break_tackle")}
        edge = sim.fit_pts.pop(p.id)["catching"]
        assert abs(with_fit["catching"] - sim.e(p, "catching") - edge) < 1e-9 and edge
        assert with_fit["break_tackle"] == sim.e(p, "break_tackle")
        assert sim._fit_edges(next(p for p in t.roster if p.position == "K"), t) is None
        settings.set("scheme_fit_strength", 0.0)
        assert sim._fit_edges(p, t) is None
    finally:
        settings.set("scheme_fit_strength", old)
        t.coach.off_scheme = keep


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
