"""
development.py — how players grow, peak and decline.

A player's yearly change is driven by many factors, each mattering more or
less depending on where he is in his career:

  Age & position curve   Running backs peak early and fall fast; quarterbacks,
                          linemen and kickers last longer.
  Talent gap (PA - CA)    Room left to grow.
  Work rate & ambition    Hard workers develop faster and decline slower.
  Coaching & facilities   The head coach's development rating and the
                          team's training facilities.
  Playing time            Starters develop faster than players stuck on the
                          bench.
  Durability & injuries   Missed time stunts growth; fragile bodies age worse.
  Reputation              Famous players with a poor work ethic can get
                          complacent.
  Morale                  Unhappy players develop slower.
  Team culture            A winning club and a good locker room (locker_room.py)
                          help young players grow a little faster.
  Chance                  Late bloomers, breakouts and busts happen, and any
                          established player can make a leap or drop off
                          (veteran_swing).

Growth goes into real attributes: young players add strength and technique,
veterans keep their football IQ while their speed fades.
"""
import math
import random

from ratings import (POSITION_WEIGHTS, PHYSICAL_ATTRS, MENTAL_ATTRS, ATHLETIC_ATTRS,
                     AGE_CURVES, compute_ca)
from settings import settings


# How fast each kind of skill grows, against the football skills of his position. A player grows as a whole: at his
# best he has the mix of skills `player.generate_player` gives a man of his level, side skills (a back's receiving, a
# corner's hands) and football sense included. Growth that follows the rating formula instead makes every generation more
# lopsided: after 20 seasons quarterbacks threw 8 points more accurately and defenders read plays 12 points worse than
# players of the same overall in a new league, and passing numbers climbed all the way.
GROW_ATHLETIC = (0.65, 0.20)   # up to 23, after: speed is mostly born
GROW_STRENGTH = (0.7, 0.35)    # up to 25, after
GROW_MENTAL = (1.2, 1.5)       # up to 23, after
GROW_STAMINA = 0.5
GROW_OTHER_SENSE = 0.55        # football sense his position isn't rated on


def _weights_for_change(player, growing):
    from ratings import ATTRIBUTES
    from player import CROSS_SKILLS
    w = {}
    pos_w = POSITION_WEIGHTS[player.position]
    side = CROSS_SKILLS.get(player.position, {})
    young = player.years_to_peak() > 0
    focus = getattr(player, "training_focus", None)
    second = getattr(player, "train_pos", None)
    if second == player.position or second not in POSITION_WEIGHTS:
        second = None
    for attr in player.attrs:
        base = pos_w.get(attr, 0.0)
        if growing:
            if base > 0 or attr in side:
                rate = 1.0
            elif attr in MENTAL_ATTRS:
                rate = GROW_OTHER_SENSE
            else:
                continue
            if attr in ATHLETIC_ATTRS:
                rate *= GROW_ATHLETIC[player.age > 23]
            elif attr == "stamina":
                rate *= GROW_STAMINA
            elif attr == "strength":
                rate *= GROW_STRENGTH[player.age > 25]
            elif attr in MENTAL_ATTRS:
                rate *= GROW_MENTAL[player.age > 23]
            if focus and ATTRIBUTES[attr][2] == focus:
                rate *= 2.5
            w[attr] = rate
        elif young:
            # a young player who goes backwards loses his technique and confidence, not his body
            if base <= 0 or attr in PHYSICAL_ATTRS or attr in ATHLETIC_ATTRS:
                continue
            w[attr] = base
        else:
            if attr in ATHLETIC_ATTRS:
                mult = 3.2
            elif attr in ("stamina", "strength"):
                mult = 1.6
            elif attr == "injury_resistance":
                mult = 1.2
            elif attr in MENTAL_ATTRS:
                mult = 0.15
            elif attr in PHYSICAL_ATTRS:
                mult = 1.0
            else:
                mult = 0.7
            if focus and ATTRIBUTES[attr][2] == focus:
                mult *= 0.5
            w[attr] = (base + 0.4) * mult
    if growing and second:
        # practising a second position builds a little of what it asks for
        asks = POSITION_WEIGHTS[second]
        usual = sum(asks.values()) / len(asks)
        for attr, k in asks.items():
            if attr in player.attrs and attr not in pos_w and attr not in ATHLETIC_ATTRS:
                w[attr] = w.get(attr, 0.0) + 0.35 * k / usual
    return w


def _apply_ca_change(player, target):
    """Move attributes one point at a time until CA reaches `target`."""
    pos = player.position
    current = compute_ca(player.attrs, pos)
    # a player converting to a new position is rated below his raw formula until he learns it
    target += current - player.ca
    growing = target > current
    weights = _weights_for_change(player, growing)
    keys = list(weights)
    vals = [weights[k] for k in keys]
    if not keys:
        return
    guard = 0
    while guard < 400:
        guard += 1
        current = compute_ca(player.attrs, pos)
        if growing and current >= target:
            break
        if not growing and current <= target:
            break
        attr = random.choices(keys, weights=vals, k=1)[0]
        step = 1 if growing else -1
        nv = player.attrs[attr] + step
        if 1 <= nv <= 99:
            player.attrs[attr] = nv


# ── Scheme fit ────────────────────────────────────────────────────────────────
# Archetypes a system gets the most out of (+) and ones it wastes (-).
SCHEME_FIT = {
    "Air Raid":      {"+": {"Slot", "Route Technician", "Pocket Passer", "Gunslinger", "Receiving Back",
                            "Pass Protector", "Pass Pro"},
                      "-": {"Blocking TE", "Lead Blocker", "Power Back", "Mauler"}},
    "West Coast":    {"+": {"Field General", "Possession", "Route Technician", "Receiving Back", "Complete TE"},
                      "-": {"Gunslinger", "Deep Threat"}},
    "Pro Style":     {"+": {"Pocket Passer", "Field General", "Complete TE", "Workhorse", "Balanced"},
                      "-": {"Scrambler"}},
    "Air Coryell":   {"+": {"Gunslinger", "Deep Threat", "Vertical Threat", "Contested Catch"},
                      "-": {"Game Manager"}},
    "Run and Shoot": {"+": {"Slot", "Deep Threat", "Route Technician"},
                      "-": {"Blocking TE", "Lead Blocker"}},
    "Spread Option": {"+": {"Dual Threat", "Scrambler", "Speed Back", "Elusive Back", "Zone Mover"},
                      "-": {"Pocket Passer", "Lead Blocker"}},
    "Power Run":     {"+": {"Power Back", "Workhorse", "Mauler", "Road Grader", "Blocking TE", "Lead Blocker"},
                      "-": {"Slot", "Receiving Back"}},
    "Zone Run":      {"+": {"Zone Mover", "Elusive Back", "Workhorse", "Complete TE"},
                      "-": {"Mauler"}},
    "Pistol":        {"+": {"Dual Threat", "Power Back", "Workhorse", "Zone Mover", "Complete TE"},
                      "-": {"Pocket Passer", "Receiving TE"}},
    "Wing-T":        {"+": {"Power Back", "Lead Blocker", "Blocking TE", "Zone Mover", "Road Grader",
                            "Game Manager"},
                      "-": {"Gunslinger", "Slot", "Receiving TE", "Receiving Back"}},
    "Flexbone":      {"+": {"Dual Threat", "Scrambler", "Lead Blocker", "Speed Back", "Zone Mover",
                            "Deep Threat"},
                      "-": {"Pocket Passer", "Receiving TE", "Slot", "Pass Protector", "Pass Pro"}},
    "4-3 Over":      {"+": {"Penetrator", "Complete Edge", "Mike", "Sideline to Sideline"}, "-": {"Nose Tackle"}},
    "3-4 Two Gap":   {"+": {"Nose Tackle", "Power Rusher", "Thumper", "Edge Setter"}, "-": {"Penetrator"}},
    "Tampa 2":       {"+": {"Zone Corner", "Coverage LB", "Speed Rusher", "Free Safety"}, "-": {"Press Corner"}},
    "46 Blitz":      {"+": {"Blitzer", "Strong Safety", "Man Corner", "Penetrator"}, "-": {"Zone Corner"}},
    "Cover 3":       {"+": {"Zone Corner", "Free Safety", "Speed Rusher"}, "-": {"Slot Corner"}},
    "Press Man":     {"+": {"Press Corner", "Man Corner", "Hybrid"}, "-": {"Zone Corner"}},
    "Two-High Match": {"+": {"Hybrid", "Coverage LB", "Slot Corner", "Free Safety"}, "-": {"Thumper"}},
    "Zone Blitz":    {"+": {"Blitzer", "Interior Rusher", "Zone Corner", "Complete Edge"}, "-": {"Nose Tackle"}},
    "Three-High":    {"+": {"Hybrid", "Free Safety", "Strong Safety", "Coverage LB", "Nose Tackle"},
                      "-": {"Press Corner", "Thumper"}},
    "Erhardt-Perkins": {"+": {"Field General", "Route Technician", "Slot", "Complete TE", "Receiving Back",
                              "Pass Pro"},
                        "-": {"Scrambler", "Blocking TE"}},
    "Veer and Shoot": {"+": {"Gunslinger", "Dual Threat", "Deep Threat", "Speed Back", "Zone Mover",
                             "Vertical Threat"},
                       "-": {"Blocking TE", "Lead Blocker", "Mauler", "Game Manager"}},
    "Wide 9 Attack": {"+": {"Speed Rusher", "Penetrator", "Sideline to Sideline", "Free Safety"},
                      "-": {"Nose Tackle", "Edge Setter"}},
    "Sim Pressure":  {"+": {"Hybrid", "Blitzer", "Coverage LB", "Interior Rusher", "Zone Corner"},
                      "-": {"Thumper", "Press Corner"}},
    "Wide Zone":     {"+": {"Zone Mover", "Elusive Back", "Lead Blocker", "Route Technician", "Complete TE",
                            "Field General"},
                      "-": {"Mauler", "Gunslinger"}},
}

OFF_POS = {"QB", "RB", "FB", "WR", "TE", "OT", "IOL"}


def scheme_fit(player, team):
    if team is None or not player.archetype:
        return 0
    scheme = team.coach.off_scheme if player.position in OFF_POS else team.coach.def_scheme
    fit = SCHEME_FIT.get(scheme, {})
    if player.archetype in fit.get("+", ()):
        return 1
    if player.archetype in fit.get("-", ()):
        return -1
    return 0


def _mentor(player, team):
    """A respected veteran at the same position who takes a young player under his wing."""
    if team is None or player.age > 25:
        return None
    for v in team.roster:
        if v is player or v.position != player.position or v.age < 29:
            continue
        if v.attrs.get("leadership", 50) >= 70 and v.hidden.get("work_rate", 50) >= 65:
            return v
    return None


def _ca_to_ovr_delta(player, d_ca):
    from ratings import OVR_ANCHORS, OVR_SPREAD
    return d_ca * OVR_SPREAD / OVR_ANCHORS[player.position][1]


FACTOR_LABELS = {
    "speed": "Development speed",
    "age": "Age & career stage", "talent": "Untapped potential", "work": "Work ethic",
    "ambition": "Ambition", "coaching": "Coaching", "facilities": "Facilities",
    "playing_time": "Playing time", "production": "On-field production",
    "injury": "Injuries", "morale": "Morale", "complacency": "Complacency",
    "scheme": "Scheme fit", "mentor": "Veteran mentor", "contract": "Contract year",
    "culture": "Team culture", "durability": "Durability", "luck": "Natural variation",
    "second_position": "Second-position training",
}


SEASON_SNAPS = 17 * 62          # a unit's snaps in a season (offense or defense)
# Growth from playing time: PT_BASE + share * 0.52, and potential drifts by (share - PT_DRIFT_MID) * 1.5.
# Re-centred when CPU staffs started playing their young players more (benching.py: tape and draft-pick
# investment) so league talent holds where it was (was 0.76 and 0.40).
PT_BASE = 0.73
PT_DRIFT_MID = 0.45


def snap_share(player, gs):
    """His share of last season's playing time: starts, or snaps for a rotation player or a fill-in."""
    return max(min(1.0, gs / 17.0), min(1.0, (player.last_season_snaps or 0) / SEASON_SNAPS))


def yearly_change(player, team, gp=None, gs=None, last_season=None, detail=False):
    """
    Expected CA change this offseason (can be negative).
    With detail=True returns (change, base, {factor: multiplier}).
    """
    grow, prime_end, severity = player.curve()
    age = player.age
    h = player.hidden
    gap = max(0, player.pa - player.ca)
    work = h.get("work_rate", 50)
    amb = h.get("ambition", 50)
    gp = player.last_season_gp if gp is None else gp
    gs = player.last_season_gs if gs is None else gs

    import staff as staff_mod
    coach_dev = staff_mod.dev_rating(team, player.position) if team else 8
    facilities = team.facilities if team else 6
    ev = getattr(player, "season_eval", None) or {}
    if ev.get("year") != last_season:
        ev = {}

    m = {}
    m["speed"] = player.dev_rate()
    m["work"] = 0.60 + work / 100.0 * 0.75
    m["ambition"] = 0.88 + amb / 100.0 * 0.22
    m["coaching"] = 0.49 + coach_dev / 20.0 * 0.90      # 1.0 for a league-average staff (about 11.4)
    m["facilities"] = 0.86 + facilities / 20.0 * 0.28
    # Playing time: snaps matter more than the depth chart
    share = max(snap_share(player, gs), min(0.5, gp / 34.0))
    if getattr(player, "was_ps", None) == last_season and gp < 4:
        m["playing_time"] = 0.88            # practice reps every day, but no games
    elif player.years_pro == 0 and gp == 0:
        m["playing_time"] = 0.85
    else:
        m["playing_time"] = PT_BASE + share * 0.52
    # Production relative to his ability (outplaying his rating builds confidence)
    if ev.get("prod_pct") is not None and gp >= 4:
        m["production"] = 1.0 + (ev["prod_pct"] - ev.get("ca_pct", 0.5)) * 0.35
    weeks_missed = sum(w for (yr, _, w) in player.injury_history if yr == last_season)
    if weeks_missed >= 4:
        m["injury"] = 0.88 if weeks_missed < 10 else 0.62
    m["morale"] = 0.9 + player.morale / 100.0 * 0.2
    if player.reputation > 70 and work < 45:
        m["complacency"] = 0.85
    fit = scheme_fit(player, team)
    if fit:
        m["scheme"] = 1.06 if fit > 0 else 0.95
    if _mentor(player, team) is not None:
        m["mentor"] = 1.10
    tp = getattr(player, "train_pos", None)
    if tp and tp != player.position:
        m["second_position"] = 0.93            # practice time split with a second position
    if getattr(player, "contract_year", None) == last_season:
        m["contract"] = 1.0 + amb / 100.0 * 0.10
    if team is not None and team.history and team.history[-1]["year"] == last_season:
        hist = team.history[-1]
        g = max(1, hist["w"] + hist["l"] + hist["t"])
        pct = (hist["w"] + 0.5 * hist["t"]) / g
        if pct >= 0.65:
            m["culture"] = 1.03
        elif pct <= 0.30:
            m["culture"] = 0.97
    import locker_room
    import coaching
    room = locker_room.development(player, team) * coaching.development(player, team)
    if abs(room - 1.0) >= 0.002:
        m["culture"] = m.get("culture", 1.0) * room       # a winning club and a good room

    mult = 1.0
    for v in m.values():
        mult *= v

    if age < grow:
        # A share of the room left to his ceiling, whatever his age. It does not speed up to make
        # up lost time: a player who develops slowly or never plays runs out of years short of it.
        expected = gap * growth_share(player) * settings["growth_rate"] * mult
        change = expected * random.lognormvariate(GROWTH_LUCK_MU, GROWTH_LUCK_SD) \
            + random.gauss(0, GROWTH_WOBBLE)
    elif age <= prime_end:
        wear = 0.0 if age < grow + 2 else 0.8 + (age - grow - 2) * 0.35
        expected = gap * growth_share(player) * PRIME_SHARE * settings["growth_rate"] * mult - wear
        m["age"] = None
        base_age = -wear
        change = expected + random.gauss(0, 2.4)
    else:
        years_past = age - prime_end
        # Decline eases in rather than starting on a set birthday
        loss = severity * (0.55 + 0.45 * years_past) if years_past < 1 else \
            severity * (1 + 0.35 * (years_past - 1))
        base = -loss * settings["decline_rate"]
        # In decline the multipliers mostly *slow the fall*
        slow = (1.25 - work / 100.0 * 0.5) * (1.12 - player.a("injury_resistance") / 100.0 * 0.25)
        if m.get("production"):
            slow *= max(0.75, min(1.15, 2.0 - m["production"]))
        slow *= 1.0 - (coach_dev - 10) * 0.012
        expected = base * slow
        change = -max(0.0, random.gauss(-expected, -expected * 0.35 + 1.0))
        m = {"work": None, "durability": None, "production": m.get("production"),
             "coaching": None}
        if not detail:
            return change
        return change, expected, {"__decline__": slow, **{k: v for k, v in m.items() if v is not None}}
    if not detail:
        return change
    out = {k: v for k, v in m.items() if v is not None}
    if age >= grow and age <= prime_end:
        out["__wear__"] = base_age
    return change, expected, out


def _shown_ratio(player, change_ca):
    """How much of a change in ability shows in his OVR (less at the bottom and the very top of the scale)."""
    from ratings import _grade, shown_from_grade
    step = change_ca if abs(change_ca) >= 1 else 1.0
    now, before = (shown_from_grade(_grade(ca, player.position)) for ca in (player.ca, player.ca - step))
    return (now - before) / _ca_to_ovr_delta(player, step)


def _report(player, team, year, change_ca, expected_ca, factors, note, stage):
    """
    The staff's explanation of the offseason. Accuracy depends on the coaches:
    good development staff see the real causes, poor ones guess.
    """
    import staff as staff_mod
    acc = staff_mod.dev_rating(team, player.position) if team else 6
    noise = max(0.2, (20 - acc) / 20.0 * 1.6)
    items = []
    total_ovr = _ca_to_ovr_delta(player, change_ca)
    exp_ovr = _ca_to_ovr_delta(player, expected_ca)
    if stage == "decline":
        items.append(("age", -abs(exp_ovr) if exp_ovr < 0 else exp_ovr))
        slow = factors.get("__decline__", 1.0)
        # Work ethic / durability slowing the decline show up as positives
        if slow < 1.0:
            items.append(("work", abs(exp_ovr) * (1 - slow) * 0.6))
            items.append(("durability", abs(exp_ovr) * (1 - slow) * 0.4))
        elif slow > 1.0:
            items.append(("work", -abs(exp_ovr) * (slow - 1) * 0.6))
            items.append(("durability", -abs(exp_ovr) * (slow - 1) * 0.4))
    else:
        mults = {k: v for k, v in factors.items() if not k.startswith("__")}
        wear_ovr = _ca_to_ovr_delta(player, factors.get("__wear__", 0.0))
        gross = exp_ovr - wear_ovr
        total_mult = 1.0
        for v in mults.values():
            total_mult *= v
        base_ovr = gross / max(0.2, total_mult)
        items.append(("talent", base_ovr))
        first = {k: base_ovr * (v - 1.0) for k, v in mults.items()}
        tot = sum(first.values())
        target = gross - base_ovr
        scale = target / tot if abs(tot) > 1e-6 else 0.0
        for k, v in first.items():
            items.append((k, v * scale))
        if wear_ovr:
            items.append(("age", wear_ovr))
    items.append(("luck", total_ovr - sum(v for _, v in items)))
    # The staff's (imperfect) view
    seen = []
    for k, v in items:
        est = v + random.gauss(0, noise)
        if abs(est) < 0.35 and k not in ("age", "talent"):
            continue
        seen.append((FACTOR_LABELS.get(k, k), round(est, 1)))
    seen.sort(key=lambda x: -abs(x[1]))
    k = _shown_ratio(player, change_ca)               # in the OVR points the user sees
    rep = {"year": year, "ovr_change": round(total_ovr * k),
           "factors": [(name, round(v * k, 1)) for name, v in seen[:7]], "note": note,
           "coach": (team.staff.get(staff_mod.POSITION_COACH.get(player.position, "STC")).name
                     if team is not None and getattr(team, "staff", None) else "Scouts"),
           "accuracy": acc, "text": _staff_quote(player, total_ovr, seen, note, stage)}
    player.dev_reports = (getattr(player, "dev_reports", None) or [])[-9:] + [rep]
    return rep


def _staff_quote(player, ovr_change, seen, note, stage):
    first = player.name.split(" ")[0]
    if note == "breakout":
        return f"Something clicked for {first} this offseason. He looks like a different player."
    if note == "late bloomer":
        return f"{first} was written off by most people. He has put it all together late."
    if note == "leap":
        return f"{first} came back from this offseason a clearly better player. Everything he worked on showed up."
    if note == "drop":
        return f"{first} didn't look like himself this offseason. We hope he finds it again."
    if note == "bust":
        return f"We're worried {first} has hit his ceiling. The tools haven't translated."
    top = seen[0][0].lower() if seen else "natural development"
    if stage == "decline":
        if ovr_change <= -4:
            return f"Father Time is catching up with {first}. He's lost a step."
        return f"{first} is managing the decline well — the experience shows."
    if ovr_change >= 4:
        return f"Big jump for {first}. {top.capitalize()} made the difference."
    if ovr_change >= 1:
        return f"Steady progress from {first}; {top} helped most."
    if ovr_change <= -2:
        return f"A frustrating year for {first}. {top.capitalize()} held him back."
    return f"{first} more or less held his level."


# A young player closes a share of the gap to his ceiling each year (growth_share), scaled by his
# development speed and everything around him (yearly_change), times some luck (a lognormal draw
# with mean GROWTH_LUCK_MEAN) plus a wobble that can cost him a year. With ordinary speed and
# circumstances he has GROWTH_LEFT of the gap still open when his growing years end; a quick
# developer who plays gets all the way, a slow one on the bench ends far short. A player who grows
# faster than his staff expected has shown them more, so part of the surprise carries into his
# ceiling, and a year that falls short lowers it.
GROWTH_LEFT = 0.16         # share of the gap an ordinary career leaves open
GROWTH_LUCK_SD = 0.45
GROWTH_LUCK_MEAN = 1.075
GROWTH_LUCK_MU = math.log(GROWTH_LUCK_MEAN) - GROWTH_LUCK_SD ** 2 / 2
GROWTH_WOBBLE = 2.4        # CA points of year-to-year noise on top
GROWTH_CARRY = 0.5
PRIME_SHARE = 0.65         # growth in his prime years, against his growing years
DRIFT_SPREAD = 1.15        # how far a young player's ceiling can drift in one offseason (x the base swing)
CEILING_FADE = 0.30        # share of the room he can no longer realistically use that he loses each year
RATE_FORM = 0.14           # how much a year of out- or underplaying his rating moves his development speed
LATE_BLOOM = 0.018         # yearly chance that a player in his prime who never got there blooms late

# Players past their growing years can still move a lot in one offseason, both ways (veteran_swing).
# Drops are a little more common than leaps, so the league's level and its number of stars hold.
VET_LEAP = 0.050           # yearly chance of a leap after an ordinary season
VET_DROP = 0.066           # yearly chance of a sudden drop after an ordinary season
VET_FORM = 1.3             # how strongly last season's play decides which of the two it is
VET_LEAP_AGE = 0.80        # the chance of a leap for each year past his prime, against the year before
VET_STAR = (80.0, 0.10)    # from this grade up, leaps get rarer and drops likelier: staying on top is hard
VET_SIZE = (11.0, 0.50)    # CA points: the middle size and the spread (lognormal), about 5 OVR points
VET_SIZE_MAX = 36.0


def season_form(player, last_season):
    """How last season went, about -1 to 1: his production, and what was expected of a player his level."""
    ev = getattr(player, "season_eval", None) or {}
    if ev.get("year") != last_season or ev.get("prod_pct") is None:
        return None
    prod = ev["prod_pct"]
    return 0.6 * (prod - ev.get("ca_pct", 0.5)) + 0.8 * (prod - 0.5)


def veteran_swing(player, last_season):
    """
    An established player's leap or drop this offseason in CA points (0 for most). A great season, hard work
    and youth make a leap likelier; a poor season, a serious injury and poor habits make a drop likelier.
    """
    grow, prime_end, _ = player.curve()
    if player.age < grow:
        return 0.0
    form = season_form(player, last_season)
    work = player.hidden.get("work_rate", 50) / 100.0
    past = max(0.0, player.age - prime_end)
    up = VET_LEAP * (0.5 + work) * VET_LEAP_AGE ** past * settings["breakout_rate"]
    down = VET_DROP * (1.5 - work) * settings["bust_rate"]
    if form is None:
        up *= 0.5                            # he barely played: little to build on
        down *= 0.7
        form = 0.0
    up *= math.exp(VET_FORM * form)
    down *= math.exp(-VET_FORM * form)
    star = math.exp(VET_STAR[1] * max(0.0, player.play_grade - VET_STAR[0]))
    up /= star
    down *= star
    if sum(w for (yr, _, w) in player.injury_history if yr == last_season) >= 8:
        up *= 0.6
        down *= 1.4
    roll = random.random()
    if roll >= up + down:
        return 0.0
    mid, sd = VET_SIZE
    size = min(VET_SIZE_MAX, mid * math.exp(random.gauss(0, sd)))
    return size if roll < up else -size


def growth_share(player):
    """
    The share of the gap to his ceiling an ordinary player on his career curve closes in a year:
    a little less at 21, a little more by the end of his growing years.
    """
    years = max(3.0, player.curve()[0] - 21.0)
    along = max(0.0, min(1.0, (player.age - 21.0) / years))
    return (1.0 - GROWTH_LEFT ** (1.0 / years)) * (0.78 + 0.44 * along)


def projected_peak(player, pa=None, rate=None, ca=None):
    """
    The CA he is on course for: his growing years run forward at his development speed in ordinary
    circumstances, without luck. pa, rate and ca are what the reader believes (default: the truth).
    """
    ca = player.ca if ca is None else ca
    pa = player.pa if pa is None else pa
    gap = max(0.0, pa - ca)
    years = player.years_to_peak()
    if years <= 0:
        return float(ca)
    rate = player.dev_rate() if rate is None else rate
    share = min(0.95, growth_share(player) * rate)
    # two more years of slower growth follow at the start of his prime
    left = (1.0 - share) ** years * (1.0 - share * PRIME_SHARE) ** 2
    return ca + gap * (1.0 - left)


def projection_path(player, pa, rate=1.0, ca=None):
    """[(age, CA)] a year at a time from now to his peak, on course for a ceiling of `pa`."""
    share = min(0.95, growth_share(player) * rate)
    v, age, end = float(player.ca if ca is None else ca), player.age, player.curve()[0]
    out = [(age, v)]
    while age < end + 1 and len(out) < 12:
        v += max(0.0, pa - v) * share * (1.0 if age < end else PRIME_SHARE)
        age += 1
        out.append((age, v))
    return out


def trend(player, year):
    """
    Which way his career is going, from the last one or two years of ratings:
    (word, OVR points a year, direction -1 to 1).
    """
    from ratings import grade_from_ca, grade_from_shown, ovr_from_ca
    hist = player.ca_history or {}
    base = max((y for y in hist if y <= year - 2), default=None)
    if base is None or base < year - 3:
        base = max((y for y in hist if y == year - 1), default=None)
    if base is None:
        return ("New", 0.0, 0)
    shown = (player.ovr - ovr_from_ca(hist[base], player.position)) / float(year - base)
    d = (player.grade - grade_from_ca(hist[base], player.position)) / float(year - base)     # sets the word
    stage = player.development_stage()
    if stage == "Declining" and d < 1.5:
        return ("Fading fast", shown, -1) if d <= -3.0 else ("Declining", shown, -1) if d < -0.5 else \
            ("Holding on", shown, 0)
    if d >= 4.0:
        return ("Surging", shown, 1)
    if d >= 1.5:
        return ("Improving", shown, 1)
    if d <= -1.5:
        return ("Slipping", shown, -1)
    if stage == "Developing":
        lo, hi = player.scouted_pot_range(10)
        room = (grade_from_shown(lo) + grade_from_shown(hi)) / 2.0 - player.grade
        return ("Stalled", shown, -1) if room >= 6 else ("Near his ceiling", shown, 0)
    return ("In his prime", shown, 0)


def _fade_ceiling(player):
    """Room he no longer has the years to use slips away, so his potential stays honest as he ages."""
    gap = player.pa - player.ca
    if gap <= 0:
        return
    lost = (player.pa - projected_peak(player)) * CEILING_FADE
    player.pa = max(player.ca, int(round(player.pa - lost)))


def _carry_growth(player, surprise):
    """Move his ceiling by part of this year's growth surprise (CA points), before the growth is capped."""
    d = GROWTH_CARRY * surprise
    if d > 0 and player.pa >= 160:
        d *= 0.5                             # the very top is hard to raise further
    d = int(round(d))
    if d:
        player.pa = max(player.ca, min(200, player.pa + d))


def _drift_potential(player, team, last_season, surprise):
    """
    A young player's ceiling isn't fixed. Every offseason before his peak it
    moves: hard work, good coaching, real snaps and strong play push it up;
    injuries, idleness and poor habits pull it down — and the younger he is,
    the more it can move.
    """
    grow = player.curve()[0]
    years = grow - player.age
    if years <= 0:
        return 0
    h = player.hidden
    import staff as staff_mod
    dev = staff_mod.dev_rating(team, player.position) if team else 8
    gs = player.last_season_gs or 0
    share = snap_share(player, gs)
    weeks_missed = sum(w for (yr, _, w) in player.injury_history if yr == last_season)
    mu = (h.get("work_rate", 50) - 50) / 50.0 * 1.2 + (h.get("ambition", 50) - 50) / 50.0 * 0.5 \
        + (dev - 10) / 10.0 * 0.8 + surprise * 2.0
    if player.years_pro > 0:
        mu += (share - PT_DRIFT_MID) * 1.5
    if weeks_missed >= 8:
        mu -= 3.0
    from player import DEV_SWING
    sd = (1.0 + min(8.0, years) * 0.75) * DRIFT_SPREAD * DEV_SWING[player.dev_profile()]
    d = random.gauss(mu - 0.6, sd)           # centred so the league's ceiling doesn't creep up
    if d > 0 and player.pa >= 160:
        d *= 0.5                             # the very top is hard to raise further
    d = int(round(d))
    player.pa = max(player.ca, min(200, player.pa + d))
    player.pa_change = (last_season, d)
    return d


def develop(player, team, last_season=None):
    """Run one offseason of development. Returns (old_ca, new_ca, note)."""
    old = player.ca
    note = None
    age = player.age
    sc = getattr(team, "scouting", 10) if team is not None else 10
    pot_before = player.scouted_pot_range(sc)
    grow, prime_end, _ = player.curve()

    # Breakouts and busts (young players only) — more likely after a big or a bad year
    ev = getattr(player, "season_eval", None) or {}
    surprise = (ev.get("prod_pct", 0.5) - ev.get("ca_pct", 0.5)) if ev.get("year") == last_season else 0.0
    _drift_potential(player, team, last_season, surprise)
    from player import DEV_SURPRISE
    swing = DEV_SURPRISE[player.dev_profile()]
    work = player.hidden.get("work_rate", 50)
    if surprise and snap_share(player, player.last_season_gs or 0) >= 0.4:
        player.set_dev_rate(player.dev_rate() * math.exp(surprise * RATE_FORM))
    if age <= grow - 1 and random.random() < (0.025 + max(0.0, surprise) * 0.06) * settings["breakout_rate"] * swing:
        player.pa = min(200, player.pa + random.randint(6, 20))
        player.set_dev_rate(player.dev_rate() * 1.15)
        note = "breakout"
    elif age <= grow - 1 and random.random() < (0.045 + max(0.0, -surprise) * 0.06) * settings["bust_rate"] * swing:
        player.pa = max(player.ca, player.pa - random.randint(10, 32))
        player.set_dev_rate(player.dev_rate() * 0.75)
        note = "bust"
    elif grow <= age <= prime_end and random.random() < \
            LATE_BLOOM * (0.4 + work / 80.0 + max(0.0, surprise) * 3.0) * settings["breakout_rate"]:
        # it clicks late: he has a few growing years again
        player.pa = min(200, max(player.pa, player.ca) + random.randint(12, 34))
        player.bloom_late(random.uniform(1.5, 3.0))
        player.set_dev_rate(max(1.3, player.dev_rate()))
        note = "late bloomer"
        grow, prime_end, _ = player.curve()

    change, expected, factors = yearly_change(player, team, last_season=last_season, detail=True)
    if age < grow and note is None:
        _carry_growth(player, change - expected * GROWTH_LUCK_MEAN)
    swing = veteran_swing(player, last_season) if note is None else 0.0
    if swing:
        change = max(0.0, change) + swing if swing > 0 else min(0.0, change) + swing
        note = "leap" if swing > 0 else "drop"
        if swing > 0:
            player.pa = min(200, max(player.pa, int(round(player.ca + change))))
    if note in ("breakout", "late bloomer"):
        change = max(0.0, change) + max(0, player.pa - player.ca) * 0.35
    target = int(round(player.ca + change))
    if change > 0:
        target = min(target, player.pa)
    target = max(1, min(200, target))
    if target != player.ca:
        _apply_ca_change(player, target)

    # Experience: football IQ keeps growing with snaps
    if age <= 33 and player.last_season_gp >= 6:
        for attr in random.sample(MENTAL_ATTRS, 2):
            if POSITION_WEIGHTS[player.position].get(attr, 0) > 0 and random.random() < 0.6:
                player.attrs[attr] = min(99, player.attrs[attr] + 1)
    # Durability is his body's make-up and does not erode with age: the risk that rises as he ages
    # is his body clock (injuries.age_mult), so the two are not counted twice.
    player.recalc()
    if player.ca > player.pa:
        player.pa = player.ca
    _fade_ceiling(player)
    if age > prime_end:
        player.pa = player.ca          # past his prime, his ceiling is what he is
    player.last_change = player.ca - old
    stage = "decline" if age > prime_end else "growth" if age < grow else "prime"
    rep = _report(player, team, last_season, player.ca - old, expected, factors, note, stage)
    if stage != "decline":
        rep["pot"] = (pot_before, player.scouted_pot_range(sc))      # how the scouts' view moved
    return old, player.ca, note


def midseason(player, team, year):
    """
    A smaller in-season change for young players: a rookie who's thriving can
    take a jump by mid-season; one who's struggling can regress.
    """
    grow, _, _ = player.curve()
    if player.age >= grow + 1:
        return 0
    s = player.season_stats
    if s["gp"] < 4:
        return 0
    gap = max(0, player.pa - player.ca)
    work = player.hidden.get("work_rate", 50)
    snaps = s["gs"] / max(1, s["gp"])
    base = gap * 0.06 * (0.6 + work / 100.0 * 0.6) * (0.7 + snaps * 0.5) \
        * player.dev_rate() * settings["growth_rate"]
    form = getattr(player, "form_carry", 0.0)
    change = base + form * 0.25 + random.gauss(0, 1.2)
    if player.age < grow:
        _carry_growth(player, change - base)
    target = int(round(player.ca + change))
    target = max(1, min(player.pa, target)) if change > 0 else max(1, target)
    if target == player.ca:
        return 0
    old = player.ca
    _apply_ca_change(player, target)
    player.recalc()
    d = player.ca - old
    player.midseason_change = (year, d)
    return d


# ── Retirement ────────────────────────────────────────────────────────────────

TYPICAL_RETIREMENT = {
    "QB": 37, "RB": 30, "FB": 31, "WR": 33, "TE": 33, "OT": 34, "IOL": 34,
    "DT": 33, "EDGE": 33, "LB": 32, "CB": 32, "S": 33, "K": 39, "P": 39,
}


def retirement_chance(player, unsigned=False):
    age = player.age
    typical = TYPICAL_RETIREMENT[player.position] + settings["retirement_age_shift"]
    p = 0.0
    if age >= typical - 3:
        p = 1.0 / (1.0 + pow(2.718, -(age - typical) / 1.4))
    # Fading players walk away earlier; stars hang on
    if player.ca < 95 and age >= 29:
        p += 0.20
    if player.ca >= 150:
        p *= 0.55
    if unsigned and age >= 27:
        p += 0.35 if player.ca < 110 else 0.15
    if player.injury and player.injury.get("weeks", 0) > 20 and age >= 29:
        p += 0.25
    amb = player.hidden.get("ambition", 50)
    p *= 1.15 - amb / 100.0 * 0.3
    return max(0.0, min(0.98, p))
