"""
vacation.py — the user's staff runs his club while he simulates several weeks at once.

When a multi-week sim starts the user chooses whether his head coach and staff look after
the club while he is away, and what happens to trade offers that come in. While the staff
is in charge (Team.vacation) the user's club goes through the same weekly calls as a CPU
club, with the same people making them:

- depth chart: his head coach orders every slot with a CPU staff's eye (Team.depth_score:
  tape, a name, a high pick's investment, an injured player eased back in), with the user's
  own starters as the incumbents to beat, out-of-position starters and two-way roles when
  they are clearly better, and the in-game quarterback pull;
- game day: the head coach picks the inactives (front_office.choose_inactives); the user's
  injury policy and rotation choices stay, as they are standing orders;
- injuries and the roster: injured reserve both ways, injury replacements from free agency
  when the street has a clearly better player than the backup (front_office.injury_cover),
  practice squad promotions, cheap signings when a position runs short, and a cut to make
  room when it must (free_agency.in_season_moves);
- trade offers: stop the sim, turn every offer down, or let the staff take the clearly good
  ones (judge_offer) and turn down the rest.

What stays the user's: plans, contracts, holdouts, training, tactics and game plans,
position changes and free agency beyond injury cover. When the sim ends the user gets a
summary of what changed, and may go back to his own depth chart as it was when he left
(the staff's chart stays otherwise, so the injuries it worked around are still covered).

Data in lg.vacation while away; lg.vacation_last keeps the summary and the user's saved
chart until the next sim. Old saves have neither (League defaults).
"""
import copy

import benching
import market
from position_fit import STARTERS
from ratings import POSITIONS
from settings import settings
from trades import asset_label, is_pick, trade_value

TRADE_CHOICES = {
    "stop": "Stop the sim so I can decide",
    "reject": "Turn every offer down",
    "accept": "Let my staff accept clearly good offers",
}
# Offers bring back about 0.86 of what the player is worth to the user's club (nine in ten between 0.6 and
# 1.26): about one offer for a starter in eight clears this bar.
ACCEPT_EDGE = 1.05        # value back over value out before the staff says yes
STARTER_EDGE = 1.10       # ...when the player asked for starts for us
MAX_LINES = 30            # per section of the summary (a season away changes half the roster)
SLOTS = list(POSITIONS)


def active(lg):
    v = getattr(lg, "vacation", None)
    return bool(v) and v.get("abbr") == lg.user_abbr


def prefs(lg, stop_offer_default=True):
    """The choices the user made last time in this league (shown again at the next sim)."""
    p = getattr(lg, "vacation_prefs", None) or {}
    return {"staff": p.get("staff", True),
            "trades": p.get("trades", "stop" if stop_offer_default else "reject")}


def _starters(team):
    return {slot: [p.id for p in team.depth(slot)[:STARTERS[slot]]] for slot in SLOTS}


def _status(p):
    return "ir" if p.ir else "ps" if p.ps else "active"


def begin(lg, staff=True, trades="stop"):
    """The user leaves: remember where things stand and hand the club to his staff."""
    team = lg.user_team
    if team is None:
        return None
    if trades not in TRADE_CHOICES:
        trades = "stop"
    lg.vacation_prefs = {"staff": bool(staff), "trades": trades}
    state = {
        "abbr": team.abbr, "staff": bool(staff), "trades": trades,
        "since": (lg.year, lg.week_label),
        "roster": {p.id: (_status(p), p.name, p.position) for p in team.roster},
        "starters": _starters(team),
        "games": [], "seen": (lg.year, len(lg.team_results(team.abbr))),
        "offers": [], "saved": None,
    }
    if staff:
        state["saved"] = {
            "depth_overrides": copy.deepcopy(team.depth_overrides),
            "depth_locks": copy.deepcopy(team.depth_locks),
            "depth_auto": team.depth_auto,
            "inactive_plan": copy.deepcopy(team.inactive_plan),
        }
        # the starters the user picked are the ones the head coach has to be talked out of
        team.cpu_starters = benching.snapshot(team, [s for s in SLOTS if s not in ("K", "P")], STARTERS)
        team.vac_places = {s: list(team.depth_overrides.get(s, [])) for s in (team.depth_locks or {})}
        team.depth_overrides = {}
        team.depth_auto = False
        team.inactive_plan = None
        team.vacation = True
        import front_office as fo
        fo.weekly_depth(lg, team, news=False)       # the staff's chart for the first game
    for o in getattr(lg, "trade_offers", []) or []:
        o["vac_seen"] = True              # offers he had already seen stay his to answer
    lg.vacation = state
    return state


# ── Trade offers while away ───────────────────────────────────────────────────

def judge_offer(lg, offer):
    """(yes, reason): would the user's staff take this offer?"""
    team = lg.user_team
    give, get = market.offer_assets(lg, offer)        # they give `give`, want `get`
    if any(a is None for a in give + get):
        return False, "the offer is no longer valid"
    vin = sum(trade_value(a, lg, team) for a in give)
    vout = sum(trade_value(a, lg, team) for a in get)
    starters = team.starter_ids()
    ours = [a for a in get if not is_pick(a)]
    if any(p.position == "QB" and p.id in starters for p in ours):
        return False, "the staff will not trade the starting quarterback without you"
    edge = STARTER_EDGE if any(p.id in starters for p in ours) else ACCEPT_EDGE
    if vin < vout * edge:
        return False, "not enough coming back"
    return True, "a clear gain in value"


def _settle_roster(lg):
    """After a trade: back to a full, legal roster and a fresh chart before the next game."""
    if lg.phase not in ("regular", "playoffs"):
        return
    import free_agency as fa
    import front_office as fo
    import roster_rules as rr
    team = lg.user_team
    if fa.active_count(team) > settings["roster_size"]:
        fa.ai_cutdown(lg, team, settings["roster_size"])
    rr.fill_active_roster(lg, team)
    fo.weekly_depth(lg, team, news=False)


def handle_offers(lg):
    """New trade offers since the last look: stop, decline or judge them. Returns a stop message or None."""
    state = getattr(lg, "vacation", None)
    if not active(lg):
        return None
    for o in list(getattr(lg, "trade_offers", []) or []):
        if o.get("vac_seen"):
            continue
        o["vac_seen"] = True
        club = lg.teams[o["from"]].full_name
        give, get = market.offer_assets(lg, o)
        what = (f"{', '.join(asset_label(lg, a) for a in give if a is not None)} for "
                f"{', '.join(asset_label(lg, a) for a in get if a is not None)}")
        if state["trades"] == "stop":
            return f"Stopped: the {club} have made you a trade offer (see Trades)."
        if state["trades"] == "accept":
            yes, why = judge_offer(lg, o)
            if yes:
                ok, msg = market.accept_offer(lg, o)
                if ok:
                    state["offers"].append(f"Accepted: the {club} gave {what} ({why}).")
                    lg.add_news("Trade", f"While you were away your staff accepted the {club}'s offer: "
                                         f"{what}.", lg.user_abbr)
                    if state["staff"]:
                        _settle_roster(lg)
                    continue
                why = msg.rstrip(".").lower()
            state["offers"].append(f"Turned down: the {club} offered {what} ({why}).")
        else:
            state["offers"].append(f"Turned down: the {club} offered {what}.")
        market.decline_offer(lg, o)
    return None


def after_step(lg):
    """After each step of the sim: the user's new results, then the trade offers."""
    state = getattr(lg, "vacation", None)
    if not active(lg):
        return None
    abbr = state["abbr"]
    games = lg.team_results(abbr)
    yr, n = state["seen"]
    if yr != lg.year:
        n = 0
    for g in games[n:]:
        me, opp = g.score_of(abbr), g.score_of(g.opponent(abbr))
        state["games"].append(("W" if me > opp else "L" if me < opp else "T", me, opp, g.opponent(abbr)))
    state["seen"] = (lg.year, len(games))
    return handle_offers(lg)


# ── Coming back ───────────────────────────────────────────────────────────────

def _record(games):
    w = sum(1 for g in games if g[0] == "W")
    l = sum(1 for g in games if g[0] == "L")
    t = sum(1 for g in games if g[0] == "T")
    return f"{w}-{l}" + (f"-{t}" if t else "")


def _changes(lg, state, team):
    """What the staff changed: roster moves and new starters, in plain lines."""
    out = {"roster": [], "depth": [], "injured": []}
    before = state["roster"]
    now = {p.id: p for p in team.roster}
    for pid, p in now.items():
        if pid not in before:
            out["roster"].append(f"Joined: {p.position} {p.name} ({p.ovr} OVR)")
            continue
        old, new = before[pid][0], _status(p)
        if old != new:
            what = {("active", "ir"): "Placed on injured reserve", ("ir", "active"): "Back from injured reserve",
                    ("ps", "active"): "Promoted from the practice squad",
                    ("active", "ps"): "Moved to the practice squad"}.get((old, new), f"Now {new}")
            out["roster"].append(f"{what}: {p.position} {p.name}")
    for pid, (_st, name, pos) in before.items():
        if pid not in now:
            p = lg.find_player(pid)
            where = (f"now with the {lg.teams[p.team].name}" if p is not None and p.team and p.team in lg.teams
                     else "released" if p is not None and p.team is None else "retired")
            out["roster"].append(f"Left: {pos} {name} ({where})")
    byid = {p.id: p for p in team.roster}
    if lg.phase in ("regular", "playoffs"):
        job = {p.id: slot for slot in SLOTS for p in team.depth(slot)[:STARTERS[slot]]}
        for slot in SLOTS:
            old = state["starters"].get(slot, [])
            new = [p.id for p in team.depth(slot)[:STARTERS[slot]]]
            gone = [q for q in old if q not in new]
            for pid in new:
                if pid in old or pid not in byid:
                    continue
                p = byid[pid]
                why = ""
                if gone:
                    qid = gone.pop(0)
                    q = byid.get(qid)
                    if q is None:
                        why = f" for {before[qid][1]}, who left" if qid in before else ""
                    elif q.is_injured or q.ir:
                        why = f" for {q.name} (injured)"
                    elif q.id in job:
                        why = f" for {q.name} (now starting at {job[q.id]})"
                    else:
                        why = f" ahead of {q.name}"
                out["depth"].append(f"{slot}: {p.name} ({p.ovr_at(slot)}) starts{why}")
    for p in sorted(team.roster, key=lambda x: -x.ca):
        if p.injury and p.injury.get("weeks", 0) > 0 and (p.id in {i for v in state["starters"].values() for i in v}):
            out["injured"].append(f"{p.position} {p.name}: {p.injury['name'].lower()}, "
                                  f"{p.injury['weeks']} more week{'s' if p.injury['weeks'] != 1 else ''}")
    return out


def _hand_back(team, saved):
    """
    The user's own setup again, with the staff's order in the slots he had ordered himself and
    wherever its starters differ from the automatic chart. Other slots go on sorting themselves.
    Returns True when that leaves something he may want to undo (restore_chart).
    """
    import packages
    slots = POSITIONS + packages.PACKAGE_ORDER
    staff = {slot: [p.id for p in team.full_depth(slot)] for slot in slots}
    first = {slot: [p.id for p in team.depth(slot)[:STARTERS[slot]]] for slot in SLOTS}
    mine = saved["depth_overrides"]
    team.vacation = False
    team.vac_places = None
    team.cpu_oop = team.cpu_starters = team.cpu_role = None
    team.depth_overrides = copy.deepcopy(mine)
    team.depth_auto = saved["depth_auto"]
    team.inactive_plan = copy.deepcopy(saved["inactive_plan"])
    if team.depth_auto:
        return False                        # his chart sorts itself: nothing to keep or undo
    auto = {slot: [p.id for p in team.depth(slot)[:STARTERS[slot]]] for slot in SLOTS}
    chart = {slot: ids for slot, ids in staff.items() if mine.get(slot) and ids != mine[slot]
             or not mine.get(slot) and slot in first and first[slot] != auto[slot]}
    team.depth_overrides.update(chart)
    if chart:
        team.inactive_plan = None           # his old list was made for another chart
    return bool(chart)


def end(lg):
    """The user is back: hand the club back and say what happened. Returns the summary (or None)."""
    state = getattr(lg, "vacation", None)
    lg.vacation = None
    if not state:
        return None
    team = lg.teams.get(state["abbr"])
    summary = {"since": state["since"], "until": (lg.year, lg.week_label), "staff": state["staff"],
               "trades": state["trades"], "games": state["games"], "record": _record(state["games"]),
               "offers": list(state["offers"]), "roster": [], "depth": [], "injured": [],
               "saved": state.get("saved"), "abbr": state["abbr"]}
    if team is None:
        return summary
    summary.update(_changes(lg, state, team))
    if state["staff"] and team.vacation:
        if not _hand_back(team, state["saved"]):
            summary["saved"] = None
    lg.vacation_last = summary
    return summary


def restore_chart(lg):
    """Go back to the depth chart and inactive list the user had when he left."""
    s = getattr(lg, "vacation_last", None)
    team = lg.user_team
    if not s or not s.get("saved") or team is None or s.get("abbr") != team.abbr:
        return False
    saved = s["saved"]
    ids = {p.id for p in team.roster}
    team.depth_overrides = {slot: [i for i in lst if i in ids]
                            for slot, lst in copy.deepcopy(saved["depth_overrides"]).items()}
    team.depth_locks = copy.deepcopy(saved.get("depth_locks"))
    team.depth_auto = bool(saved.get("depth_auto"))
    plan = copy.deepcopy(saved.get("inactive_plan"))
    if plan:
        plan["ids"] = [i for i in plan.get("ids", []) if i in ids]
        if plan.get("eqb") not in ids:
            plan["eqb"] = None
    team.inactive_plan = plan
    s["saved"] = None
    return True


def summary_text(s):
    """Plain lines for the welcome-back window."""
    if not s:
        return []
    lines = []
    yr0, lab0 = s["since"]
    yr1, lab1 = s["until"]
    span = f"{lab0} {yr0}" + (f" to {lab1} {yr1}" if (yr0, lab0) != (yr1, lab1) else "")
    lines.append(f"Away: {span}." + (f" Record while away: {s['record']}." if s["games"] else ""))
    if not s["staff"]:
        lines.append("Your staff did not run the club: your depth chart and roster were left as they were.")
    for key, head in (("depth", "New starters"), ("roster", "Roster moves"), ("injured", "Starters injured now"),
                      ("offers", "Trade offers")):
        if s.get(key):
            lines.append(f"{head}:")
            lines += [f"  {x}" for x in s[key][:MAX_LINES]]
            if len(s[key]) > MAX_LINES:
                lines.append(f"  and {len(s[key]) - MAX_LINES} more")
    if s["staff"] and not (s.get("depth") or s.get("roster")):
        lines.append("Your staff made no changes to the depth chart or the roster.")
    return lines
