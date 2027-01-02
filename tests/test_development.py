"""
Potential and development (development.py, player.py, draft.py and what clubs make of them).

    python -m pytest tests/test_development.py     (or: python tests/test_development.py)
"""
import copy
import math
import os
import pickle
import random
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import development as dev                        # noqa: E402
import draft                                     # noqa: E402
import front_office as fo                        # noqa: E402
import trades                                    # noqa: E402
from contracts import market_value               # noqa: E402
from player import dev_speed_word, generate_player   # noqa: E402
from ratings import ATHLETIC_ATTRS, PHYSICAL_ATTRS, ca_from_ovr, ovr_from_ca   # noqa: E402
from worldgen import new_league                  # noqa: E402

_LG = None


def league():
    global _LG
    if _LG is None:
        _LG = new_league(user_abbr="DAL", seed=31)
    return _LG


def prospect(ovr=60, pot=90, pos="WR", age=21, rate=1.0, work=55, profile="Normal"):
    p = generate_player(pos, age, int(ca_from_ovr(ovr, pos)), pa=int(round(ca_from_ovr(pot, pos))))
    p.set_profile(profile)
    p.curve_shift = (0.0, 0.0)
    p.hidden.update(work_rate=work, ambition=50)
    p.scout_noise = (0.0, 0.0)
    p.injury_history = []
    p.morale, p.reputation, p.years_pro = 65, 10, 1
    p.set_dev_rate(rate)
    return p


def career(p, team, share=1.0, missed=0, until=30):
    """Develop him to an age with a fixed share of the snaps; returns his OVR each year."""
    out, year = [p.ovr], 2026
    while p.age < until:
        p.last_season_gp, p.last_season_gs = 17, int(round(17 * share))
        if missed:
            p.injury_history.append((year, "Knee", missed))
        p.years_pro += 1
        p.age += 1
        dev.develop(p, team, year)
        out.append(p.ovr)
        year += 1
    return out


def mean_peak(n=60, share=1.0, missed=0, team=None, **kw):
    random.seed(9)
    team = team or league().teams["BUF"]
    return st.mean(max(career(prospect(**kw), team, share, missed)) for _ in range(n))


def draft_classes(n=12):
    random.seed(4)
    lg = copy.copy(league())
    out = []
    for _ in range(n):
        out += draft.generate_class(lg)
    return [p for p in out if p.position not in ("K", "P", "FB")]


def test_prospects_with_one_rating_have_different_ceilings():
    v = sorted(p.pot for p in draft_classes() if 56 <= p.ovr <= 61)
    assert len(v) > 100
    lo, hi = v[len(v) // 10], v[9 * len(v) // 10]
    assert hi - lo >= 13, (lo, hi)                   # a 60 with room and a 60 without it both exist
    assert v[-1] >= 88 and v[0] <= 62


def test_potential_separates_careers():
    high, low = mean_peak(ovr=60, pot=90), mean_peak(ovr=60, pot=65)
    assert high - low >= 12, (high, low)


def test_no_catching_up():
    """A slow developer who sits runs out of years; a quick one who plays gets there."""
    slow = mean_peak(ovr=60, pot=85, rate=0.6, share=0.1)
    quick = mean_peak(ovr=60, pot=85, rate=1.5, share=1.0)
    assert quick - slow >= 7, (quick, slow)


def test_every_circumstance_matters():
    kw = dict(ovr=60, pot=85)
    assert mean_peak(work=90, **kw) > mean_peak(work=15, **kw) + 1.5
    assert mean_peak(share=1.0, **kw) > mean_peak(share=0.0, **kw) + 1.5
    assert mean_peak(**kw) > mean_peak(missed=12, **kw) + 2
    good, bad = copy.deepcopy(league().teams["BUF"]), copy.deepcopy(league().teams["BUF"])
    for team, v in ((good, 18), (bad, 3)):
        team.facilities = v
        for s in list(team.staff.values()) + [team.coach]:
            for k in ("development",):
                if isinstance(getattr(s, "ratings", None), dict) and k in s.ratings:
                    s.ratings[k] = v
                elif hasattr(s, k):
                    setattr(s, k, v)
    p = prospect(**kw)
    a = dev.yearly_change(p, good, 17, 17, 2026, detail=True)[1]
    b = dev.yearly_change(p, bad, 17, 17, 2026, detail=True)[1]
    assert a > b * 1.25, (a, b)


def test_careers_differ():
    """The same prospect can beat his ceiling, reach it, fall short, bust, and stall for a year."""
    random.seed(3)
    team = league().teams["BUF"]
    runs = []
    for _ in range(250):
        p = prospect(ovr=60, pot=82, rate=math.exp(random.gauss(0, 0.35)), work=random.randint(20, 90))
        runs.append(career(p, team, share=random.random()))
    peaks = [max(r) - 82 for r in runs]
    n = len(peaks)
    assert sum(d >= 3 for d in peaks) / n >= 0.04
    assert sum(-4 < d < 4 for d in peaks) / n >= 0.15
    assert sum(d <= -10 for d in peaks) / n >= 0.12
    steps = [b - a for r in runs for a, b in zip(r[:5], r[1:6])]
    assert 0.05 <= sum(s <= 0 for s in steps) / len(steps) <= 0.45      # a lost year happens, not always
    ages = [21 + r.index(max(r)) for r in runs]
    assert len(set(ages)) >= 5


def test_late_bloomer_gets_growing_years():
    p = prospect(ovr=66, pot=67, age=28)
    assert p.years_to_peak() == 0
    p.bloom_late(2.0)
    assert abs(p.years_to_peak() - 2.0) < 0.05
    grow, prime, _ = p.curve()
    assert prime >= grow and p.development_stage() == "Developing"


def test_a_bad_year_costs_technique_not_speed():
    random.seed(1)
    p = prospect(ovr=66, pot=80)
    before = dict(p.attrs)
    dev._apply_ca_change(p, p.ca - 8)
    p.recalc()
    for a in set(ATHLETIC_ATTRS) | set(PHYSICAL_ATTRS):
        assert p.attrs[a] == before[a], a
    assert sum(p.attrs.values()) < sum(before.values())


def test_grown_players_have_the_same_mix_of_skills_as_new_ones():
    """Growth must not follow the rating formula: that made every generation more lopsided (a back who can't
    catch, a quarterback with perfect touch) and passing climbed for 20 seasons."""
    random.seed(11)
    for pos, skills in (("QB", ("short_accuracy", "decision_making")), ("RB", ("short_route_running",)),
                        ("LB", ("awareness", "anticipation"))):
        made, grown = [], []
        for _ in range(60):
            p = prospect(ovr=62, pot=92, pos=pos)
            for _year in range(5):
                p.age += 1
                dev._apply_ca_change(p, p.ca + 6)
                p.recalc()
            grown.append(p)
            made += [generate_player(pos, p.age, p.ca, youth=False) for _ in range(3)]
        for k in skills:
            gap = st.mean(p.attrs[k] for p in grown) - st.mean(p.attrs[k] for p in made)
            assert abs(gap) < 6, (pos, k, round(gap, 1))


def test_projection_stays_between_rating_and_ceiling():
    prev = 0
    for rate in (0.5, 1.0, 2.0):
        p = prospect(ovr=60, pot=88, rate=rate)
        v = dev.projected_peak(p)
        assert p.ca < v < p.pa and v > prev
        prev = v
    old = prospect(ovr=80, pot=80, age=31)
    assert dev.projected_peak(old) == old.ca


def test_clubs_pay_for_potential():
    lg = league()
    team = lg.teams["BUF"]
    random.seed(2)
    a, b = prospect(ovr=74, pot=92, age=22), prospect(ovr=74, pot=76, age=22)
    b.attrs, b.archetype = dict(a.attrs), a.archetype
    b.recalc()
    a.team = b.team = "DAL"
    assert abs(a.ca - b.ca) <= 1
    assert trades.trade_value(a, lg, team) > trades.trade_value(b, lg, team) * 1.4
    assert market_value(a, lg.salary_cap) > market_value(b, lg.salary_cap) * 1.05
    needs = fo.needs(team)
    assert fo.board_value(lg, team, a, needs, a.ca, a.pa) > fo.board_value(lg, team, b, needs, b.ca, b.pa) + 4
    # and for development speed, as far as their own staff can see it
    a.team = "BUF"
    a.years_pro = 2
    slow = trades.trade_value(a, lg, team)
    a.set_dev_rate(1.9)
    assert trades.trade_value(a, lg, team) > slow


def test_market_value_does_not_leak_the_hidden_ceiling():
    """Two players the scouts read the same cost the same: only the scouted range is priced."""
    p = prospect(ovr=74, pot=88, age=22)
    v = market_value(p, 255_000_000)
    p.set_dev_rate(2.0)
    assert market_value(p, 255_000_000) == v


def test_trend_words():
    p = prospect(ovr=66, pot=85, age=23)
    p.ca_history = {}
    assert dev.trend(p, 2030)[0] == "New"
    p.ca_history = {2028: p.ca - 20, 2029: p.ca - 8}
    assert dev.trend(p, 2030)[2] == 1
    p.ca_history = {2028: p.ca, 2029: p.ca}
    assert dev.trend(p, 2030)[0] == "Stalled"
    p.ca_history = {2028: p.ca + 12, 2029: p.ca + 6}
    assert dev.trend(p, 2030)[0] == "Slipping"


def _veteran(age, form, pos="QB", seed_work=55):
    """An established player after a season that went as `form` says (his production percentile)."""
    p = prospect(ovr=75, pot=75, pos=pos, age=age, work=seed_work)
    p.pa = p.ca
    p.season_eval = {"year": 2026, "prod_pct": form, "ca_pct": 0.5}
    return p


def _swings(age, form):
    return _chances(_veteran(age, form))


def _chances(p, n=6000):
    random.seed(4)
    v = [dev.veteran_swing(p, 2026) for _ in range(n)]
    return sum(x > 0 for x in v) / n, sum(x < 0 for x in v) / n, sum(v) / n


def test_veterans_can_leap_or_drop_and_the_season_tilts_it():
    good, average, bad = (_swings(31, f) for f in (0.95, 0.5, 0.05))
    assert good[0] > average[0] > bad[0] > 0 and good[1] < average[1] < bad[1]
    assert good[2] > 0 > bad[2]
    assert -1.0 < average[2] < 0.3                      # an ordinary season: no free growth
    p, star = _veteran(31, 0.5), _veteran(31, 0.5)
    star._ca = int(ca_from_ovr(93, "QB"))
    assert _chances(star)[1] > 1.8 * _chances(p)[1]     # hard to stay on top
    assert _swings(38, 0.5)[0] < average[0]             # rarer the older he gets
    assert _swings(24, 0.95) == (0, 0, 0)               # young players have breakouts instead


def test_a_leap_past_his_prime_raises_his_rating_and_ceiling():
    old = dev.veteran_swing
    try:
        dev.veteran_swing = lambda p, y: 18.0
        p = _veteran(36, 0.9)
        before = p.ovr
        _, _, note = dev.develop(p, None, 2026)
        assert note == "leap" and 6 <= p.ovr - before <= 10 and p.pa >= p.ca
        dev.veteran_swing = lambda p, y: -18.0
        p = _veteran(31, 0.1)
        before = p.ovr
        _, _, note = dev.develop(p, None, 2026)
        assert note == "drop" and p.ovr <= before - 5
    finally:
        dev.veteran_swing = old


def test_potential_shows_as_the_top_of_the_scouted_range():
    p = prospect(ovr=62, pot=84)
    lo, hi = p.scouted_pot_range(10)
    assert lo < hi and p.shown_pot(10) == hi


def test_old_saves_get_a_stable_speed():
    p = prospect()
    p.__dict__.pop("dev_speed_rate", None)
    p.__dict__.pop("_dev_profile", None)
    q = pickle.loads(pickle.dumps(p))
    assert "dev_speed_rate" not in q.__dict__
    assert p.dev_rate() == q.dev_rate() and 0.5 <= q.dev_rate() <= 2.0
    assert q.dev_speed() == dev_speed_word(q.dev_rate())
    dev.develop(q, None, 2026)
    assert 1 <= ovr_from_ca(q.ca, q.position) <= 99


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
