"""Clubs overpaying for a big season (front_office.big_year): who counts, who falls for it, what his own club is asked."""
import os
import pickle
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import pytest                                   # noqa: E402

import bidding                                  # noqa: E402
import contracts                                # noqa: E402
import front_office as fo                       # noqa: E402
import negotiation as nego                      # noqa: E402
import season                                   # noqa: E402
import worldgen                                 # noqa: E402


@pytest.fixture(scope="module")
def saved():
    random.seed(5)
    lg = worldgen.new_league(user_abbr="BUF", seed=5)
    while lg.phase != "free_agency":
        season.advance(lg)
    return pickle.dumps(lg)


@pytest.fixture
def lg(saved):
    random.seed(1)
    return pickle.loads(saved)


def give(lg, p, prod, ability):
    p.season_eval = {"year": lg.year, "prod_pct": prod, "ca_pct": ability}


def man(lg, pos="WR"):
    return max((p for p in lg.free_agents if p.position == pos), key=lambda p: p.grade)


def test_what_counts_as_a_big_year(lg):
    p = man(lg)
    give(lg, p, 0.95, 0.50)
    assert fo.big_year(lg, p) == 1.0
    give(lg, p, 0.95, 0.90)                       # a star playing like one
    assert fo.big_year(lg, p) == 0.0
    give(lg, p, 0.60, 0.20)                       # better than expected, but not good
    assert fo.big_year(lg, p) == 0.0
    give(lg, p, 0.95, 0.50)
    p.season_eval["year"] -= 1                    # old news
    assert fo.big_year(lg, p) == 0.0
    del p.season_eval                             # a rookie, or an old save
    assert fo.big_year(lg, p) == 0.0


def test_who_falls_for_it(lg):
    p = man(lg)
    give(lg, p, 0.95, 0.50)
    t = next(t for a, t in lg.teams.items() if lg.playoff_exit.get(a, -1) < 0 and a != lg.user_abbr)
    room = lg.salary_cap * 0.2
    g = fo.gm_of(t)
    g.traits["analytics"] = 0.3
    full = fo.big_year_pull(lg, t, p, room)
    assert full > 0.8
    assert fo.big_year_pull(lg, t, p, 0) == 0.0   # no money
    g.traits["analytics"] = 0.95
    assert fo.big_year_pull(lg, t, p, room) < full / 2
    g.traits["analytics"] = 0.3
    lg.playoff_exit[t.abbr] = 2
    assert fo.big_year_pull(lg, t, p, room) < full / 2


def test_offers_go_up_but_not_his_usual_price(lg):
    p = man(lg)
    value = contracts.market_value(p, lg.salary_cap)

    def tops():
        out = []
        for t in lg.teams.values():
            if t.abbr == lg.user_abbr:
                continue
            for seed in range(6):
                out += [b["top"] for q, b in fo.market_offers(lg, t, random.Random(seed)) if q is p]
        return out
    give(lg, p, 0.5, 0.5)
    before = tops()
    give(lg, p, 0.95, 0.5)
    after = tops()
    assert before and after
    assert max(after) > max(before) * 1.05
    assert max(after) < value * 2
    assert contracts.market_value(p, lg.salary_cap) == value


def test_his_own_club_is_asked_for_more(lg):
    p = max((q for q in lg.user_team.roster if q.position == "WR"), key=lambda q: q.grade)
    give(lg, p, 0.5, 0.5)
    usual = nego.demands(lg, lg.user_team, p, True, years=3)["apy"]
    give(lg, p, 0.95, 0.5)
    assert nego.demands(lg, lg.user_team, p, True, years=3)["apy"] == pytest.approx(usual * (1 + fo.BIG_YEAR_ASK), rel=0.01)


def test_it_makes_the_news(lg):
    p = man(lg)
    give(lg, p, 0.95, 0.5)
    club = next(a for a in lg.teams if a != lg.user_abbr)
    pay = contracts.market_value(p, lg.salary_cap) * 1.3
    bidding._sign(lg, p, bidding.offer(club, p, pay, 3))
    assert p.team == club and any("pay up for a big year" in n[3] and p.name in n[3] for n in lg.news)
