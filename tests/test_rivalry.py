"""Rivalries, games against an old club, and GMs' grudges (rivalry.py, front_office.deal_ask)."""
import os
import pickle
import random
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import pytest                                   # noqa: E402

import front_office as fo                       # noqa: E402
import league                                   # noqa: E402
import market                                   # noqa: E402
import rivalry                                  # noqa: E402
import season                                   # noqa: E402
import trades                                   # noqa: E402
import worldgen                                 # noqa: E402


@pytest.fixture(scope="module")
def saved():
    random.seed(5)
    lg = worldgen.new_league(user_abbr="BUF", seed=5)
    while lg.week < 4:
        season.advance(lg)
    return pickle.dumps(lg)


@pytest.fixture
def lg(saved):
    random.seed(1)
    return pickle.loads(saved)


def div_rival(lg, abbr="BUF"):
    c, d = lg.division_of(abbr)
    return next(a for a in lg.structure[c][d] if a != abbr)


def outsider(lg, abbr="BUF"):
    return next(a for a in lg.teams if not rivalry.same_division(lg, a, abbr) and a != abbr)


def game(a, b, x, y, playoff=None, week=5, stats=None):
    w = a if x > y else b if y > x else None
    return SimpleNamespace(home=a, away=b, home_score=x, away_score=y, playoff=playoff, week=week, season=2030, winner=w,
                           loser=None if w is None else b if w == a else a, player_stats=stats or {},
                           opponent=lambda t: b if t == a else a, score_of=lambda t: x if t == a else y)


def test_series_matches_the_results_played(lg):
    last = {}
    for w in sorted(lg.results):
        for g in lg.results[w]:
            last[rivalry.key(g.home, g.away)] = g
    for k, g in last.items():
        assert rivalry.pair(lg, *k)["last"][2] == g.winner
    assert sum(len(w) for w in lg.results.values()) == sum(sum(r["w"].values()) + r["t"] for r in lg.rivals.values())


def test_old_save_gets_the_same_series(lg):
    new = {k: (r["w"], r["t"], r["last"]) for k, r in lg.rivals.items()}
    state = lg.__getstate__()
    for k in ("rivals", "rival_since", "trade_log"):
        state.pop(k)
    old = league.League.__new__(league.League)
    old.__setstate__(state)
    assert old.rival_since is None and old.trade_log == []
    rivalry.ensure(old)
    assert {k: (r["w"], r["t"], r["last"]) for k, r in old.rivals.items()} == new
    for t in old.teams.values():                 # people from before the feature
        t.coach.__dict__.pop("faced_old", None)
        for p in t.roster:
            p.__dict__.pop("left", None)
    assert rivalry.preview(old, "BUF", div_rival(old))
    season.advance(old)


def test_rivalries_grow_with_what_is_at_stake_and_cool(lg):
    a, b = "BUF", outsider(lg)
    lg.rivals.pop(rivalry.key(a, b), None)
    rivalry.record(lg, game(a, b, 30, 3))
    blowout = rivalry.heat(lg, a, b)
    rivalry.record(lg, game(a, b, 20, 17))
    close = rivalry.heat(lg, a, b) - blowout
    rivalry.record(lg, game(b, a, 20, 17, playoff="Conference Championship"))
    final = rivalry.heat(lg, a, b) - blowout - close
    assert blowout < close < final
    for _ in range(4):
        rivalry.record(lg, game(a, b, 27, 24, playoff="Divisional Round"))
    assert rivalry.heat(lg, a, b) >= rivalry.HEATED and rivalry.heat(lg, a, b) <= 100
    assert rivalry.series_text(lg, a, b) == rivalry.series_text(lg, b, a) == f"{a} lead 6-1"
    hot = rivalry.heat(lg, a, b)
    news = rivalry.season_end(lg)
    assert any("A rivalry has grown" in text for _abbr, text in news)
    assert not any("A rivalry has grown" in text for _abbr, text in rivalry.season_end(lg))
    for _ in range(30):
        rivalry.season_end(lg)
    assert rivalry.heat(lg, a, b) < 12 < hot
    assert rivalry.heat(lg, "BUF", div_rival(lg)) > 12        # division opponents never become strangers


def test_recording_a_game_leaves_the_sim_random_numbers_alone(lg):
    random.seed(9)
    before = random.getstate()
    rivalry.record(lg, game("BUF", outsider(lg), 20, 17))
    rivalry.after_games(lg, [lg.results[3][0]])
    rivalry.preview(lg, "BUF", div_rival(lg))
    rivalry.season_end(lg)
    fo.review_trades(lg)
    assert random.getstate() == before


def test_division_opponents_ask_more_and_trade_less(lg):
    me, near, far = lg.user_team, lg.teams[div_rival(lg)], lg.teams[outsider(lg)]
    assert 0.04 <= fo.deal_ask(lg, near, me) <= 0.12 and fo.deal_ask(lg, far, me) == 0.0
    assert fo.deal_ask(lg, me, near) == 0.0                              # the user sets his own price
    assert fo.deal_odds(lg, near, me) < 0.5 * fo.deal_odds(lg, far, me)
    assert "more" in fo.stance(lg, near, me)[0] and not fo.stance(lg, far, me)


def test_the_extra_price_is_what_turns_a_deal_down(lg, monkeypatch):
    me, club = lg.user_team, lg.teams[outsider(lg)]
    get = [max((p for p in club.roster if 70 <= p.grade <= 78), key=lambda p: p.grade)]
    monkeypatch.setattr(trades, "package_values", lambda *_a: (100.0 * 1.10 * fo.demand(club) + 2.0, 100.0))
    give = [next(p for p in me.roster if p.position == get[0].position)]
    assert trades.evaluate(lg, me, club, give, get)[0]
    fo.remember(lg, club, me, 90, "you fleeced him")
    ok, msg, _, _ = trades.evaluate(lg, me, club, give, get)
    assert not ok and "more from you" in msg
    assert not any(w in msg for w in ("accept", "deadline", "playoffs", "cap", "roster", "own"))    # market.accept_offer reads these


def test_grudges_fade_and_follow_the_man(lg):
    me, club, other = lg.user_team, lg.teams[outsider(lg)], lg.teams[div_rival(lg)]
    fo.remember(lg, club, me, 40, "one")
    fo.remember(lg, club, other, 40, "two")
    assert fo.grudge(lg, club, me) == 40 and fo.grudge(lg, club, other) == 40
    assert not fo.remember(lg, me, club, 40, "the user remembers for himself")
    other.gm.name = "Somebody New"
    assert fo.grudge(lg, club, other) == pytest.approx(12)                # the man he blamed is gone
    fo.review_trades(lg)
    assert fo.grudge(lg, club, me) == pytest.approx(28)
    for _ in range(8):
        fo.review_trades(lg)
    assert fo.grudge(lg, club, me) == 0 and club.gm.memory == []


def test_gms_look_back_on_their_trades(lg):
    me, club = lg.user_team, lg.teams[outsider(lg)]
    lg.trade_log = []
    star, flop = (pick((p for p in t.roster if p.age <= 27 and p.position == "WR"), key=lambda p: p.grade)
                  for t, pick in ((club, min), (me, max)))          # a flop good enough that his new club keeps him
    trades.execute(lg, me, club, [flop], [star, ("pick", lg.year + 1, 2, club.abbr)])
    assert lg.trade_log[0]["gave"][1][1] == ["pick", lg.year + 1, 2, club.abbr]
    lg.trade_log[0]["gave"][0][0][2] = max(80, flop.grade + 10)                # he was good when they got him
    lg.trade_log[0]["gave"][1][0][2] = 60.0
    star._ca = max(p.ca for t in lg.teams.values() for p in t.roster)
    fo.review_trades(lg)
    assert not club.gm.memory                                            # not before a season has passed
    lg.year += 1
    fo.review_trades(lg)
    why = " / ".join(m["why"] for m in club.gm.memory)
    assert star.name in why and flop.name in why
    n = len(club.gm.memory)
    fo.review_trades(lg)
    assert len(club.gm.memory) <= n                                      # each player stings once
    lg.year += 2
    fo.review_trades(lg)
    assert lg.trade_log == []


def test_going_back_to_an_old_club(lg):
    me, opp = lg.user_team, lg.teams[outsider(lg)]
    p = max((x for x in opp.roster if not x.is_injured), key=lambda x: x.grade)
    trades.execute(lg, me, opp, [], [p])
    assert p.left["club"] == opp.abbr and p in rivalry.going_back(lg, me, opp.abbr)
    assert any(p.name in line and "traded him" in line for line in rivalry.preview(lg, me.abbr, opp.abbr))
    line = {"rec": 9, "rec_yds": 160, "rec_td": 2}
    from collections import Counter
    g = game("BUF", opp.abbr, 24, 20, stats={p.id: Counter(line)})
    p.position = "WR"
    rivalry.record(lg, g)
    rivalry.after_games(lg, [g])
    told = [n for n in lg.news if n[2] == "Rivalry" and p.name in n[3]]
    assert len(told) == 1 and "won 24-20" in told[0][3]
    assert p not in rivalry.going_back(lg, me, opp.abbr)                 # only the first time
    rivalry.after_games(lg, [g])
    assert len([n for n in lg.news if n[2] == "Rivalry" and p.name in n[3]]) == 1


def test_cpu_partners_are_rarely_division_opponents(lg):
    teams = market._ai_teams(lg)
    near = n = 0
    for _ in range(3000):
        a = random.choice(teams)
        b = market._partner(lg, a, teams)
        assert b is not a
        n += 1
        near += rivalry.same_division(lg, a.abbr, b.abbr)
    assert 0.02 < near / n < 0.05


def test_every_cpu_trade_is_remembered(lg):
    lg.trade_log = []
    before = len([t for t in lg.transactions if t[2].startswith("TRADE")])
    market.ai_trades(lg, 200)
    made = len([t for t in lg.transactions if t[2].startswith("TRADE")]) - before
    assert made and len(lg.trade_log) == made
