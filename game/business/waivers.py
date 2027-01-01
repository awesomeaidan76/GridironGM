"""
waivers.py — the waiver wire, and signing players off other clubs' practice squads. In season only
(from training camp's cuts to the playoffs); the offseason market is free_agency.py.

The rules, as in the NFL:
  * A player with fewer than four seasons who is cut goes on waivers: before the next game, any club may
    claim him with the contract he has. After the trade deadline that goes for everyone. Older players
    cut before it are free agents at once.
  * Moving such a player to the practice squad puts him on waivers too: his club keeps him only if
    nobody claims him.
  * If several clubs claim a player the worst club gets him: last season's draft order for the first
    three weeks, the standings after that.
  * The new club takes on what is left of his contract and its salary guarantees; his old club keeps
    paying only his signing bonus.
  * A practice-squad player may be signed by any other club, but only to its active roster, where he
    must stay three weeks, and not by the club his team plays next. His own club can keep him by
    promoting him.

`run(lg)` settles the wire before each week's games (season.play_week). What CPU clubs want is decided
in front_office.py (waiver_gain, waiver_claims, ps_raids, keeps_ps). Against the NFL: about 27 claims on cut day,
30-45 more over the season, about 30 players a season signed off another club's practice squad.
"""
import random

import roster_rules as rr
from contracts import make_contract, min_salary, fmt_money
from settings import settings

VETERAN = 4              # seasons after which a cut player is free at once (before the trade deadline)
DRAFT_ORDER_WEEKS = 3    # weeks the claim order follows last season's results
PS_STAY = 3              # weeks a player signed off a practice squad must stay on the active roster
PS_RAISE = 1.15          # his salary there, against the minimum


def subject(lg, p):
    """Does this player go through waivers if his club cuts him today?"""
    if lg.phase == "regular" and lg.week >= settings["trade_deadline_week"]:
        return True
    return lg.phase in ("preseason", "regular") and p.years_pro < VETERAN


def place(lg, team, p, contract, rookie, kind, refund):
    """Put him on the wire. kind: "cut" (a free agent if nobody claims him) or "ps" (stays on the practice squad)."""
    p.waived = {"from": team.abbr, "contract": dict(contract), "rookie": bool(rookie), "kind": kind,
                "refund": int(refund)}


def wire(lg):
    """Everybody on waivers now."""
    return [p for t in lg.teams.values() for p in t.roster if p.waived] + [p for p in lg.free_agents if p.waived]


def claim_salary(p):
    """This season's cap hit for the club that claims him: his salary without the old club's bonus."""
    c = p.waived["contract"]
    return int(max(0, c["salary"] - (c.get("bonus", 0) / max(1, c["length"]) if "length" in c else 0)))


def claim_order(lg):
    """Club abbreviations, first claim first."""
    if lg.phase != "playoffs" and lg.week < DRAFT_ORDER_WEEKS:
        orig = list(dict.fromkeys(lg.draft_orig or []))
        if set(orig) == set(lg.teams):
            return orig
        return lg.strength_order()[::-1]
    rec = lg.standings
    return sorted(lg.teams, key=lambda a: (rec[a].pct, rec[a].diff, a))


def _room(lg, team, salary):
    return not settings["hard_cap"] or team.cap_space(lg.salary_cap) >= salary


# ── The user's claims ────────────────────────────────────────────────────────

def claim_of(lg, p):
    return next((c for c in lg.waiver_claims if c["pid"] == p.id), None)


def put_claim(lg, p, drop=None):
    """The user claims a player, first claim first. drop: id of the man released if he needs the roster spot."""
    import free_agency as fa
    team = lg.user_team
    if not p.waived:
        return False, f"{p.name} is not on waivers."
    if p.waived["from"] == team.abbr:
        return False, "He is on waivers from your own club."
    if fa.active_count(team) >= settings["roster_size"] and drop is None:
        return False, "Your active roster is full. Pick who to release if you get him."
    if not _room(lg, team, claim_salary(p)):
        return False, "Not enough cap space for his contract."
    withdraw(lg, p)
    lg.waiver_claims.append({"pid": p.id, "drop": drop})
    place_ = claim_order(lg).index(team.abbr) + 1
    return True, (f"Claim in for {p.name}. Your club is number {place_} in line: you get him before the next game "
                  "unless a club ahead of you claims him too.")


def withdraw(lg, p):
    lg.waiver_claims = [c for c in lg.waiver_claims if c["pid"] != p.id]


# ── Settling the wire ────────────────────────────────────────────────────────

def run(lg):
    """Before the week's games: answer offers for the user's practice-squad players, then award every claim."""
    import free_agency as fa
    import front_office as fo
    user = lg.user_team
    away = user is not None and bool(user.vacation)
    for bid in list(lg.ps_bids):
        answer_bid(lg, bid, away and fo.keeps_ps(lg, user, lg.find_player(bid["pid"])))
    order = claim_order(lg)
    on_wire = sorted(wire(lg), key=lambda p: (-p.ca, p.id))
    moved = set()
    if on_wire:
        wants = {}
        for abbr in order:
            team = lg.teams[abbr]
            if fo.staff_runs(lg, team):
                wants[abbr] = {pid: None for pid in fo.waiver_claims(lg, team, on_wire)}
            else:
                wants[abbr] = {c["pid"]: c["drop"] for c in lg.waiver_claims}
        mine = [c["pid"] for c in lg.waiver_claims]
        on_wire.sort(key=lambda p: mine.index(p.id) if p.id in mine else len(mine))     # the user's first choice first
        for p in on_wire:
            for abbr in order:
                if p.id in wants[abbr] and abbr != p.waived["from"] and _award(lg, lg.teams[abbr], p, wants[abbr][p.id]):
                    moved.add(abbr)
                    break
        settled = {p.id for p in on_wire}
        for pid in mine:
            p = lg.find_player(pid)
            if pid in settled and p is not None and p.team != user.abbr:
                where = f"the {lg.teams[p.team].name} were ahead of you in line" if p.team and not p.ps \
                    else "you had no room for him under the cap or on the roster"
                lg.add_news("Transactions", f"Your waiver claim for {p.position} {p.name} failed: {where}.", user.abbr)
        for p in on_wire:
            p.waived = None                         # nobody wanted him: a free agent, or his club's practice squad
    lg.waiver_claims = []
    if lg.ps_build:
        # Practice squads form once the cut-day claims are settled
        lg.ps_build = False
        for team in lg.teams.values():
            if fo.staff_runs(lg, team) or settings["auto_roster_moves"]:
                rr.ai_build_practice_squad(lg, team)
        fa.trim_free_agent_pool(lg)
    else:
        for team in lg.teams.values():
            if fo.staff_runs(lg, team) and len(rr.practice_squad(team)) < rr.ps_size() - 2:
                rr.ai_build_practice_squad(lg, team)
    for team in lg.teams.values():
        if fo.staff_runs(lg, team) and fa.active_count(team) < settings["roster_size"]:
            rr.fill_active_roster(lg, team)
            moved.add(team.abbr)
    for abbr in moved:
        fo.weekly_depth(lg, lg.teams[abbr], news=False)


def _award(lg, team, p, drop):
    """He joins the club that claimed him, if it can still fit him. True when he has moved."""
    import free_agency as fa
    import front_office as fo
    w = p.waived
    if not _room(lg, team, claim_salary(p)):
        return False
    if fa.active_count(team) >= settings["roster_size"]:
        if fo.staff_runs(lg, team):
            fa.ai_cutdown(lg, team, settings["roster_size"] - 1)
        else:
            d = team.get_player(drop) if drop is not None else None
            if d is None or not rr.is_active(d):
                return False
            fa.release(lg, team, d)
        if fa.active_count(team) >= settings["roster_size"]:
            return False
    old = lg.teams[w["from"]]
    salary = claim_salary(p)
    if p.team == old.abbr:
        old.remove_player(p)
    else:
        lg.free_agents.remove(p)
    old.dead_cap = max(0, old.dead_cap - w["refund"])     # the salary he was still owed goes with him
    c = dict(w["contract"], salary=salary, bonus=0)
    if "length" in c:
        c["length"] = max(1, c["years"])
    _join(lg, team, p, c)
    p.on_rookie_deal = w["rookie"]
    lg.add_transaction(f"{team.abbr} claimed {p.position} {p.name} off waivers from {old.abbr}")
    if lg.user_abbr in (team.abbr, old.abbr) or p.grade >= 72:
        lg.add_news("Transactions", f"The {team.name} claimed {p.position} {p.name} ({p.ovr} OVR) off waivers "
                                    f"from the {old.name}.", team.abbr if team.abbr == lg.user_abbr else old.abbr)
    return True


def _join(lg, team, p, contract):
    import coaching
    p.waived = None
    p.ps = False
    p.ir = None
    p.contract = contract
    coaching.on_arrival(lg, team, p)
    team.add_player(p)
    p.morale = min(100, p.morale + 10)


# ── Other clubs' practice squads ─────────────────────────────────────────────

def _next_opponent(lg, abbr):
    if lg.phase != "regular" or lg.week >= len(lg.schedule):
        return None
    return next((a if h == abbr else h for h, a in lg.schedule[lg.week] if abbr in (h, a)), None)


def raid_salary(lg):
    return int(min_salary(lg.salary_cap) * PS_RAISE)


def can_raid(lg, team, p):
    """May this club sign him off his practice squad now? (yes, why not)"""
    if lg.phase != "regular":
        return False, "Practice-squad players can only be signed during the season."
    if not p.ps or p.team is None or p.team == team.abbr:
        return False, f"{p.name} is not on another club's practice squad."
    if p.waived:
        return False, f"{p.name} is on waivers: claim him instead."
    if _next_opponent(lg, team.abbr) == p.team:
        return False, f"You play the {lg.teams[p.team].name} next: you can't sign a man off their practice squad this week."
    if not _room(lg, team, raid_salary(lg)):
        return False, "Not enough cap space."
    return True, ""


def raid(lg, team, p, drop=None):
    """
    Sign him off his club's practice squad. A CPU club may promote him to keep him; the user is asked
    (lg.ps_bids, answered in the Inbox before the next game). Returns (signed, message).
    """
    import free_agency as fa
    import front_office as fo
    ok, why = can_raid(lg, team, p)
    if not ok:
        return False, why
    cpu = fo.staff_runs(lg, team)
    d = team.get_player(drop) if drop is not None else None
    full = fa.active_count(team) >= settings["roster_size"]
    if full and not cpu and (d is None or not rr.is_active(d)):
        return False, "Your active roster is full. Pick who to release for him."
    old = lg.teams[p.team]
    if not fo.staff_runs(lg, old):
        if any(b["pid"] == p.id for b in lg.ps_bids):
            return False, "Another club has already asked."
        lg.ps_bids.append({"pid": p.id, "from": team.abbr})
        lg.add_news("Transactions", f"The {team.name} want to sign {p.position} {p.name} off your practice squad. "
                                    "Promote him before the next game to keep him.", old.abbr)
        return False, "His club has until the next game to promote him."
    if fo.keeps_ps(lg, old, p) and _promote(lg, old, p):
        return False, f"The {old.name} promoted {p.name} to their active roster to keep him."
    if full:
        if cpu:
            fa.ai_cutdown(lg, team, settings["roster_size"] - 1)
            if fa.active_count(team) >= settings["roster_size"]:
                return False, "No room on the roster."
        else:
            fa.release(lg, team, d)
    _sign_off(lg, team, p)
    return True, f"{p.name} joins your active roster. He has to stay on it for {PS_STAY} weeks."


def _sign_off(lg, team, p):
    old = lg.teams[p.team]
    old.remove_player(p)
    _join(lg, team, p, make_contract(raid_salary(lg), 2, lg.year))
    p.on_rookie_deal = False
    p.ps_stay = (lg.year, lg.week + PS_STAY)
    lg.add_transaction(f"{team.abbr} signed {p.position} {p.name} off the {old.abbr} practice squad")
    if old.abbr == lg.user_abbr:
        lg.add_news("Roster", f"The {team.name} signed {p.position} {p.name} away from your practice squad.", old.abbr)


def _promote(lg, team, p):
    """Room is made for him if need be. True when he is on the active roster."""
    import free_agency as fa
    if fa.active_count(team) >= settings["roster_size"]:
        fa.ai_cutdown(lg, team, settings["roster_size"] - 1)
    ok, _ = rr.promote(lg, team, p)
    return ok


def answer_bid(lg, bid, keep, drop=None):
    """The user's answer to a club that wants his practice-squad player. Returns (settled, message)."""
    import free_agency as fa
    import front_office as fo
    team, club = lg.user_team, lg.teams[bid["from"]]
    p = lg.find_player(bid["pid"])
    if p is None or p.team != team.abbr or not p.ps:
        lg.ps_bids = [b for b in lg.ps_bids if b is not bid]
        return True, "Settled: he is no longer on your practice squad."
    if keep:
        if fo.staff_runs(lg, team):
            ok, msg = _promote(lg, team, p), ""
        else:
            ok, msg = rr.promote(lg, team, p)
        if not ok:
            return False, msg
        lg.ps_bids = [b for b in lg.ps_bids if b is not bid]
        return True, f"{p.name} stays: he is on your active roster now."
    lg.ps_bids = [b for b in lg.ps_bids if b is not bid]
    if fa.active_count(club) >= settings["roster_size"]:
        fa.ai_cutdown(lg, club, settings["roster_size"] - 1)
    if fa.active_count(club) >= settings["roster_size"] or not _room(lg, club, raid_salary(lg)):
        return True, f"The {club.name} no longer have room for him. He stays."
    _sign_off(lg, club, p)
    return True, f"{p.name} signed with the {club.name}."


def must_stay(lg, p):
    """Signed off a practice squad less than three weeks ago: he stays on the active roster."""
    return bool(p.ps_stay) and lg.phase == "regular" and p.ps_stay[0] == lg.year and lg.week < p.ps_stay[1]


def contract_text(p):
    c = p.waived["contract"]
    return f"{fmt_money(claim_salary(p))} · {c['years']} yr"
