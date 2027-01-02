"""The open market: order of the offseason, clubs bidding, the user being outbid, old saves, deal lengths."""
import os
import pickle
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import pytest                                   # noqa: E402

import bidding                                  # noqa: E402
import contracts                                # noqa: E402
import free_agency as fa                        # noqa: E402
import front_office as fo                       # noqa: E402
import inbox                                    # noqa: E402
import roster_rules as rr                       # noqa: E402
import season                                   # noqa: E402
import worldgen                                 # noqa: E402
from settings import settings                   # noqa: E402


@pytest.fixture(scope="module")
def saved():
    """One league on the first day of free agency, as bytes: every test plays its own copy."""
    random.seed(5)
    lg = worldgen.new_league(user_abbr="BUF", seed=5)
    seen = []
    while lg.phase != "free_agency":
        season.advance(lg)
        if not seen or seen[-1] != lg.phase:
            seen.append(lg.phase)
    assert seen[-3:] == ["season_end", "resign", "free_agency"]
    return pickle.dumps(lg)


@pytest.fixture
def lg(saved):
    random.seed(1)
    return pickle.loads(saved)


def wanted(lg):
    """The best free agent with at least two rivals in on him."""
    return max((p for p in lg.free_agents if len(bidding.rivals(lg, p)) >= 2 and bidding.best_rival(lg, p)[1] >= 1.0),
               key=lambda p: p.ca)


def bid(lg, p, k):
    """The user's offer, worth k times the best rival's in his eyes."""
    b, s = bidding.best_rival(lg, p)
    mine = dict(b, club=lg.user_abbr)
    apy = b["top"] * k * s / bidding.standing(lg, p, mine, b["top"])
    return dict(bidding._priced(mine, apy), top=int(apy))


def room(lg):
    lg.user_team.cap_carry = lg.salary_cap


def submit(lg, p, b):
    return bidding.submit(lg, p, b["apy"], b["years"], b["bonus"], b["guaranteed"])


def test_offers_are_in_before_the_user_acts(lg):
    assert lg.fa_wave == 0 and lg.draft_class and lg.market_year == lg.year
    assert not lg.market_log, "clubs signed someone before the user could act"
    assert rr.next_draft_year(lg) == lg.year + 1, "this spring's draft is still to come"
    assert max(len(b) for b in lg.bids.values()) >= 3, "clubs compete"
    for pid, bids in lg.bids.items():
        assert len({b["club"] for b in bids}) == len(bids) and all(b["club"] != "BUF" for b in bids)


def test_the_best_offer_wins_and_the_cap_holds(lg):
    p = wanted(lg)
    best = bidding.best_rival(lg, p)[0]
    n = bidding.next_round(lg)
    assert n == len(lg.market_log) > 10
    if p.team is not None:
        assert p.team == best["club"] and p.salary <= best["top"]
    for t in lg.teams.values():
        if t.abbr != "BUF" and any(x[3] == t.abbr for x in lg.market_log):
            assert t.cap_space(lg.salary_cap) >= 0
    while bidding.is_open(lg):
        bidding.next_round(lg)
    assert lg.phase == "free_agency" and not lg.bids


def test_the_user_can_win_at_once_or_wait_for_the_round(lg):
    room(lg)
    p = wanted(lg)
    signed, _ = submit(lg, p, bid(lg, p, 1.02))
    assert not signed and bidding.user_offer(lg, p) and bidding.promised(lg) > 0
    bidding.next_round(lg)
    assert p.team == "BUF"
    q = wanted(lg)
    assert submit(lg, q, bid(lg, q, 1.2))[0] and q.team == "BUF"


def test_outbid_gives_one_chance_to_answer(lg):
    room(lg)
    copy = pickle.dumps(lg)
    for raise_it in (True, False):
        lg = pickle.loads(copy)
        p = wanted(lg)
        club = bidding.best_rival(lg, p)[0]["club"]
        submit(lg, p, bid(lg, p, 0.95))
        bidding.next_round(lg)
        assert p.team is None and bidding.beaten(lg, p) > bidding.user_offer(lg, p)["apy"]
        item = next(i for i in inbox.action_items(lg) if i["kind"] == "bid")
        assert item["pid"] == p.id and item["priority"] == 1
        if raise_it:
            assert submit(lg, p, bid(lg, p, 1.01))[0] and p.team == "BUF"
        else:
            bidding.next_round(lg)
            assert p.team == club, "the rival's offer stands until the user has had his say"


def test_a_low_offer_gets_no_call(lg):
    room(lg)
    p = wanted(lg)
    lg.bids = {p.id: [bidding.best_rival(lg, p)[0]]}
    lg.bids[p.id].append(bid(lg, p, 0.6))
    bidding.next_round(lg)
    assert p.team not in (None, "BUF")


def test_withdrawn_or_unaffordable_offers_do_not_sign(lg):
    room(lg)
    p = wanted(lg)
    submit(lg, p, bid(lg, p, 1.02))
    bidding.withdraw(lg, p)
    assert bidding.user_offer(lg, p) is None and bidding.rivals(lg, p)
    submit(lg, p, bid(lg, p, 1.02))
    lg.user_team.cap_carry = -lg.salary_cap
    bidding.next_round(lg)
    assert p.team != "BUF" and (bidding.user_offer(lg, p) is None)


def test_draft_follows_then_camp(lg):
    good = [p for p in lg.free_agents if p.ovr >= 84]
    season.advance(lg)
    assert lg.phase == "draft" and lg.draft_class
    season.advance(lg)
    assert lg.phase == "preseason" and not lg.draft_class and lg.market_year == lg.year
    assert sum(p.team is None for p in good) <= 0.4 * len(good), "good players found no club"
    season.advance(lg)
    assert lg.phase == "regular" and lg.week == 0


@pytest.mark.parametrize("phase", ["draft", "free_agency"])
def test_old_saves_go_on(lg, phase):
    """Before this, the draft came first. A save from either phase still gets its market and its camp."""
    import draft
    lg.phase = "draft"
    lg.fa_wave = 0
    if phase == "free_agency":
        draft.finish_draft(lg)
        lg.phase, lg.fa_wave = "free_agency", 1
    for k in ("bids", "market_year", "market_log"):
        del lg.__dict__[k]
    lg = pickle.loads(pickle.dumps(lg))
    if phase == "draft":
        season.advance(lg)
        assert lg.phase == "free_agency" and lg.bids
    assert rr.next_draft_year(lg) == lg.year + 2
    season.advance(lg)
    assert lg.phase == "preseason"
    season.advance(lg)
    assert lg.phase == "regular"


def test_asking_prices_only_fall(lg):
    p = wanted(lg)
    asks = []
    for w in range(bidding.LAST_ROUND):
        lg.fa_wave = w
        asks.append(fa.asking(lg, p))
    lg.phase = "draft"
    for w in range(bidding.LAST_ROUND, bidding.LAST_ROUND + len(fa.MOOD_LATE) + 1):
        lg.fa_wave = w
        asks.append(fa.asking(lg, p))
    lg.phase = "preseason"
    asks.append(fa.asking(lg, p))
    assert asks == sorted(asks, reverse=True)


def test_better_players_get_longer_deals(lg):
    players = sorted((p for t in lg.teams.values() for p in t.roster if 26 <= p.age <= 30),
                     key=lambda p: -contracts.market_value(p, lg.salary_cap))

    def years(group):
        return sum(contracts.deal_length(p, lg.salary_cap) for p in group for _ in range(20)) / 20 / len(group)
    assert years(players[:40]) > 3 > 2 > years(players[-200:])


def test_good_players_never_play_for_the_minimum(lg):
    low = contracts.min_salary(lg.salary_cap)
    good = max((p for p in lg.free_agents), key=lambda p: p.ca)
    t = lg.teams["DAL"]
    others = [p for p in lg.free_agents if p.position == good.position and fa.asking(lg, p) <= low * fa.FILLER_ASK]
    p, pay = fa.street(lg, t, [good] + others)
    assert pay >= int(fa.asking(lg, p) * 0.9) or pay == low and p is not good
    p, pay = fa.street(lg, lg.user_team, [good] + others)
    assert p is not good and pay == low


def test_setting_moves_the_market(lg):
    def total():
        random.seed(3)
        bidding.collect(lg)
        return sum(len(b) for b in lg.bids.values())
    base = total()
    settings.set("ai_fa_aggression", 0.4)
    assert total() < base


def _star(lg, pos="DT"):
    """A healthy star on the street, far better than any club's second starter."""
    p = max((q for q in lg.free_agents if q.position == pos and q.age <= 29 and not q.is_injured), key=lambda q: q.ca)
    for k in p.attrs:
        p.attrs[k] = max(p.attrs[k], 92)
    p.recalc()
    p.pa = max(p.pa, p.ca)
    assert p.grade >= fo.STAR
    return p


def test_a_star_finds_a_club_when_nobody_has_room(lg):
    p = _star(lg)
    for t in lg.teams.values():                       # every club has a fraction of what he costs
        t.dead_cap += max(0, t.cap_space(lg.salary_cap) - fo.spoken_for(lg, t) - int(lg.salary_cap * 0.01))
    bidding.open_market(lg)
    if not bidding.offers_for(lg, p):                 # the first day, or the next at the latest
        bidding.next_round(lg)
    offers = bidding.offers_for(lg, p)
    assert offers and all(b.get("cut") or b.get("push") for b in offers), "clubs make room for a star"
    assert all(x != b.get("cut") for b in offers for x in b.get("push", []))
    while bidding.is_open(lg) and p.team is None:
        bidding.next_round(lg)
    assert p.team and lg.teams[p.team].cap_space(lg.salary_cap) >= 0
    assert p.salary >= 0.6 * contracts.market_value(p, lg.salary_cap)


def test_one_restructure_from_an_old_save_still_works(lg):
    t = next(t for t in lg.teams.values() if fo._restructures(lg, t))
    pid = fo._restructures(lg, t)[0][1].id
    assert [x[1].id for x in bidding._pushes(lg, t, {"push": pid})] == [pid]
    assert [x[1].id for x in bidding._pushes(lg, t, {"push": [pid]})] == [pid] and not bidding._pushes(lg, t, {})


def test_clubs_call_a_man_who_got_much_better_over_the_summer(lg):
    for p in list(lg.free_agents):
        p.waived = None
    spring = {p.id: p.grade for p in lg.free_agents}
    p = _star(lg, "CB")
    n = len(lg.free_agents)
    lg.phase = "preseason"
    assert bidding.camp_market(lg, spring) == 1 and p.team and len(lg.free_agents) == n - 1, "and nobody else signs"
    assert any("turned heads" in x[3] and p.name in x[3] for x in lg.news)
    assert bidding.camp_market(lg, {q.id: q.grade for q in lg.free_agents}) == 0 and not lg.bids
