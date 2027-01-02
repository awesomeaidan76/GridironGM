"""League revenue, the cap it sets, rollover, restructures and releases (revenue.py, negotiation.py)."""
import os
import pickle
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import capplan                               # noqa: E402
import free_agency as fa                     # noqa: E402
import front_office as fo                    # noqa: E402
import negotiation as nego                   # noqa: E402
import revenue                               # noqa: E402
from settings import settings                # noqa: E402
from worldgen import new_league              # noqa: E402

_BASE = {}


def league():
    if not _BASE:
        _BASE["lg"] = pickle.dumps(new_league(user_abbr="DAL", seed=5))
    random.seed(4)
    return pickle.loads(_BASE["lg"])


def deal(salary=20_000_000, years=4, bonus=0, guaranteed=0):
    return nego.make(salary, years, 2026, bonus, guaranteed)


def test_the_cap_comes_from_the_money():
    lg = league()
    b = revenue.books(lg)
    assert abs(revenue.cap_for(b["deal"]["pays"] + b["local"], 32) / lg.salary_cap - 1) < 1e-6
    for _ in range(30):
        cap = revenue.set_cap(lg)
        h = b["history"][-1]
        assert lg.salary_cap == cap == b["cap"] and h["total"] == h["national"] + h["local"] or abs(
            h["total"] - h["national"] - h["local"]) <= 2
        assert abs(sum(t.income["total"] for t in lg.teams.values()) / h["total"] - 1) < 1e-6
        lg.year += 1


def test_growth_averages_the_setting():
    for g in (0.0, 0.05):
        settings.set("cap_growth", g)
        try:
            lg = league()
            first = lg.salary_cap
            for _ in range(120):
                revenue.set_cap(lg)
                lg.year += 1
            assert abs((lg.salary_cap / first) ** (1 / 120) - 1 - g) < 0.004
        finally:
            settings.set("cap_growth", 0.05)


def test_same_league_same_money_and_no_effect_on_the_sim():
    a, b = league(), league()
    state = random.getstate()
    assert [revenue.set_cap(a) for _ in range(3)] == [revenue.set_cap(b) for _ in range(3)]
    assert random.getstate() == state


def test_changing_the_cap_by_hand_scales_the_money():
    lg = league()
    before = dict(revenue.books(lg), deal=dict(revenue.books(lg)["deal"]))
    lg.salary_cap *= 2
    after = revenue.books(lg)
    assert abs(after["local"] / before["local"] - 2) < 1e-6 and abs(after["deal"]["pays"] / before["deal"]["pays"] - 2) < 1e-6


def test_more_fans_more_local_money_same_national():
    lg = league()
    teams = sorted(lg.teams.values(), key=lambda t: t.fan_support)
    revenue.set_cap(lg)
    assert teams[-1].income["venue"] > teams[0].income["venue"]
    assert teams[-1].income["national"] == teams[0].income["national"]
    assert 1.05 < max(t.income["total"] for t in teams) / min(t.income["total"] for t in teams) < 1.8


def test_rollover_and_the_floor():
    lg = league()
    t = lg.user_team
    t.dead_next = 5_000_000
    room = t.cap_space(lg.salary_cap)
    revenue.close_year(lg)
    assert t.cap_carry == max(0, room) and t.dead_cap == 5_000_000 and t.dead_next == 0
    assert t.cap_limit(100) == 100 + t.cap_carry
    cap = lg.salary_cap
    t.spending = [(int(cap * 0.5), cap)] * 3          # three cheap years: the fourth has to make up for them
    assert revenue.floor_gap(lg, t) > 0
    room = t.cap_space(cap)
    gap = revenue.floor_gap(lg, t)
    revenue.close_year(lg)
    assert t.cap_carry == max(0, room - gap)
    assert revenue.floor_gap(lg, t) == 0              # a new window


def test_restructure_moves_money_but_does_not_lose_any():
    c = deal(bonus=8_000_000, guaranteed=20_000_000)
    before = sum(nego.yearly(c, 4))
    dead = nego.dead_money(c, False)
    x = nego.convertible(c, 255_000_000)
    freed = nego.restructure(c, x)
    hits = nego.yearly(c, 4)
    assert abs(sum(hits) - before) < 10 and freed == 20_000_000 - hits[0] or abs(20_000_000 - hits[0] - freed) <= 2
    assert hits[1] == hits[2] == hits[3] > 20_000_000
    assert nego.dead_money(c, False) >= dead
    assert nego.convertible(c, 255_000_000) == 0      # once a season
    nego.tick(c)
    c["years"] -= 1
    assert c["salary"] == hits[1] and "next_salary" not in c
    assert abs(nego.bonus_left(c) - (x + 8_000_000) * 3 / 4) < 5
    nego.leave_behind(c)                              # traded: his new club pays what was never bonus
    assert abs(c["salary"] - 18_000_000) < 5 and nego.bonus_left(c) == 0


def test_june_1_splits_the_dead_money_twice_a_year():
    lg = league()
    t = lg.user_team
    lg.phase = "resign"
    vets = [p for p in t.roster if not p.on_rookie_deal][:3]
    for k, p in enumerate(vets):
        p.contract = deal(bonus=12_000_000)
        total = nego.dead_money(p.contract, False)
        before = t.dead_cap, t.dead_next
        fa.release(lg, t, p, june1=True)
        now, later = t.dead_cap - before[0], t.dead_next - before[1]
        assert now + later == total
        assert (later == 9_000_000) if k < 2 else later == 0
    assert t.june_cuts == 2


def test_options_and_cpu_compliance():
    lg = league()
    t = next(x for a, x in lg.teams.items() if a != "DAL")
    lg.phase = "free_agency"
    star = max((p for p in t.roster if not p.on_rookie_deal and p.age < 28), key=lambda p: p.grade)
    star.contract = deal(60_000_000)
    kinds = {o["action"].split(":")[0] for o in capplan.money_options(lg, t, star)}
    assert kinds == {"restructure", "release"}
    t.cap_carry = 0
    lg.salary_cap = int(t.payroll * 0.93)
    fo.get_under_cap(lg, t)
    assert t.cap_space(lg.salary_cap) >= 0
    assert all(t.position_counts()[pos] >= n for pos, n in __import__("ratings").ROSTER_MINIMUM.items()
               if pos != "FB")


def test_clubs_cut_veterans_who_cost_far_more_than_they_give():
    from contracts import market_value
    lg = league()
    t = next(t for t in lg.teams.values() if t is not lg.user_team)
    lg.phase = "resign"
    safe = {p.id for p in t.roster if p.on_rookie_deal}
    vet = min((p for p in t.players_at("WR") if p.id not in safe), key=lambda p: p.ca)
    pay = int(lg.salary_cap * 0.08)
    vet.contract = nego.make(pay, 3, lg.year, bonus=int(pay * 0.4), guaranteed=int(pay * 0.6))
    vet.contract["guar_left"] = 0
    kid = next(p for p in t.roster if p.id in safe and p.contract["years"] > 0)
    kid.contract["salary"] = pay
    picked = [p for _gain, p in fo.cap_casualties(lg, t)]
    assert vet in picked and kid not in picked
    assert all(p.salary > market_value(p, lg.salary_cap) for p in picked) and len(picked) <= fo.CASUALTY_MOST
    dead, payroll = t.dead_cap, t.payroll
    fo.cut_casualties(lg, t)
    assert vet in lg.free_agents and t.dead_cap > dead and t.payroll < payroll
    assert not fo.cap_casualties(lg, t)
    vet = min((p for p in t.players_at("OT") if not p.on_rookie_deal), key=lambda p: p.ca)
    vet.contract = nego.make(pay, 3, lg.year, bonus=0, guaranteed=pay)
    assert vet not in [p for _gain, p in fo.cap_casualties(lg, t)]          # this season is guaranteed: nothing to save


def test_old_saves():
    lg = league()
    for k in ("revenue", "cap_year"):
        lg.__dict__.pop(k)
    for t in lg.teams.values():
        for k in ("cap_carry", "dead_next", "spending", "income", "june_cuts"):
            t.__dict__.pop(k, None)
    old = pickle.loads(pickle.dumps(lg))
    assert len(capplan.projected_caps(old, 5)) == 5
    old.phase = "free_agency"
    old.cap_year = old.year                          # mid-offseason: this year's change is still to come
    caps = capplan.projected_caps(old, 5)
    assert caps[0] > old.salary_cap
    revenue.close_year(old)
    assert old.cap_year == old.year + 1
