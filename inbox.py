"""
inbox.py — the user's to-do list: decisions waiting on the GM, kept apart from
the news feed. No UI code; screens read `action_items(lg)` and call
`act(lg, item, action)` for the actions that can be taken inline.

Each item is a plain dict:
    kind      'offer', 'raid', 'wire', 'sheet', 'option', 'tag', 'system', 'holdout', 'expiring', 'extension', 'ir', 'depth', 'roster', 'cap', 'draft'
    priority  1 = act now (something happens automatically if you don't), 2 = soon, 3 = worth a look
    title     one line
    detail    one or two sentences of context
    pid       player id, when the item is about one player
    offer     the trade offer dict, for 'offer' items
    actions   [(action id, button label)] — inline actions first, then navigation
"""
import bidding
import coordinators
import free_agency as fa
import homework
import identity
import market
import roster_rules as rr
import tenders
import trades
import waivers
from contracts import fmt_money
from settings import settings

# Starters per position, as in Team.starters()
STARTERS = {"QB": 1, "RB": 1, "WR": 3, "TE": 1, "OT": 2, "IOL": 3, "DT": 2, "EDGE": 2,
            "LB": 3, "CB": 3, "S": 2, "K": 1, "P": 1}

IN_SEASON = ("regular", "playoffs")

# Navigation actions: action id -> screen key
GO = {"go_trades": "trades", "go_finances": "finances", "go_roster": "roster",
      "go_depth": "depth", "go_draft": "draft", "go_fa": "fa", "go_inactives": "depth"}


def _item(kind, priority, title, detail, actions, pid=None, offer=None):
    return {"kind": kind, "priority": priority, "title": title, "detail": detail,
            "actions": actions, "pid": pid, "offer": offer}


def _starter_ids(team):
    return {p.id for players in team.starters().values() for p in players}


def action_items(lg):
    """Everything waiting on the user, most urgent first."""
    team = lg.user_team
    if team is None:
        return []
    out = []
    ph = lg.phase
    starters = _starter_ids(team)

    # Trade offers from other clubs
    clock = market._clock(lg)
    for o in getattr(lg, "trade_offers", []) or []:
        if o.get("expires", 0) < clock:
            continue
        give, get = market.offer_assets(lg, o)
        if any(a is None for a in give + get):
            continue
        club = lg.teams[o["from"]].full_name
        left = o.get("expires", clock) - clock
        out.append(_item(
            "offer", 1, f"Trade offer from the {club}",
            f"They give {', '.join(trades.asset_label(lg, a) for a in give)} for "
            f"{', '.join(trades.asset_label(lg, a) for a in get)}. "
            + ("Expires this week." if left <= 0 else f"Open for {left + 1} more weeks."),
            [("accept_offer", "Accept"), ("decline_offer", "Decline"), ("go_trades", "Trades")],
            offer=o))

    # Clubs that want a man off the practice squad
    for b in lg.ps_bids:
        p = lg.find_player(b["pid"])
        if p is None or p.team != team.abbr or not p.ps:
            continue
        full = fa.active_count(team) >= settings["roster_size"]
        out.append(_item(
            "raid", 1, f"The {lg.teams[b['from']].name} want {p.position} {p.name} off your practice squad",
            f"Promote him before the next game to keep him ({p.ovr} OVR, {p.age}), or he signs with them."
            + (" Your active roster is full: make room first." if full else ""),
            [("ps_keep", "Promote Him"), ("ps_let", "Let Him Go"), ("go_roster", "Roster")], pid=p.id, offer=b))

    # Rivals' offer sheets to your restricted players
    for s in lg.offer_sheets:
        p = lg.find_player(s["pid"])
        if p is None or p.team != team.abbr:
            continue
        rnd = tenders.compensation(p)
        out.append(_item(
            "sheet", 1, f"The {lg.teams[s['from']].name} want {p.position} {p.name}",
            f"He signed their offer sheet: {s['years']} years at {fmt_money(s['apy'])} a year, "
            f"{fmt_money(s['guaranteed'])} guaranteed. Match it to keep him on those terms, or let him go "
            + (f"for their next round {rnd} pick" if rnd else "for nothing")
            + ". Your staff decides if you haven't by the end of the round.",
            [("match_sheet", "Match"), ("let_go", "Let Him Go"), ("open_player", "Profile")], pid=p.id, offer=s))

    # Your open offers to free agents
    offers = bidding.user_offers(lg) if bidding.is_open(lg) else []
    for p, b in offers:
        beat = bidding.beaten(lg, p)
        if beat:
            rival = bidding.best_rival(lg, p)[0]
            out.append(_item(
                "bid", 1, f"You've been outbid for {p.position} {p.name}",
                f"The {lg.teams[rival['club']].name} offer {fmt_money(rival['apy'])} a year for {rival['years']} years. "
                f"About {fmt_money(beat)} would win him" + (", as he likes your club better" if beat < rival["apy"] else "")
                + ". With no answer he signs there.",
                [("bid", "Raise Offer"), ("withdraw", "Let Him Go"), ("open_player", "Profile")], pid=p.id))
    if offers and not all(bidding.beaten(lg, p) for p, _b in offers):
        waiting = [(p, b) for p, b in offers if not bidding.beaten(lg, p)]
        out.append(_item(
            "bids", 3, f"{len(waiting)} offer{'s' if len(waiting) > 1 else ''} to free agents on the table",
            ", ".join(f"{p.position} {p.name} ({fmt_money(b['apy'])})" for p, b in waiting[:5])
            + (". He decides" if len(waiting) == 1 else ". They decide") + " when the round ends.",
            [("go_fa", "Free Agents")]))

    # First-round picks with a fifth-year option to decide
    for p in team.roster:
        if tenders.option_open(lg, p):
            out.append(_item(
                "option", 1, f"{p.position} {p.name}'s fifth-year option",
                f"Age {p.age}, OVR {p.ovr}. Picking it up guarantees him {fmt_money(tenders.option_amount(lg, p))} in "
                f"{lg.year + 2}. With no answer when the re-signing window closes, it is declined.",
                [("option:use", "Pick Up"), ("option:decline", "Decline"), ("open_player", "Profile")], pid=p.id))

    # Tagged players: the deadline for a long deal
    if ph in ("draft", "free_agency"):
        for p in team.roster:
            if p.tender and p.tender["kind"] in tenders.TAG_TOP:
                out.append(_item(
                    "tag", 2, f"{p.position} {p.name} is playing on the {tenders.TAG_NAMES[p.tender['kind']]}",
                    f"{fmt_money(p.salary)} for one year. You can agree a long deal with him until training camp opens.",
                    [("negotiate", "Negotiate"), ("open_player", "Profile")], pid=p.id))

    # Your coach wants to change systems (identity.offseason)
    ask = identity.pending_ask(lg)
    if ask:
        unit = "offense" if ask["side"] == "off" else "defense"
        man = coordinators.runner(team, ask["side"])
        out.append(_item(
            "system", 1, f"{team.coach.name} wants to run {ask['new']}",
            f"A move from {ask['old']} on {unit}, {ask['why']}. "
            + (f"It means replacing coordinator {man.name}. " if man else "") + f"Saying no costs some of his trust. Your roster suits "
            f"{ask['new']} {'better' if ask['gap'] >= 0.5 else 'about as well' if ask['gap'] > -0.5 else 'less well'}. "
            "With no answer before the first game, nothing changes.",
            [("system_yes", "Approve"), ("system_no", "Keep " + ask["old"])]))

    # Holdouts
    for p in team.roster:
        if getattr(p, "holdout", False):
            wks = getattr(p, "holdout_weeks", 0)
            out.append(_item(
                "holdout", 1, f"{p.position} {p.name} is holding out",
                f"He wants a new deal (now {fmt_money(p.salary)}/yr)"
                + (f" and has missed {wks} weeks." if wks else ".")
                + " He won't play until he signs or gives in.",
                [("negotiate", "Negotiate"), ("open_player", "Profile")], pid=p.id))

    # Re-signing window: expiring contracts
    if ph in ("season_end", "resign"):
        exp = sorted((p for p in team.roster if p.id in lg.expiring), key=lambda p: -fa.player_value(p))
        key = [p for p in exp if p.id in starters or p.grade >= 70]
        for p in key:
            actions = [("negotiate", "Re-sign")]
            held = tenders.options(lg, team, p)
            if any(o["ok"] for o in held):
                actions.append(("tag", "Tag or Tender"))
            actions.append(("open_player", "Profile"))
            starter = p.id in starters
            out.append(_item(
                "expiring", 1 if starter else 2,
                f"{p.position} {p.name}'s contract is expiring",
                f"Age {p.age}, OVR {p.ovr}{', a starter' if starter else ''}. He becomes a free "
                f"agent when the re-signing window closes unless you re-sign him"
                + {"exclusive": ", or tender him at the minimum: he has too few seasons to talk to other clubs.",
                   "restricted": ", or tender him as a restricted free agent.",
                   "unrestricted": " or tag him."}[tenders.status(lg, p)],
                actions, pid=p.id))
        rest = [p for p in exp if p not in key]
        if rest:
            out.append(_item(
                "expiring", 3, f"{len(rest)} more expiring contract{'s' if len(rest) > 1 else ''} (depth players)",
                ", ".join(f"{p.position} {p.name}" for p in rest[:6]) + ("…" if len(rest) > 6 else "")
                + ". Re-sign any you want to keep on the Finances screen.",
                [("go_finances", "Finances")]))

    # In season: final-year starters who can be extended now
    if ph in IN_SEASON:
        for p in team.roster:
            if p.id in starters and p.contract and p.contract["years"] <= 1 and p.grade >= 74 \
                    and not getattr(p, "holdout", False):
                out.append(_item(
                    "extension", 3, f"{p.position} {p.name} is in the last year of his deal",
                    f"OVR {p.ovr}, age {p.age}. Extending now avoids the re-signing window.",
                    [("negotiate", "Extend"), ("open_player", "Profile")], pid=p.id))

    # Injured players who could free a roster spot on injured reserve
    if ph in IN_SEASON:
        for p in team.roster:
            ok, _ = rr.can_place_ir(lg, p)
            if ok:
                wk = p.injury.get("weeks", 0)
                out.append(_item(
                    "ir", 2, f"{p.position} {p.name} could go on injured reserve",
                    f"Out {'for the season' if p.injury.get('season_ending') else f'{wk} weeks'} "
                    f"({p.injury['name']}). IR frees his roster spot.",
                    [("place_ir", "Place on IR"), ("go_roster", "Roster")], pid=p.id))

    # Depth chart: positions without enough healthy players to start
    if ph in IN_SEASON or ph == "preseason":
        for pos, need in STARTERS.items():
            have = len(team.depth(pos))
            if have < need:
                out.append(_item(
                    "depth", 1 if pos in ("QB", "K", "P") or have == 0 else 2,
                    f"Short at {pos}: {have} healthy for {need} starting spot{'s' if need > 1 else ''}",
                    "Players from other positions will fill in. Sign a free agent, promote "
                    "from the practice squad or reorder the depth chart.",
                    [("go_depth", "Depth Chart"), ("go_fa", "Free Agents")]))

    # Game-day inactives: the user's own list no longer fits the week
    if ph in IN_SEASON and team.inactive_plan is not None:
        import front_office as fo
        got = fo.choose_inactives(lg, team, picks=team.inactive_plan.get("ids", []),
                                  eqb=team.inactive_plan.get("eqb"))
        if got["added"]:
            out.append(_item(
                "inactives", 2, f"Your inactive list leaves {got['dressed'] + len(got['added'])} dressed "
                                f"(the limit is {got['limit']})",
                "Injuries or roster moves changed the numbers. The head coach will sit "
                f"{len(got['added'])} more unless you update the list on the Depth Chart's Game Day tab.",
                [("go_inactives", "Game Day")]))
        elif got["dressed"] < got["limit"]:
            out.append(_item(
                "inactives", 3, f"Only {got['dressed']} of {got['limit']} game-day spots are used",
                "Your inactive list sits more players than it has to. Dress more on the Depth Chart's "
                "Game Day tab, or let the head coach pick.",
                [("go_inactives", "Game Day")]))

    # The waiver wire on cut day
    if ph == "regular" and lg.ps_build and waivers.wire(lg):
        n = sum(1 for p in waivers.wire(lg) if p.waived["from"] != team.abbr)
        out.append(_item(
            "wire", 3, f"{n} players on waivers after the final cuts",
            "Young players the other clubs cut or want on their practice squads. Claim any of them before the first game: "
            "the worst club that wants a player gets him.",
            [("go_fa", "Free Agency")]))

    # Roster limit
    if ph in ("preseason",) + IN_SEASON:
        over = fa.active_count(team) - settings["roster_size"]
        if over > 0:
            out.append(_item(
                "roster", 1, f"{over} over the {settings['roster_size']}-man roster limit",
                "Release players or move young ones to the practice squad. "
                + ("The lowest-value players are cut automatically when camp ends."
                   if ph == "preseason" else ""),
                [("go_roster", "Roster")]))

    # Salary cap
    space = team.cap_space(lg.salary_cap)
    if space < 0:
        out.append(_item(
            "cap", 1, f"{fmt_money(-space)} over the salary cap",
            "Restructure deals, or release or trade players, to get under the cap.",
            [("go_finances", "Finances")]))

    # Pre-draft visits
    if homework.is_open(lg) and ph != "draft" and homework.visits_left(lg, team) > 0:
        left = homework.visits_left(lg, team)
        out.append(_item(
            "visits", 3, f"{left} pre-draft visits left",
            "Bring prospects in to learn what they are like and let your doctors look again. Your scouts use any you "
            "leave when the draft begins.",
            [("go_draft", "Draft")]))

    # Draft day
    if ph == "draft":
        mine = [(r, pk) for r, pk, a in lg.draft_order[lg.draft_index:] if a == team.abbr]
        if mine:
            out.append(_item(
                "draft", 1, f"{len(mine)} draft pick{'s' if len(mine) > 1 else ''} to make",
                "Next: " + ", ".join(f"R{r} #{pk}" for r, pk in mine[:5])
                + ". Continuing auto-drafts any picks you haven't used.",
                [("go_draft", "Draft")]))

    out.sort(key=lambda it: it["priority"])
    return out


def urgent_count(lg):
    return sum(1 for it in action_items(lg) if it["priority"] == 1)


def act(lg, item, action):
    """Run an inline action that needs no dialog. Returns (ok, message)."""
    if action == "accept_offer":
        return market.accept_offer(lg, item["offer"])
    if action == "decline_offer":
        market.decline_offer(lg, item["offer"])
        return True, "Offer declined."
    if action in ("system_yes", "system_no"):
        return identity.answer(lg, action == "system_yes")
    p = lg.find_player(item["pid"]) if item.get("pid") is not None else None
    if p is None:
        return False, "That player is no longer here."
    if action == "withdraw":
        bidding.withdraw(lg, p)
        return True, f"You are out of the bidding for {p.name}."
    if action == "place_ir":
        return rr.place_ir(lg, lg.user_team, p)
    if action in ("match_sheet", "let_go"):
        left, msg = tenders.answer(lg, item["offer"], action == "match_sheet")
        return item["offer"] not in lg.offer_sheets, msg
    if action in ("ps_keep", "ps_let"):
        return waivers.answer_bid(lg, item["offer"], action == "ps_keep")
    if ":" in action:
        return tenders.run(lg, lg.user_team, p, action)
    return False, f"Unknown action {action}"
