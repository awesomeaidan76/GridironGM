"""
bidding.py — the open market: clubs bid, players choose. Plain data and small functions, no UI code.

Free agency opens before the draft and runs for LAST_ROUND rounds, the first ones days, the last ones weeks:
  * As a round opens every CPU club puts its offers in (`front_office.market_offers`). The user sees how many
    clubs are in on a player and roughly what the best of them pays, and adds his own.
  * When the round ends each player weighs his offers (`standing`: money against what he asks, guarantees,
    years, winning, his role) and signs the best one, unless none of them reaches what he wants yet. CPU
    clubs raise against each other: the winner pays about what it takes to beat the runner-up.
  * If the user is outbid, the agent calls back once with the rival's best offer. He can beat it before the
    next round ends, or the player takes the other one.
  * What a player asks falls round by round (`free_agency.mood`), and after the draft a last market finds
    jobs for the ones left at a discount.

League.bids = {player id: [offer]}, an offer being
  {"club", "apy", "years", "bonus", "guaranteed", "top"}   top: the most the club would go to (the user's: his offer)
and on the user's own "called": the round the agent called back.
League.market_year is the season whose market has run; League.market_log the signings of the last round.
"""
import random

import free_agency as fa
import front_office as fo
import negotiation as nego
import roster_rules as rr
import tenders
from contracts import fmt_money, market_value, min_salary
from settings import settings

LAST_ROUND = 5
ROUNDS = ["Day 1", "Day 2", "Week 1", "Week 2", "April"]
WAITS = 0.99             # a player signs nothing worth less than this share of what he wants this round
BLOWN_AWAY = 1.08        # an offer this far above every rival's best is signed on the spot
CAMP_GRADE, CAMP_RISE = 78, 4    # a man on the street this good after improving by this much gets calls when camp opens
CALL_BACK = 0.85         # outbid by no more than this: the agent gives the user a chance to answer


def round_name(lg):
    return ROUNDS[min(lg.fa_wave, LAST_ROUND - 1)]


def is_open(lg):
    return lg.phase == "free_agency" and lg.fa_wave < LAST_ROUND


def draft_done(lg):
    """This offseason's draft has been held (its class has been picked or gone to free agency)."""
    return not lg.draft_class


# ── Offers ────────────────────────────────────────────────────────────────────

def offer(club, p, apy, years, top=None):
    bonus, guar = nego.default_structure(p, int(apy), years)
    return {"club": club, "apy": int(apy), "years": years, "bonus": bonus, "guaranteed": guar, "top": int(top or apy)}


def offers_for(lg, p):
    return lg.bids.get(p.id, [])


def rivals(lg, p):
    return [b for b in offers_for(lg, p) if b["club"] != lg.user_abbr]


def user_offer(lg, p):
    return next((b for b in offers_for(lg, p) if b["club"] == lg.user_abbr), None)


def user_offers(lg):
    """[(player, offer)] the user has on the table."""
    out = []
    for pid, bids in lg.bids.items():
        for b in bids:
            if b["club"] == lg.user_abbr:
                p = lg.find_player(pid)
                if p is not None and p.team is None:
                    out.append((p, b))
    return out


def promised(lg, but=None):
    """Cap room the user's open offers would take (but: leave this player's out)."""
    return sum(b["apy"] for p, b in user_offers(lg) if but is None or p.id != but.id)


def standing(lg, p, b, apy=None):
    """How the player sees an offer: 1.0 is exactly what he wants from that club today."""
    team = lg.teams[b["club"]]
    dem = nego.demands(lg, team, p, False, fa.mood(lg), years=b["years"])
    k = (apy or b["apy"]) / max(1, b["apy"])
    return nego.offer_value(lg, team, p, dem, b["apy"] * k, b["years"], b["bonus"] * k, b["guaranteed"] * k,
                            False) / max(1, dem["apy"])


def best_rival(lg, p):
    """(offer, how he sees it) of the best rival, at the most it would pay; or None."""
    seen = [(standing(lg, p, b, b["top"]), b) for b in rivals(lg, p)]
    if not seen:
        return None
    s, b = max(seen, key=lambda x: x[0])
    return b, s


def interest(lg, p):
    """(clubs bidding, about what the best of them offers a year) as the agent lets on; no names."""
    bids = rivals(lg, p)
    if not bids:
        return 0, 0
    high = max(b["apy"] for b in bids)
    step = 500_000 if high >= 5_000_000 else 100_000
    return len(bids), int(round(high / step) * step)


def beaten(lg, p):
    """What it would take a year to win him back after his agent has called, or None."""
    mine = user_offer(lg, p)
    if not mine or mine.get("called") is None:
        return None
    rival = best_rival(lg, p)
    return int(mine["apy"] * rival[1] / max(0.01, standing(lg, p, mine)) * 1.005) + 1 if rival else None


def submit(lg, p, apy, years, bonus, guaranteed):
    """
    The user's offer, once the agent finds it acceptable. With nobody else in, or far above everyone who is,
    he signs at once, and so he does when his agent has called back and this beats the rival's best. Otherwise it
    stays on the table until the round ends. Returns (signed, message).
    """
    team = lg.user_team
    mine = {"club": team.abbr, "apy": int(apy), "years": int(years), "bonus": int(bonus),
            "guaranteed": int(guaranteed), "top": int(apy)}
    old = user_offer(lg, p)
    rival = best_rival(lg, p)
    called = bool(old and old.get("called") is not None)
    if rival is None or standing(lg, p, mine) > rival[1] * (1.0 if called else BLOWN_AWAY):
        _sign(lg, p, mine)
        return True, (f"{p.name} signs: {years} yr / {fmt_money(int(apy))} per year"
                      + ("." if not rival else ". That beat the best rival offer." if called
                         else ". Nobody else was close."))
    if called:
        mine["called"] = old["called"]
        lg.bids[p.id] = rivals(lg, p) + [mine]
        return False, (f"{p.name} still likes the {lg.teams[rival[0]['club']].name}' offer better. About "
                       f"{fmt_money(beaten(lg, p))} a year on these terms would win him.")
    lg.bids[p.id] = rivals(lg, p) + [mine]
    n, about = interest(lg, p)
    return False, (f"Your offer to {p.name} is on the table. {n} other club{'s are' if n > 1 else ' is'} in, the best at "
                   f"about {fmt_money(about)} a year. He decides when {round_name(lg)} ends.")


def withdraw(lg, p):
    lg.bids[p.id] = rivals(lg, p)
    if not lg.bids[p.id]:
        del lg.bids[p.id]


# ── The market ────────────────────────────────────────────────────────────────

def open_market(lg):
    lg.market_year = lg.year
    lg.fa_wave = 0
    lg.bids, lg.market_log = {}, []
    collect(lg)


def collect(lg, only=None):
    """The CPU clubs' offers for the round that is starting. Offers a called-back player is weighing stand.
    only: the free agents clubs look at (default: all of them)."""
    kept = {p.id: list(offers_for(lg, p)) for p, b in user_offers(lg) if b.get("called") is not None}
    mine = {p.id: b for p, b in user_offers(lg)}
    lg.bids = {pid: kept.get(pid, [b]) for pid, b in mine.items()}
    clubs = [t for t in lg.teams.values() if t.abbr != lg.user_abbr]
    random.shuffle(clubs)
    for team in clubs:
        for p, b in fo.market_offers(lg, team, only=only):
            if p.id not in kept:
                lg.bids.setdefault(p.id, []).append(b)


def waiting(lg):
    """[(player, rival's offer)] where the user has been called back: the rival's offer stands until he answers."""
    return [(p, r) for p, b in user_offers(lg) if b.get("called") is not None for r in rivals(lg, p)]


def held(lg, abbr, but=None):
    """Cap room a CPU club keeps for offers that wait on the user's answer."""
    return sum(r["apy"] for p, r in waiting(lg) if r["club"] == abbr and p is not but)


def _pushes(lg, team, b):
    """[(room, player, amount)]: the deals a club would restructure to fit this offer in."""
    ids = b.get("push") or []
    ids = ids if isinstance(ids, list) else [ids]           # one id in a save from before clubs could do two
    return [x for x in (fo.push_for(lg, team, pid) for pid in ids) if x]


def _can_sign(lg, b, p=None):
    team = lg.teams[b["club"]]
    if fa.active_count(team) >= fa.roster_limit(lg) and not b.get("cut"):
        return False
    room = team.cap_space(lg.salary_cap)
    if b.get("cut"):
        old = lg.find_player(b["cut"])
        if old is None or old.team != team.abbr:
            return False
        room += old.salary - fa.release_cost(lg, team, old, june1=True)[0]
    room += sum(freed for freed, _p, _amount in _pushes(lg, team, b))
    if b["club"] == lg.user_abbr:
        return not settings["hard_cap"] or b["apy"] <= room
    return b["apy"] <= room - fo.spoken_for(lg, team) - held(lg, b["club"], but=p)


def _sign(lg, p, b):
    team = lg.teams[b["club"]]
    if b.get("cut"):
        old = lg.find_player(b["cut"])
        fa.release(lg, team, old, quiet=True, june1=True)
        lg.add_transaction(f"{team.abbr} released {old.position} {old.name} to make room for {p.name}")
    for _freed, x, amount in _pushes(lg, team, b):
        if b["apy"] > team.cap_space(lg.salary_cap) - fo.spoken_for(lg, team):
            fo.restructure(lg, team, x, amount)
    if team.abbr != lg.user_abbr and fo.big_year(lg, p) >= 0.5 and \
            b["apy"] >= market_value(p, lg.salary_cap) * fo.BIG_YEAR_NEWS:
        lg.add_news("Free Agency", f"The {team.name} pay up for a big year: {p.position} {p.name} ({p.age}) gets "
                                   f"{fmt_money(b['apy'])} a year, more than he was worth before last season.", team.abbr)
    fa.sign(lg, team, p, b["apy"], b["years"], bonus=b["bonus"], guaranteed=b["guaranteed"])
    lg.bids.pop(p.id, None)
    lg.market_log.append((p.id, p.position, p.name, b["club"], b["apy"], b["years"]))


def _priced(b, apy):
    k = apy / max(1, b["apy"])
    return dict(b, apy=int(apy), bonus=int(b["bonus"] * k), guaranteed=int(b["guaranteed"] * k))


def resolve(lg):
    """The round ends: players choose. Returns how many signed."""
    lg.market_log = []
    user = lg.user_team
    done = {}                                    # signings by club this round
    last = lg.fa_wave >= LAST_ROUND - 1             # no time left for calling anybody back
    players = [p for p in lg.free_agents if p.id in lg.bids]
    called = {p.id for p, _r in waiting(lg)}
    for p in sorted(players, key=lambda p: (p.id not in called, -p.ca)):
        bids = []
        for b in offers_for(lg, p):
            mine = user is not None and b["club"] == user.abbr
            if not mine and done.get(b["club"], 0) >= b.get("most", 9):
                continue
            if _can_sign(lg, b, p):
                bids.append((standing(lg, p, b, b["top"]), b))
            elif mine:
                lg.add_news("Free Agency", f"Your offer to {p.position} {p.name} is off: you no longer have the room for "
                                           "it.", user.abbr)
                withdraw(lg, p)
        if not bids:
            continue
        bids.sort(key=lambda x: -x[0])
        s, b = bids[0]
        mine = next((x for x in bids if user is not None and x[1]["club"] == user.abbr), None)
        if s < WAITS and mine is not bids[0]:       # (his agent has already said yes to the user's terms)
            continue
        if mine is None or mine[1] is not b:
            if mine is not None and mine[0] >= s * CALL_BACK and "called" not in mine[1] and not last:
                rival = _priced(b, b["top"])
                mine[1]["called"] = lg.fa_wave
                lg.bids[p.id] = [rival, mine[1]]
                lg.add_news("Free Agency", f"{p.position} {p.name}'s agent calls: the {lg.teams[b['club']].full_name} "
                                           f"have offered {fmt_money(rival['apy'])} a year. Beat it now or he signs there.",
                            user.abbr)
                continue
            second = bids[1][0] if len(bids) > 1 else 0.0
            need = max(second * 1.01, WAITS, standing(lg, p, b))
            b = _priced(b, min(b["top"], b["top"] * need / s))
            if mine is not None:
                lg.add_news("Free Agency", f"{p.position} {p.name} turns you down and signs with the "
                                           f"{lg.teams[b['club']].full_name} ({b['years']} yr, {fmt_money(b['apy'])}/yr).",
                            user.abbr)
        _sign(lg, p, b)
        done[b["club"]] = done.get(b["club"], 0) + 1
    return len(lg.market_log)


def next_round(lg):
    """End the current round and open the next. Returns the number of signings."""
    if not is_open(lg):
        return 0
    if lg.market_year != lg.year:                # a save made before the market worked this way
        lg.market_year = lg.year
        collect(lg)
    tenders.settle_sheets(lg)
    n = resolve(lg)
    lg.fa_wave += 1
    tenders.sheet_wave(lg)
    import market
    if lg.fa_wave < LAST_ROUND:
        market.offseason(lg, "free_agency")
        collect(lg)
    else:
        lg.bids = {}
    return n


def late_market(lg):
    """After the draft: the free agents who are left lower their sights, and clubs fill their gaps."""
    n = 0
    for i in range(len(fa.MOOD_LATE)):
        lg.fa_wave = LAST_ROUND + i + 1
        lg.bids = {}
        collect(lg)
        n += resolve(lg)
    lg.bids, lg.market_log = {}, []
    return n


def camp_market(lg, before):
    """
    Camp has opened and some men on the street look far better than they did in spring: clubs they would clearly
    help bid for them before the final cuts. before: {player id: front-office grade when the market closed}.
    """
    risers = [p for p in lg.free_agents if not p.waived and not p.is_injured and p.grade >= CAMP_GRADE
              and p.grade >= before.get(p.id, p.grade) + CAMP_RISE]
    if not risers:
        return 0
    lg.fa_wave = LAST_ROUND + len(fa.MOOD_LATE)
    lg.bids = {}
    collect(lg, risers)
    n = resolve(lg)
    for _pid, pos, name, club, apy, years in lg.market_log:
        lg.add_news("Free Agency", f"{pos} {name}, unsigned all spring, turned heads in summer workouts: the "
                                   f"{lg.teams[club].full_name} sign him ({years} yr, {fmt_money(apy)}/yr).", club)
    lg.bids, lg.market_log = {}, []
    return n
