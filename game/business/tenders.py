"""
tenders.py — the ways a club keeps a player whose deal is ending (or takes one from a rival):
franchise and transition tags, tenders for restricted free agents, offer sheets and the
fifth-year option. Plain data and small functions, no UI code.

  * Accrued seasons decide a player's freedom when his deal runs out:
      under 3   exclusive rights: a minimum one-year tender keeps him, nobody else may call
      3         restricted: a one-year tender lets his club match any offer, or take a draft pick for him
      4 or more unrestricted: he walks unless he is re-signed or tagged
  * Tags: one a club each year. The franchise tag pays the average of the top five deals at his
    position (as a share of the cap over the last five seasons) and takes him off the market. The
    transition tag pays the top-ten average, but others may bid and his club can only match.
    A second tag in a row costs 120% of the last one, a third 144% (at least the QB price).
  * A tagged player can still sign a long deal until training camp opens. After that he plays the
    season on the tag.
  * Offer sheets (free agency): a rival agrees terms with a restricted or transition-tagged player.
    His club matches them or lets him go, for the rival's next pick in the round of his tender.
  * Fifth-year option: after a first-round pick's third season his club can add a fifth year,
    guaranteed, priced by what he has done.

What CPU clubs want is decided in front_office.py; the rules live here.
"""
import random

import negotiation as nego
import roster_rules as rr
from contracts import fmt_money, make_contract, min_salary
from settings import settings

WINDOW = ("season_end", "resign")
TAG_NAMES = {"franchise": "franchise tag", "transition": "transition tag"}
TAG_TOP = {"franchise": 5, "transition": 10}
TAG_FIRST, TAG_SECOND, TAG_THIRD = 1.20, 1.20, 1.44    # floor: this share of his last salary
TAG_YEARS = 5                                          # seasons of salaries the price is averaged over
TAG_GROUP = {"K": ("K", "P"), "P": ("K", "P")}

EXCLUSIVE_BELOW, RESTRICTED_AT = 3, 3                  # accrued seasons
TENDER_RAISE = 1.10                                    # a tender is at least 110% of his last salary
TENDERS = {
    # level: (label, share of the cap, round of the pick a rival gives up)
    "first":  ("First-round tender", 0.0267, 1),
    "second": ("Second-round tender", 0.0191, 2),
    "match":  ("Right of first refusal", 0.0117, None),
}
SHEET_WAVES = 2                                        # offer sheets come early in free agency
OPTION_SNAPS = 0.50                                    # share of his unit's plays that makes a regular
OPTION_RANKS = {"regular": (3, 20), "part-time": (3, 25)}


# ── His status ────────────────────────────────────────────────────────────────

def status(lg, p):
    """'exclusive', 'restricted' or 'unrestricted' for a player whose deal is ending."""
    if p.years_pro < EXCLUSIVE_BELOW:
        return "exclusive"
    return "restricted" if p.years_pro == RESTRICTED_AT else "unrestricted"


def tag_word(p):
    """Short label for tables: what holds this player to his club, or ''."""
    t = p.tender
    if not t:
        return ""
    return {"franchise": "Franchise tag", "transition": "Transition tag",
            "exclusive": "Exclusive rights"}.get(t["kind"], "Restricted")


def compensation(p):
    """The round of the pick a rival pays for him, or None (his club can only match)."""
    t = p.tender or {}
    return TENDERS[t["kind"]][2] if t.get("kind") in TENDERS else None


def open_to_offers(lg, p):
    """Can another club give him an offer sheet right now?"""
    t = p.tender
    return bool(t and lg.phase == "free_agency" and t["year"] == lg.year and t["club"] == p.team
                and p.contract and (t["kind"] in TENDERS or t["kind"] == "transition")
                and not any(s["pid"] == p.id for s in lg.offer_sheets))


def restricted_market(lg):
    """Every player open to an offer sheet."""
    return [p for t in lg.teams.values() for p in t.roster if p.tender and open_to_offers(lg, p)]


def long_deal_closed(lg, p):
    """A tagged player can't sign a long deal once camp has opened."""
    return bool(p.tender and p.tender["kind"] in TAG_TOP and lg.phase in ("preseason", "regular", "playoffs"))


def clear(p):
    p.tender = None


# ── Prices ────────────────────────────────────────────────────────────────────

def _salaries(lg, pos):
    group = TAG_GROUP.get(pos, (pos,))
    return sorted((p.salary for t in lg.teams.values() for p in t.roster
                   if p.position in group and p.contract), reverse=True)


def record_salaries(lg):
    """Season's end, before deals tick down: what the top of each position earned, as shares of the cap."""
    from ratings import POSITIONS
    for pos in POSITIONS:
        sal = _salaries(lg, pos)
        if sal:
            row = [sum(sal[:n]) / len(sal[:n]) / lg.salary_cap for n in (TAG_TOP["franchise"], TAG_TOP["transition"])]
            lg.tag_shares[pos] = (lg.tag_shares.get(pos, []) + [row])[-TAG_YEARS:]


def base_tag(lg, pos, kind="franchise"):
    rows = lg.tag_shares.get(pos)
    if rows:
        k = 0 if kind == "franchise" else 1
        return int(sum(r[k] for r in rows) / len(rows) * lg.salary_cap)
    sal = _salaries(lg, pos)[:TAG_TOP[kind]]
    return int(sum(sal) / len(sal)) if sal else min_salary(lg.salary_cap) * 10


def tags_in_a_row(lg, p):
    """How many straight seasons he has just played on a tag."""
    return p.tag_count if p.tag_last == lg.year - 1 else 0


def tag_amount(lg, p, kind="franchise"):
    base = base_tag(lg, p.position, kind)
    row = tags_in_a_row(lg, p)
    if row >= 2:
        return int(max(base, p.salary * TAG_THIRD, base_tag(lg, "QB", "franchise")))
    return int(max(base, p.salary * (TAG_SECOND if row else TAG_FIRST)))


def tender_amount(lg, p, level):
    if level == "exclusive":
        return min_salary(lg.salary_cap)
    return int(max(TENDERS[level][1] * lg.salary_cap, p.salary * TENDER_RAISE))


# ── Tags and tenders ──────────────────────────────────────────────────────────

def _window(lg, p):
    if lg.phase not in WINDOW:
        return False, "Tags and tenders can only be used in the re-signing window."
    if p.id not in lg.expiring:
        return False, f"{p.name}'s contract isn't expiring."
    return True, ""


def _afford(lg, team, p, amt):
    if settings["hard_cap"] and amt > team.cap_space(lg.salary_cap) + p.salary:
        return False, f"That costs {fmt_money(amt)}, more than your cap space."
    return True, ""


def can_tag(lg, team, p, kind="franchise"):
    ok, msg = _window(lg, p)
    if not ok:
        return ok, msg
    if team.tag_year == lg.year:
        return False, "You have already used your tag this year (one franchise or transition tag a club)."
    return _afford(lg, team, p, tag_amount(lg, p, kind))


def _hold(lg, team, p, kind, amt):
    """Put him on a one-year deal at this price."""
    p.contract = make_contract(amt, 1, lg.year)
    p.on_rookie_deal = False
    p.tender = {"kind": kind, "year": lg.year, "club": team.abbr}
    if p.id in lg.expiring:
        lg.expiring.remove(p.id)


def apply_tag(lg, team, p, kind="franchise"):
    ok, msg = can_tag(lg, team, p, kind)
    if not ok:
        return False, msg
    amt = tag_amount(lg, p, kind)
    p.tag_count = tags_in_a_row(lg, p) + 1
    p.tag_last = lg.year
    team.tag_year = lg.year
    _hold(lg, team, p, kind, amt)
    if p.hidden.get("ambition", 50) >= 60:
        p.morale = max(1, p.morale - 12)        # wanted a long-term deal
    name = TAG_NAMES[kind]
    lg.add_transaction(f"{team.abbr} placed the {name} on {p.position} {p.name} ({fmt_money(amt)})")
    lg.add_news("Contract", f"{team.full_name} place the {name} on {p.position} {p.name} "
                            f"({fmt_money(amt)} for one year)", team.abbr)
    return True, (f"{p.name} is on the {name}: one year, {fmt_money(amt)}. "
                  "You can still agree a long deal with him until training camp opens.")


def can_tender(lg, team, p, level):
    ok, msg = _window(lg, p)
    if not ok:
        return ok, msg
    st = status(lg, p)
    if st == "unrestricted":
        return False, f"{p.name} has {p.years_pro} seasons in the league, so he is an unrestricted free agent."
    if (level == "exclusive") != (st == "exclusive"):
        return False, f"{p.name} is {'an exclusive rights' if st == 'exclusive' else 'a restricted'} free agent."
    return _afford(lg, team, p, tender_amount(lg, p, level))


def apply_tender(lg, team, p, level):
    ok, msg = can_tender(lg, team, p, level)
    if not ok:
        return False, msg
    amt = tender_amount(lg, p, level)
    _hold(lg, team, p, level, amt)
    label = "exclusive rights" if level == "exclusive" else TENDERS[level][0].lower()
    lg.add_transaction(f"{team.abbr} tendered {p.position} {p.name} ({label}, {fmt_money(amt)})")
    return True, f"{p.name} is yours for one more year at {fmt_money(amt)}" + (
        "." if level == "exclusive" else ", unless a rival's offer sheet is too rich to match.")


# ── Offer sheets ──────────────────────────────────────────────────────────────

def sheet_pick(lg, club, p):
    """The pick this club would give up for him: (year, round, orig), None if none is owed, False if it has none."""
    rnd = compensation(p)
    if rnd is None:
        return None
    year = rr.next_draft_year(lg)
    return (year, rnd, club.abbr) if rr.pick_owner(lg, year, rnd, club.abbr) == club.abbr else False


def can_sheet(lg, club, p, apy=0):
    if not open_to_offers(lg, p) or p.team == club.abbr:
        return False, f"{p.name} can't be given an offer sheet now."
    if sheet_pick(lg, club, p) is False:
        return False, f"You need your own round {compensation(p)} pick in the next draft to pay for {p.name}."
    if settings["hard_cap"] and apy > club.cap_space(lg.salary_cap):
        return False, "Not enough cap space for that offer."
    return True, ""


def offer_sheet(lg, club, p, apy, years, bonus, guaranteed):
    """
    A rival has agreed terms with him. A CPU club answers at once; the user's club gets it in the inbox.
    Returns (did he leave now, message).
    """
    ok, msg = can_sheet(lg, club, p, apy)
    if not ok:
        return False, msg
    own = lg.teams[p.team]
    s = {"pid": p.id, "from": club.abbr, "apy": int(apy), "years": int(years), "bonus": int(bonus),
         "guaranteed": int(guaranteed), "wave": lg.fa_wave}
    text = f"{years} yr, {fmt_money(apy)}/yr"
    lg.add_transaction(f"{club.abbr} signed {own.abbr} {p.position} {p.name} to an offer sheet ({text})")
    if own.abbr == lg.user_abbr:
        lg.offer_sheets.append(s)
        lg.add_news("Free Agency", f"The {club.full_name} sign your {p.position} {p.name} to an offer sheet "
                                   f"({text}). Match it or let him go.", own.abbr)
        return False, "Waiting for his club."
    import front_office as fo
    return answer(lg, s, fo.match_sheet(lg, own, p, s))


def can_match(lg, team, p, s):
    return not settings["hard_cap"] or s["apy"] <= team.cap_space(lg.salary_cap) + p.salary


def answer(lg, s, match):
    """Match an offer sheet, or let him go for the pick. Returns (did he leave, message)."""
    if s in lg.offer_sheets:
        lg.offer_sheets.remove(s)
    p = lg.find_player(s["pid"])
    club = lg.teams[s["from"]]
    if p is None or not p.tender or p.team != p.tender["club"]:
        return False, "The offer sheet no longer stands."
    own = lg.teams[p.team]
    pick = sheet_pick(lg, club, p)
    if not match and (pick is False or (settings["hard_cap"] and s["apy"] > club.cap_space(lg.salary_cap))):
        return False, f"The {club.name} can no longer pay for {p.name}: the offer sheet is void and he stays."
    deal = nego.make(s["apy"], s["years"], lg.year, s["bonus"], s["guaranteed"])
    terms = f"{s['years']} yr, {fmt_money(s['apy'])}/yr"
    if match:
        if not can_match(lg, own, p, s):
            lg.offer_sheets.append(s)
            return False, f"You don't have the cap space to match {fmt_money(s['apy'])} a year."
        p.contract = deal
        clear(p)
        lg.add_transaction(f"{own.abbr} matched the {club.abbr} offer to {p.position} {p.name} ({terms})")
        import front_office as fo
        fo.remember(lg, own, club, 10.0, f"their offer sheet drove up the price of {p.position} {p.name} in {lg.year}")
        lg.add_news("Free Agency", f"{own.full_name} match the {club.name} offer and keep {p.position} "
                                   f"{p.name} ({terms})", own.abbr)
        return False, f"The {own.name} matched the offer. {p.name} stays ({terms})."
    import front_office as fo
    import rivalry
    rivalry.note_left(lg, own.abbr, p, "sheet")
    fo.remember(lg, own, club, 22.0, f"they took {p.position} {p.name} with an offer sheet in {lg.year}")
    own.remove_player(p)
    p.contract = deal
    clear(p)
    p.fa_origin = None                 # his club got its pick (or chose not to match): no compensatory pick
    import coaching
    coaching.on_arrival(lg, club, p)
    club.add_player(p)
    p.morale = min(100, p.morale + 10)
    got = ""
    if pick:
        rr.transfer_pick(lg, *pick, own.abbr)
        got = f" The {own.name} get the {club.name}'s {pick[0]} round {pick[1]} pick."
    lg.add_transaction(f"{own.abbr} declined to match: {p.position} {p.name} joins {club.abbr} ({terms})")
    lg.add_news("Free Agency", f"{p.position} {p.name} leaves the {own.name} for the {club.name} on an offer "
                               f"sheet ({terms}).{got}", club.abbr)
    return True, f"{p.name} joins the {club.name} ({terms}).{got}"


def settle_sheets(lg):
    """Sheets the user has left unanswered: his staff decides, as any club would."""
    import front_office as fo
    for s in list(lg.offer_sheets):
        p = lg.find_player(s["pid"])
        own = lg.user_team
        if p is None or own is None:
            lg.offer_sheets.remove(s)
            continue
        left, msg = answer(lg, s, can_match(lg, own, p, s) and fo.match_sheet(lg, own, p, s))
        if s in lg.offer_sheets:
            lg.offer_sheets.remove(s)
        lg.add_news("Free Agency", "Your staff answered the offer sheet. " + msg, own.abbr)


def sheet_wave(lg, rng=random):
    """Early in free agency: CPU clubs that badly want a rival's restricted player bid for him."""
    if lg.phase != "free_agency" or lg.fa_wave > SHEET_WAVES:
        return 0
    import front_office as fo
    n = 0
    for p in restricted_market(lg):
        bid = fo.sheet_bid(lg, p, rng)
        if bid:
            club, apy, years = bid
            offer_sheet(lg, club, p, apy, years, *nego.default_structure(p, apy, years))
            n += 1
    return n


def camp_opens(lg, rng=random):
    """The deadline for long deals with tagged players; then every tender is just a one-year contract."""
    import free_agency as fa
    import front_office as fo
    settle_sheets(lg)
    for team in lg.teams.values():
        if team.abbr == lg.user_abbr:
            continue
        for p in list(team.roster):
            if p.tender and p.tender["kind"] in TAG_TOP and p.tender["club"] == team.abbr:
                deal = fo.tag_deal(lg, team, p, rng)
                if deal:
                    fa.resign(lg, team, p, *deal)
                    lg.add_news("Contract", f"{team.full_name} and {p.position} {p.name} agree a {deal[1]}-year deal "
                                            f"({fmt_money(deal[0])}/yr) before the deadline for tagged players.",
                                team.abbr)


# ── The fifth-year option ─────────────────────────────────────────────────────

def option_open(lg, p):
    """A first-round pick with three seasons behind him and one year left, not yet decided."""
    c = p.contract
    return bool(lg.phase in WINDOW and c and c["years"] == 1 and p.on_rookie_deal and p.draft
                and p.draft.get("round") == 1 and p.years_pro == 3 and "option" not in c)


def option_tier(p):
    """What he has done decides the price: 'franchise', 'transition', 'regular' or 'part-time'."""
    n = sum(1 for a in p.awards if a[1] == "All-Pro")
    if n >= 2:
        return "franchise"
    if n == 1:
        return "transition"
    busy = 0
    for row in p.career.values():
        s = row["stats"]
        if max(s["off_snaps"], s["def_snaps"]) >= OPTION_SNAPS * 17 * 63:
            busy += 1
    return "regular" if busy >= 2 or p.position in ("K", "P") else "part-time"


def option_amount(lg, p):
    tier = option_tier(p)
    if tier in TAG_TOP:
        amt = base_tag(lg, p.position, tier)
    else:
        lo, hi = OPTION_RANKS[tier]
        sal = _salaries(lg, p.position)[lo - 1:hi]
        amt = sum(sal) / len(sal) if sal else 0
    return int(max(amt, p.salary * TENDER_RAISE, min_salary(lg.salary_cap)))


def use_option(lg, team, p):
    if not option_open(lg, p):
        return False, f"{p.name} has no fifth-year option to decide."
    amt = option_amount(lg, p)
    p.contract["years"] = 2
    p.contract["next_salary"] = amt
    p.contract["option"] = "used"
    p.morale = min(100, p.morale + 3)
    lg.add_transaction(f"{team.abbr} picked up the fifth-year option of {p.position} {p.name} ({fmt_money(amt)})")
    if team.abbr == lg.user_abbr:
        lg.add_news("Contract", f"{team.full_name} pick up {p.position} {p.name}'s fifth-year option "
                                f"({fmt_money(amt)} in {lg.year + 2})", team.abbr)
    return True, f"{p.name} is under contract through {lg.year + 2}. The option year pays {fmt_money(amt)}, guaranteed."


def decline_option(lg, team, p):
    if not option_open(lg, p):
        return False, f"{p.name} has no fifth-year option to decide."
    p.contract["option"] = "declined"
    lg.add_transaction(f"{team.abbr} declined the fifth-year option of {p.position} {p.name}")
    return True, f"{p.name} will play {lg.year + 1} in the last year of his rookie deal."


# ── The user's choices ───────────────────────────────────────────────────────

TAG_TEXT = {
    "franchise": "One year. No other club can talk to him.",
    "transition": "One year. Rivals may sign him to an offer sheet; you can match it, but get no pick if you don't.",
}


def options(lg, team, p):
    """
    What the club can do to hold on to this player now, short of a new deal:
    [{"action", "label", "price", "text", "ok", "why"}]. `run` carries one out.
    """
    out = []

    def add(action, label, price, text, check):
        out.append({"action": action, "label": label, "price": price, "text": text, "ok": check[0], "why": check[1]})
    if option_open(lg, p):
        why = {"franchise": "two All-Pro seasons", "transition": "an All-Pro season",
               "regular": "a regular's playing time", "part-time": "part-time play so far"}[option_tier(p)]
        add("option:use", "Pick Up Fifth-Year Option", option_amount(lg, p),
            f"Adds {lg.year + 2} at a guaranteed price set by {why}.", (True, ""))
        add("option:decline", "Decline the Option", 0, f"{lg.year + 1} is the last year of his rookie deal.", (True, ""))
        return out
    if not _window(lg, p)[0]:
        return out
    st = status(lg, p)
    if st == "exclusive":
        add("tender:exclusive", "Exclusive Rights Tender", tender_amount(lg, p, "exclusive"),
            "Under three seasons in the league: one year at the minimum and no other club may sign him.",
            can_tender(lg, team, p, "exclusive"))
    elif st == "restricted":
        for level, (label, _s, rnd) in TENDERS.items():
            add("tender:" + level, label, tender_amount(lg, p, level),
                "One year. You can match any offer sheet" +
                (f", or take the rival's next round {rnd} pick." if rnd else ", but get no pick if you don't."),
                can_tender(lg, team, p, level))
    for kind, name in TAG_NAMES.items():
        add("tag:" + kind, name.title(), tag_amount(lg, p, kind), TAG_TEXT[kind], can_tag(lg, team, p, kind))
    return out


def run(lg, team, p, action):
    what, arg = action.split(":")
    if what == "option":
        return use_option(lg, team, p) if arg == "use" else decline_option(lg, team, p)
    return (apply_tag if what == "tag" else apply_tender)(lg, team, p, arg)


# ── CPU clubs (and the user's staff when he sims past the window) ─────────────

def ai_tenders(lg, team):
    """Hold on to restricted and exclusive rights players before the budget is spent on others."""
    import front_office as fo
    for p in list(team.roster):
        if p.id in lg.expiring and p.contract and status(lg, p) != "unrestricted":
            level = fo.tender_choice(lg, team, p)
            if level:
                apply_tender(lg, team, p, level)


def ai_options(lg, team):
    import front_office as fo
    for p in list(team.roster):
        if option_open(lg, p):
            (use_option if fo.wants_option(lg, team, p, option_amount(lg, p)) else decline_option)(lg, team, p)
