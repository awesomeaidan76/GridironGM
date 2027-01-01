"""
Vacation mode (vacation.py): the user's staff runs his club during a multi-week sim.

    python -m pytest tests/test_vacation.py     (or: python tests/test_vacation.py)
"""
import copy
import os
import pickle
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import free_agency as fa                          # noqa: E402
import market                                     # noqa: E402
import season                                     # noqa: E402
import vacation                                   # noqa: E402
from position_fit import STARTERS                 # noqa: E402
from settings import settings                     # noqa: E402
from worldgen import new_league                   # noqa: E402

_PICKLE = None


def league():
    """A fresh copy of the same league in week 3, with the user in charge of a club."""
    global _PICKLE
    if _PICKLE is None:
        random.seed(5)
        lg = new_league(user_abbr="NOL", seed=5)
        while lg.phase != "regular":
            season.advance(lg)
        season.advance(lg)
        season.advance(lg)
        lg.trade_offers = []
        _PICKLE = pickle.dumps(lg)
    random.seed(9)
    return pickle.loads(_PICKLE)


def step(lg):
    snap = season.sim_snapshot(lg)
    season.advance(lg)
    return season.sim_stop_reason(lg, snap)


def hurt(p, weeks=9):
    p.injury = {"name": "Test fracture", "weeks": weeks, "tier": "major"}


def offer(lg, target, give):
    club = next(t for t in lg.teams.values() if t.abbr != lg.user_abbr)
    o = {"from": club.abbr, "give": [market._ref(a) for a in give(club)], "get": [target.id],
         "expires": market._clock(lg) + 2, "made": "now"}
    lg.trade_offers.append(o)
    return o


def test_old_saves_have_defaults():
    lg = league()
    for k in ("vacation", "vacation_prefs", "vacation_last"):
        lg.__dict__.pop(k, None)
    old = pickle.loads(pickle.dumps(lg))
    assert old.vacation is None and old.vacation_prefs is None and not old.user_team.vacation
    assert vacation.prefs(old) == {"staff": True, "trades": "stop"}


def test_staff_covers_injuries_without_stopping():
    lg = league()
    team = lg.user_team
    team.auto_sort_all()
    qb = team.depth("QB")[0]
    vacation.begin(lg, staff=True, trades="reject")
    hurt(qb)
    for _ in range(4):
        assert step(lg) is None
        assert fa.active_count(team) == settings["roster_size"]
        assert all(len(team.depth(s)) >= n for s, n in STARTERS.items() if s in ("QB", "WR", "CB", "OT", "K", "P"))
    assert qb.ir and team.depth("QB")[0] is not qb
    s = vacation.end(lg)
    assert any(qb.name in line for line in s["roster"]) and any(line.startswith("QB:") for line in s["depth"])
    assert len(s["games"]) in (3, 4)              # a bye is possible
    assert vacation.summary_text(s)


def test_a_poor_starter_can_lose_his_job_only_while_away():
    lg = league()
    team = lg.user_team
    team.auto_sort_all()
    order = team.depth_overrides["WR"]
    team.depth_overrides["WR"] = order[::-1]       # his worst receivers start
    worst = team.depth("WR")[0]
    season.advance(lg)
    assert team.depth("WR", include_injured=True)[0] is worst, "at home nobody touches his chart"
    vacation.begin(lg)
    assert team.depth("WR")[0] is not worst
    vacation.end(lg)
    assert team.depth("WR")[0] is not worst        # the staff's order stays...
    assert vacation.restore_chart(lg)
    assert team.depth("WR", include_injured=True)[0] is worst   # ...until he takes his own back
    assert not vacation.restore_chart(lg)


def test_locked_players_keep_their_places():
    lg = league()
    team = lg.user_team
    team.auto_sort_all()
    team.depth_overrides["WR"] = team.depth_overrides["WR"][::-1]
    first = team.depth("WR", include_injured=True)[0]
    team.depth_locks = {"WR": [first.id]}
    vacation.begin(lg)
    assert team.depth("WR", include_injured=True)[0] is first
    vacation.end(lg)
    assert team.depth_locks == {"WR": [first.id]}
    assert team.depth("WR", include_injured=True)[0] is first


def test_automatic_charts_stay_automatic():
    lg = league()
    team = lg.user_team
    team.depth_auto = True
    plan = {"ids": [team.roster[-1].id], "eqb": None}
    team.inactive_plan = copy.deepcopy(plan)
    before = copy.deepcopy(team.depth_overrides)
    vacation.begin(lg)
    assert team.inactive_plan is None
    s = vacation.end(lg)
    assert team.depth_auto and team.depth_overrides == before and team.inactive_plan == plan
    assert s["saved"] is None


def test_the_club_is_handed_back():
    lg = league()
    team = lg.user_team
    vacation.begin(lg)
    assert team.staff_run
    vacation.end(lg)
    assert lg.vacation is None and not team.staff_run and team.vac_places is None
    assert team.cpu_starters is None and team.cpu_oop is None and team.cpu_role is None
    assert vacation.end(lg) is None


def test_trade_choices():
    lg = league()
    old = offer(lg, lg.user_team.roster[0], lambda c: c.roster[:1])
    # an offer he already knew about is left for him
    vacation.begin(lg, trades="reject")
    assert vacation.handle_offers(lg) is None and old in lg.trade_offers
    offer(lg, lg.user_team.roster[1], lambda c: c.roster[:1])
    assert vacation.handle_offers(lg) is None and lg.trade_offers == [old]
    assert len(vacation.end(lg)["offers"]) == 1
    # stop: the offer waits for him, and stops the sim once
    vacation.begin(lg, trades="stop")
    new = offer(lg, lg.user_team.roster[1], lambda c: c.roster[:1])
    assert "trade offer" in vacation.handle_offers(lg) and new in lg.trade_offers
    assert vacation.handle_offers(lg) is None
    vacation.end(lg)


def test_staff_judge_offers():
    lg = league()
    team = lg.user_team
    starters = team.starter_ids()
    depth = min((p for p in team.roster if p.id not in starters and not p.ps and p.position == "WR"),
                key=lambda p: p.ca)
    qb = team.depth("QB")[0]
    best = lambda c: sorted(c.roster, key=lambda p: -p.ca)[:1]      # noqa: E731
    worst = lambda c: sorted(c.roster, key=lambda p: p.ca)[:1]      # noqa: E731
    assert vacation.judge_offer(lg, offer(lg, depth, best))[0]
    assert not vacation.judge_offer(lg, offer(lg, max(team.roster, key=lambda p: p.ca), worst))[0]
    assert not vacation.judge_offer(lg, offer(lg, qb, best))[0]


def test_accepted_trade_leaves_a_legal_roster():
    lg = league()
    team = lg.user_team
    starters = team.starter_ids()
    accepted = 0
    vacation.begin(lg, trades="accept")
    for _ in range(40):
        market.maybe_offer_user(lg, chance=1.0)
        n = len(lg.vacation["offers"])
        vacation.handle_offers(lg)
        for line in lg.vacation["offers"][n:]:
            accepted += line.startswith("Accepted")
        assert fa.active_count(team) == settings["roster_size"] or accepted == 0
        assert not lg.trade_offers
    s = vacation.end(lg)
    assert len(s["offers"]) >= 5 and starters


def test_staff_left_out():
    """Without the staff a sim is what it always was: his chart untouched, stops on a hurt starter."""
    lg = league()
    team = lg.user_team
    team.auto_sort_all()
    before = copy.deepcopy(team.depth_overrides)
    vacation.begin(lg, staff=False, trades="reject")
    assert not team.vacation and team.depth_overrides == before
    snap = season.sim_snapshot(lg)
    hurt(team.depth("WR")[0])
    old = settings["sim_stop_injury"]
    settings.set("sim_stop_injury", True)
    try:
        assert "is out" in (season.sim_stop_reason(lg, snap) or "")
    finally:
        settings.set("sim_stop_injury", old)
    vacation.end(lg)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
