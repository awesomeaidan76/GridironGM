"""A traded player's signing bonus stays with the club that paid it (trades.py, negotiation.py, market.py)."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
import front_office as fo                       # noqa: E402
import market                                   # noqa: E402
import negotiation as nego                      # noqa: E402
import trades                                   # noqa: E402
from worldgen import new_league                 # noqa: E402


def setup(phase="draft"):
    random.seed(4)
    lg = new_league(user_abbr="DAL", seed=4)
    lg.phase = phase
    me = lg.user_team
    them = next(t for t in lg.teams.values() if t is not me)
    p = max((q for q in me.roster if q.position == "WR"), key=lambda q: q.ca)
    p.contract = nego.make(20_000_000, 4, lg.year, bonus=24_000_000, guaranteed=40_000_000)
    for t in (me, them):
        t.cap_carry = int(lg.salary_cap * 0.3)
    return lg, me, them, p


def test_the_bonus_stays_and_no_money_is_lost():
    for phase, now, later in (("draft", 24_000_000, 0), ("regular", 6_000_000, 18_000_000)):
        lg, me, them, p = setup(phase)
        mine, theirs, next_year = me.payroll, them.payroll, me.dead_next
        assert trades.bonus_dead(lg, [p]) == (now, later)
        expect = trades.payroll_after(lg, me, [], [p]), trades.payroll_after(lg, them, [p], [])
        trades._leave_bonus(lg, me, p)
        me.remove_player(p)
        them.add_player(p)
        assert me.payroll == mine - 20_000_000 + now and me.dead_next == next_year + later
        assert p.salary == 14_000_000 and them.payroll == theirs + 14_000_000
        assert (me.payroll, them.payroll) == expect, "the check before a deal is what happens after it"
        assert nego.bonus_left(p.contract) == 0 and nego.dead_money(p.contract, False) == p.contract["guar_left"]


def test_a_real_trade_books_it():
    lg, me, them, p = setup()
    dead = me.dead_cap
    trades.execute(lg, me, them, [p], [])
    assert p.team == them.abbr and me.dead_cap == dead + 24_000_000 and p.salary == 14_000_000


def test_an_option_year_keeps_its_pay():
    c = nego.make(5_000_000, 4, 2026, bonus=4_000_000, guaranteed=8_000_000)
    c.update(years=2, next_salary=20_000_000, option="used")
    nego.leave_behind(c)
    assert c["salary"] == 4_000_000 and c["next_salary"] == 20_000_000


def test_old_contracts_and_rookies_can_still_be_traded():
    assert nego.bonus_left({"salary": 5_000_000, "years": 3}) == 0 and nego.bonus_left(None) == 0
    nego.leave_behind(None)
    c = {"salary": 5_000_000, "years": 3}
    nego.leave_behind(c)
    assert c == {"salary": 5_000_000, "years": 3}


def test_no_trade_when_the_bonus_breaks_the_cap():
    lg, me, them, p = setup()
    me.dead_cap += me.cap_space(lg.salary_cap)               # no room, and trading him costs 4M more than keeping him
    ok, msg, *_ = trades.evaluate(lg, me, them, [p], [])
    assert not ok and "signing bonus" in msg
    assert not market._cap_ok(lg, me, [], [p])
    lg.phase = "regular"                                     # in season only this year's share counts
    assert market._cap_ok(lg, me, [], [p])


def test_clubs_weigh_the_bonus_they_would_be_charged_early():
    lg, me, them, p = setup()
    me.remove_player(p)
    them.add_player(p)
    early = fo.bonus_drag(lg, them, [p])
    assert early > 0
    them.dead_cap += max(0, them.cap_space(lg.salary_cap))
    assert fo.bonus_drag(lg, them, [p]) > early, "worse without cap room"
    lg.phase = "regular"
    assert fo.bonus_drag(lg, them, [p]) == 0
    with_bonus = trades.trade_value(p, lg, None)
    p.contract = nego.make(14_000_000, 4, lg.year)
    assert abs(trades.trade_value(p, lg, None) - with_bonus) < 1e-6, "buyers price what they would pay"


def test_the_note_names_the_dead_money():
    lg, me, them, p = setup("regular")
    note = trades.cap_note(lg, me, [], [p])
    assert "$6.0M this season and $18.0M next season" in note and "cap space" in note


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v()
            print("ok", k)
