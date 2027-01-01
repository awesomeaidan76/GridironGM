"""Tags, tenders, offer sheets and the fifth-year option (tenders.py)."""
import copy
import os
import pickle
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import free_agency as fa                     # noqa: E402
import front_office as fo                    # noqa: E402
import inbox                                 # noqa: E402
import negotiation as nego                   # noqa: E402
import roster_rules as rr                    # noqa: E402
import tenders                               # noqa: E402
from worldgen import new_league              # noqa: E402

_BASE = {}


def league(phase="resign"):
    if not _BASE:
        _BASE["lg"] = pickle.dumps(new_league(user_abbr="DAL", seed=5))
    random.seed(4)
    lg = pickle.loads(_BASE["lg"])
    lg.phase = phase
    lg.salary_cap = int(lg.salary_cap * 1.5)         # room for everything a test asks for
    return lg


def expiring(lg, team, pos="WR", years_pro=6):
    p = max(team.players_at(pos), key=lambda x: x.grade)
    p.years_pro = years_pro
    p.contract = {"salary": 5_000_000, "years": 0, "signed": lg.year - 3}
    p.on_rookie_deal = False
    lg.expiring.append(p.id)
    return p


def actions(lg, team, p):
    return {o["action"]: o for o in tenders.options(lg, team, p)}


def test_seasons_decide_what_holds_him():
    lg = league()
    team = lg.user_team
    for seasons, status, extra in ((2, "exclusive", {"tender:exclusive"}),
                                   (3, "restricted", {"tender:first", "tender:second", "tender:match"}),
                                   (4, "unrestricted", set())):
        p = expiring(lg, team, years_pro=seasons)
        assert tenders.status(lg, p) == status
        assert set(actions(lg, team, p)) == extra | {"tag:franchise", "tag:transition"}
    lg.phase = "regular"
    assert not tenders.options(lg, team, p)


def test_tag_prices_and_one_a_year():
    lg = league()
    team = lg.user_team
    p, q = expiring(lg, team), expiring(lg, team, "CB")
    f, t = tenders.tag_amount(lg, p), tenders.tag_amount(lg, p, "transition")
    assert f > t > 5_000_000 * 1.2 - 1
    assert tenders.run(lg, team, p, "tag:franchise")[0]
    assert p.contract["years"] == 1 and p.salary == f and p.id not in lg.expiring
    assert not tenders.can_tag(lg, team, q)[0] and not tenders.can_tag(lg, team, q, "transition")[0]
    # the same again next year: 120% of the tag, then 144% and at least the quarterback price
    for row, factor in ((1, 1.2), (2, 1.44)):
        lg.year += 1
        p.contract["years"] = 0
        lg.expiring.append(p.id)
        want = max(p.salary * factor, tenders.base_tag(lg, p.position))
        if row == 2:
            want = max(want, tenders.base_tag(lg, "QB"))
        assert abs(tenders.tag_amount(lg, p) - want) <= 1
        assert tenders.apply_tag(lg, team, p)[0]
    lg.year += 2                                      # a season off the tag starts him over
    assert tenders.tags_in_a_row(lg, p) == 0


def test_long_deals_until_camp():
    lg = league()
    team = lg.user_team
    p = expiring(lg, team)
    tenders.apply_tag(lg, team, p)
    lg.phase = "regular"
    assert nego.respond(lg, team, p, 60_000_000, 4, 0, 0, True)[0] == "walk"
    lg.phase = "free_agency"
    assert nego.respond(lg, team, p, 60_000_000, 4, 0, 0, True)[0] == "accept"
    fa.resign(lg, team, p, 20_000_000, 4)
    assert p.tender is None


def restricted(lg, team, level="second"):
    p = expiring(lg, team, years_pro=3)
    assert tenders.apply_tender(lg, team, p, level)[0]
    lg.phase = "free_agency"
    lg.fa_wave = 1
    assert p in tenders.restricted_market(lg)
    return p


def sheet(lg, club, p, apy=15_000_000):
    return tenders.offer_sheet(lg, club, p, apy, 4, 20_000_000, 30_000_000)


def test_a_rival_bids_for_the_users_player():
    for match in (True, False):
        lg = league()
        mine, club = lg.user_team, lg.teams["KC"] if "KC" in lg.teams else next(t for a, t in lg.teams.items() if a != "DAL")
        p = restricted(lg, mine)
        sheet(lg, club, p)
        assert p.team == mine.abbr and not tenders.open_to_offers(lg, p)
        item = next(i for i in inbox.action_items(lg) if i["kind"] == "sheet")
        assert inbox.act(lg, item, "match_sheet" if match else "let_go")[0]
        assert not lg.offer_sheets and p.tender is None and p.contract["years"] == 4
        year = rr.next_draft_year(lg)
        assert p.team == (mine.abbr if match else club.abbr)
        assert sum(p in t.roster for t in lg.teams.values()) == 1
        assert rr.pick_owner(lg, year, 2, club.abbr) == (club.abbr if match else mine.abbr)
        assert rr.pick_owner(lg, year, 1, club.abbr) == club.abbr


def test_an_unanswered_sheet_goes_to_the_staff():
    lg = league()
    p = restricted(lg, lg.user_team)
    sheet(lg, next(t for a, t in lg.teams.items() if a != "DAL"), p)
    assert lg.offer_sheets
    tenders.settle_sheets(lg)
    assert not lg.offer_sheets


def test_the_user_bids_and_needs_his_own_pick():
    lg = league()
    mine, club = lg.user_team, next(t for a, t in lg.teams.items() if a != "DAL")
    p = restricted(lg, club, "first")
    rr.transfer_pick(lg, rr.next_draft_year(lg), 1, mine.abbr, club.abbr)
    assert not tenders.can_sheet(lg, mine, p)[0]
    rr.transfer_pick(lg, rr.next_draft_year(lg), 1, mine.abbr, mine.abbr)
    # far too rich to match: he comes, the pick goes
    left, msg = sheet(lg, mine, p, int(club.cap_space(lg.salary_cap) + p.salary + 1_000_000))
    if left:
        assert p.team == mine.abbr and rr.pick_owner(lg, rr.next_draft_year(lg), 1, mine.abbr) == club.abbr
    else:
        assert "can no longer pay" in msg or p.team == club.abbr


def test_fifth_year_option_pays_in_its_own_season():
    lg = league()
    team = lg.user_team
    p = max(team.players_at("CB"), key=lambda x: x.grade)
    p.years_pro, p.on_rookie_deal = 3, True
    p.draft = {"year": lg.year - 2, "round": 1, "pick": 9, "team": "DAL"}
    p.contract = {"salary": 4_000_000, "years": 1, "signed": lg.year - 3}
    q = copy.deepcopy(p)
    q.awards = [(lg.year, "All-Pro")] * 2
    assert tenders.option_amount(lg, q) >= tenders.option_amount(lg, p) > 4_400_000 - 1
    amt = tenders.option_amount(lg, p)
    assert any(i["kind"] == "option" for i in inbox.action_items(lg))
    assert tenders.run(lg, team, p, "option:use")[0] and not tenders.option_open(lg, p)
    assert nego.yearly(p.contract, 3) == [4_000_000, amt, 0]
    assert nego.dead_money(p.contract, False) >= amt           # guaranteed
    nego.tick(p.contract)
    p.contract["years"] -= 1
    assert nego.yearly(p.contract, 2) == [amt, 0]
    q.contract = dict(q.contract)
    assert tenders.decline_option(lg, team, q)[0] and not tenders.option_open(lg, q)


def test_cpu_clubs_only_match_what_they_can_pay():
    lg = league()
    club = next(t for a, t in lg.teams.items() if a != "DAL")
    p = restricted(lg, club, "match")
    s = {"pid": p.id, "from": "DAL", "apy": 10 ** 10, "years": 3, "bonus": 0, "guaranteed": 0, "wave": 1}
    assert not fo.match_sheet(lg, club, p, s)


def test_old_saves():
    lg = league()
    for k in ("tag_shares", "offer_sheets"):
        lg.__dict__.pop(k)
    p = lg.user_team.roster[0]
    for k in ("tender", "tag_last"):
        p.__dict__.pop(k, None)
    old = pickle.loads(pickle.dumps(lg))
    assert old.tag_shares == {} and old.offer_sheets == []
    assert old.user_team.roster[0].tender is None
    assert tenders.base_tag(old, "QB") > 0
