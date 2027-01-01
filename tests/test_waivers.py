"""Waivers and signing players off other clubs' practice squads (waivers.py)."""
import os
import pickle
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import free_agency as fa                     # noqa: E402
import front_office as fo                    # noqa: E402
import inbox                                 # noqa: E402
import roster_rules as rr                    # noqa: E402
import season                                # noqa: E402
import waivers                               # noqa: E402
from settings import settings                # noqa: E402
from worldgen import new_league              # noqa: E402

_BASE = {}


def league(week=0):
    if not _BASE:
        lg = new_league(user_abbr="DAL", seed=5)
        while lg.phase != "regular":
            season.advance(lg)
        _BASE["lg"] = pickle.dumps(lg)
    lg = pickle.loads(_BASE["lg"])
    lg.week = week
    random.seed(4)
    return lg


def young(team, pos="WR"):
    return next(p for p in team.roster if p.years_pro < 4 and rr.is_active(p) and p.contract and p.position == pos)


def quiet(monkeypatch):
    """No CPU club claims or keeps anybody."""
    monkeypatch.setattr(fo, "waiver_claims", lambda lg, team, wire: [])
    monkeypatch.setattr(fo, "keeps_ps", lambda lg, team, p: False)


def test_who_goes_on_waivers():
    lg = league()
    t = lg.teams["BUF"]
    kid = young(t)
    vet = next(p for p in t.roster if p.years_pro >= 4 and rr.is_active(p))
    vet2 = next(p for p in t.roster if p.years_pro >= 4 and rr.is_active(p) and p is not vet)
    fa.release(lg, t, kid)
    fa.release(lg, t, vet)
    assert kid.waived and kid in lg.free_agents and kid not in fa.pool(lg)
    assert not vet.waived and vet in fa.pool(lg)
    assert not fa.evaluate_offer(lg, lg.user_team, kid, 50_000_000, 2)[0]
    lg.week = settings["trade_deadline_week"]
    fa.release(lg, t, vet2)
    assert vet2.waived                               # everyone, once the deadline has passed
    lg.phase = "free_agency"
    kid2 = young(t)
    fa.release(lg, t, kid2)
    assert not kid2.waived                           # never in the offseason


def test_worst_club_gets_him_with_his_contract(monkeypatch):
    lg = league(week=6)
    quiet(monkeypatch)
    t = lg.teams["BUF"]
    kid = young(t)
    kid.contract = dict(kid.contract, salary=3_000_000, years=2, length=3, bonus=900_000, guar_left=1_000_000)
    dead = t.dead_cap
    fa.release(lg, t, kid)
    for i, a in enumerate(lg.teams):                 # records: DEN worst, then MIA
        lg.standings[a].w, lg.standings[a].l = 3, 3
    lg.standings["DEN"].w, lg.standings["DEN"].l = 0, 6
    lg.standings["MIA"].w, lg.standings["MIA"].l = 1, 5
    for a in ("DEN", "MIA", "CHI"):
        lg.teams[a].dead_cap = -200_000_000          # room for him everywhere
    monkeypatch.setattr(fo, "waiver_claims", lambda lg, team, wire: [kid.id] if team.abbr in ("CHI", "MIA", "DEN") else [])
    waivers.run(lg)
    assert kid.team == "DEN" and not kid.waived and rr.is_active(kid)
    assert kid.salary == 2_700_000 and kid.contract["years"] == 2 and kid.contract["guar_left"] == 1_000_000
    assert t.dead_cap - dead == 300_000              # this year's bonus stays; the guarantee left with him
    assert fa.active_count(lg.teams["DEN"]) <= settings["roster_size"]


def test_unclaimed_players(monkeypatch):
    lg = league()
    quiet(monkeypatch)
    t = lg.teams["BUF"]
    kid, other = young(t), young(t, "CB")
    fa.release(lg, t, kid)
    if len(rr.practice_squad(t)) >= rr.ps_size():
        fa.release(lg, t, rr.practice_squad(t)[0])
    assert rr.move_to_ps(lg, t, other)[0] and other.waived and other.ps
    monkeypatch.setattr(rr, "ai_build_practice_squad", lambda lg, team: None)
    monkeypatch.setattr(rr, "fill_active_roster", lambda lg, team: None)
    waivers.run(lg)
    assert not kid.waived and kid in fa.pool(lg)
    assert not other.waived and other.ps and other.team == "BUF"


def test_the_users_claim(monkeypatch):
    lg = league()
    quiet(monkeypatch)
    me, t = lg.user_team, lg.teams["BUF"]
    kid = young(t)
    fa.release(lg, t, kid)
    drop = young(me, "CB")
    full = fa.active_count(me) >= settings["roster_size"]
    if full:
        assert not waivers.put_claim(lg, kid)[0]     # he has to say who makes way
    assert waivers.put_claim(lg, kid, drop.id)[0]
    waivers.run(lg)
    assert kid.team == "DAL" and rr.is_active(kid)
    assert not lg.waiver_claims
    if full:
        assert drop.team != "DAL"
        assert drop.waived                           # the man who made way is on the next wire


def test_signing_off_a_practice_squad(monkeypatch):
    lg = league()
    quiet(monkeypatch)
    me = lg.user_team
    foe = waivers._next_opponent(lg, "DAL")
    assert not waivers.raid(lg, me, rr.practice_squad(lg.teams[foe])[0])[0]
    club = next(t for t in lg.teams.values() if t.abbr not in ("DAL", foe))
    p, q = rr.practice_squad(club)[:2]
    ok, msg = waivers.raid(lg, me, p, young(me, "CB").id)
    assert ok, msg
    assert p.team == "DAL" and rr.is_active(p) and waivers.must_stay(lg, p)
    assert not rr.can_move_to_ps(lg, me, p)[0]
    lg.week += waivers.PS_STAY
    assert not waivers.must_stay(lg, p)
    lg.week -= waivers.PS_STAY
    monkeypatch.setattr(fo, "keeps_ps", lambda lg, team, p: True)
    ok, _ = waivers.raid(lg, me, q, young(me, "CB").id)
    assert not ok and q.team == club.abbr and not q.ps


def test_a_rival_wants_ours(monkeypatch):
    lg = league()
    quiet(monkeypatch)
    me = lg.user_team
    club = next(t for t in lg.teams.values() if t.abbr not in ("DAL", waivers._next_opponent(lg, "DAL")))
    club.dead_cap = -100_000_000
    stay, go = rr.practice_squad(me)[:2]
    for p in (stay, go):
        assert not waivers.raid(lg, club, p)[0]
    assert len(lg.ps_bids) == 2 and p.team == "DAL"
    items = {i["pid"]: i for i in inbox.action_items(lg) if i["kind"] == "raid"}
    fa.release(lg, me, young(me, "CB"))              # room for the one he keeps
    ok, msg = inbox.act(lg, items[stay.id], "ps_keep")
    assert ok and not stay.ps and stay.team == "DAL", msg
    waivers.run(lg)                                  # no answer: he goes
    assert go.team == club.abbr and rr.is_active(go) and not lg.ps_bids


def test_a_whole_year_stays_legal():
    lg = league()
    while lg.phase == "regular":
        season.advance(lg)
    while lg.phase != "regular":
        season.advance(lg)
    assert lg.ps_build and waivers.wire(lg)
    size = settings["roster_size"]
    # Squads are full before kickoff. That week's injuries and signings may thin one out; it is topped up before the next game
    for _ in range(2):
        waivers.run(lg)
        assert not lg.ps_build
        for t in lg.teams.values():
            assert fa.active_count(t) <= size and len(rr.practice_squad(t)) <= rr.ps_size()
            if t.abbr != "DAL":
                assert len(rr.practice_squad(t)) >= rr.ps_size() - 3, t.abbr
        season.advance(lg)
    ids = [p.id for t in lg.teams.values() for p in t.roster] + [p.id for p in lg.free_agents]
    assert len(ids) == len(set(ids))                 # nobody in two places
    assert all(p.contract for t in lg.teams.values() for p in t.roster)
    assert all(p.team is None for p in lg.free_agents)


def test_old_saves_have_the_defaults():
    lg = league()
    for k in ("waiver_claims", "ps_bids", "ps_build"):
        lg.__dict__.pop(k, None)
    lg = pickle.loads(pickle.dumps(lg))
    waivers.run(lg)
    assert lg.waiver_claims == [] and lg.ps_bids == [] and not lg.ps_build
