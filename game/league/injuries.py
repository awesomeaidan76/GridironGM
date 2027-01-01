"""
injuries.py — who gets hurt, how badly, and how he comes back.

Three separate systems, each calibrated on its own (tools/injury_probe.py):

  1. Frequency: whether a play hurts someone. The engine calls `chance` on real events (a
     carry, a tackle, an open-field tackle, a contested catch, a route, coverage, a block, a
     pass rush, a sack). For one event:

         P(injury) = 1 - (1 - BASE) ** (E * R)

     E is the event's exposure (EXPOSURE) and R the player's risk on it right now:

         R = durability x age x workload x fatigue x H
         H = sum_t w_t * m_t / sum_t w_t     (the injuries this event can cause)
         m_t = (1 + recurrence[region]) x conditioning and fatigue (soft-tissue types)

     so a hamstring that has gone before raises the odds of a hamstring strain, not of a
     broken hand, and a tired, poorly conditioned receiver pulls muscles more often.
     Durability, age, history and conditioning are independent: a durable player can still
     tear an ACL, a fragile one can go a season untouched; the difference shows over years.

  2. Severity: which injury, and how bad. The type is drawn from the same weights (what the
     event was, his position, his history), then a grade (minor / moderate / serious /
     season-ending) and the games it costs. Durability plays no part here.

  3. Recovery and availability: the injury clock (weeks until he is medically cleared), with
     setbacks and early returns, older bodies and poor work habits healing slower; then a
     return period (`Player.recovery`) in which he is cleared but short of game shape and
     still carries injury-specific penalties (a hamstring costs speed, a shoulder costs
     strength and tackling); only some serious injuries leave lasting damage.

Plain tables and small functions, so the port can carry them over directly.
"""
import math
import random
import zlib

from settings import settings

BASE = 0.0225            # injury chance per unit of exposure at R = 1 (engine.INJURY_BASE)
TIERS = ("knock", "minor", "moderate", "serious", "season")
TIER_LABEL = {"knock": "Knock", "minor": "Minor", "moderate": "Moderate", "serious": "Serious",
              "season": "Season-ending"}

# How much contact each event brings, as a multiple of BASE. Running backs are about a tenth of
# NFL injuries and the trenches about a third: a lineman is in a collision on every snap.
EXPOSURE = {
    "carrier": 0.21,      # whoever has the ball (runs, receptions, returns), on the tackle
    "tackler": 0.46,      # the man who makes the tackle
    "open_field": 0.30,   # extra, for both men, when the tackle comes at speed (a gain of 12+)
    "target": 0.47,       # a contested incompletion: the receiver and his defender
    "route": 0.095,       # one receiver running his route on a pass play (pulled muscles)
    "cover": 0.11,        # one defensive back in coverage on a pass play
    "blocker": 0.22,      # one blocker (a lineman, or a tight end on runs), every run, pass or sack
    "rusher": 0.115,      # one defensive lineman on the field, every run, pass or sack
    "shed": 0.14,         # one linebacker taking on a blocker on a run
    "sack": 0.60,         # the quarterback on a sack (times the rules' QB protection)
    "qb_hit": 0.30,       # the quarterback hit as he throws
}

# What kind of stress each event puts on the body: collisions, a plant or a twist (ligaments,
# joints), a sprint (muscle strains) or the pile in the trenches.
MECHANISM = {
    "carrier":    {"contact": 0.60, "twist": 0.30, "strain": 0.10},
    "tackler":    {"contact": 0.75, "twist": 0.15, "strain": 0.10},
    "open_field": {"contact": 0.70, "twist": 0.20, "strain": 0.10},
    "target":     {"contact": 0.55, "twist": 0.25, "strain": 0.20},
    "route":      {"strain": 0.75, "twist": 0.25},
    "cover":      {"strain": 0.55, "twist": 0.30, "contact": 0.15},
    "blocker":    {"pile": 0.60, "twist": 0.30, "contact": 0.10},
    "rusher":     {"pile": 0.60, "twist": 0.25, "strain": 0.15},
    "shed":       {"pile": 0.50, "contact": 0.35, "twist": 0.15},
    "sack":       {"contact": 0.80, "twist": 0.20},
    "qb_hit":     {"contact": 0.90, "twist": 0.10},
}

# Grades: (tier, weight, fewest games, most games, chance of lasting damage)
# name: (body region, soft tissue, {mechanism: weight}, grades)
INJURY_TYPES = {
    "Bruised ribs": ("chest", False, {"contact": 9, "pile": 3},
                     [("knock", 55, 0, 0, 0), ("minor", 45, 1, 1, 0)]),
    "Quad contusion": ("thigh", False, {"contact": 8},
                       [("knock", 60, 0, 0, 0), ("minor", 40, 1, 1, 0)]),
    "Stinger": ("neck", False, {"contact": 3, "pile": 2},
                [("knock", 65, 0, 0, 0), ("minor", 35, 1, 1, 0)]),
    "Concussion": ("head", False, {"contact": 8, "pile": 1.5},
                   [("minor", 55, 1, 1, 0), ("moderate", 35, 2, 3, 0), ("serious", 10, 4, 8, 0)]),
    "Shoulder sprain": ("shoulder", False, {"contact": 8, "pile": 5},
                        [("knock", 25, 0, 0, 0), ("minor", 30, 1, 2, 0), ("moderate", 33, 2, 5, 0),
                         ("serious", 12, 4, 8, 0.05)]),
    "Broken hand": ("hand", False, {"contact": 3, "pile": 4},
                    [("moderate", 60, 2, 4, 0), ("serious", 40, 4, 7, 0)]),
    "Elbow sprain": ("arm", False, {"pile": 3, "contact": 1},
                     [("minor", 50, 1, 2, 0), ("moderate", 50, 2, 4, 0)]),
    "Broken collarbone": ("shoulder", False, {"contact": 1.3},
                          [("serious", 100, 6, 10, 0.05)]),
    "Dislocated elbow": ("arm", False, {"contact": 0.8, "pile": 0.4},
                         [("serious", 100, 3, 7, 0.10)]),
    "Torn pectoral": ("chest", False, {"pile": 0.9, "contact": 0.3},
                      [("season", 100, 12, 24, 0.10)]),
    "Torn triceps": ("arm", False, {"pile": 0.5, "contact": 0.2},
                     [("season", 100, 12, 22, 0.10)]),
    "Broken leg": ("lower leg", False, {"contact": 0.7, "pile": 0.5},
                   [("serious", 30, 8, 14, 0.15), ("season", 70, 14, 24, 0.30)]),
    "Knee sprain (MCL)": ("knee", False, {"contact": 4.5, "pile": 5.5, "twist": 4.5},
                          [("minor", 15, 1, 2, 0), ("moderate", 45, 2, 5, 0), ("serious", 40, 4, 9, 0.05)]),
    "Knee contusion": ("knee", False, {"contact": 4, "pile": 2},
                       [("knock", 60, 0, 0, 0), ("minor", 40, 1, 1, 0)]),
    "Ankle sprain": ("ankle", False, {"twist": 9, "pile": 4, "contact": 1.5},
                     [("knock", 30, 0, 0, 0), ("minor", 35, 1, 2, 0), ("moderate", 35, 2, 5, 0)]),
    "High ankle sprain": ("ankle", False, {"twist": 5, "pile": 3},
                          [("moderate", 40, 2, 4, 0), ("serious", 60, 4, 9, 0.04)]),
    "Torn ACL": ("knee", False, {"twist": 3.7, "pile": 1.2, "contact": 0.8},
                 [("season", 100, 36, 48, 0.45)]),
    "Torn meniscus": ("knee", False, {"twist": 1.8, "pile": 0.8},
                      [("moderate", 30, 2, 4, 0), ("serious", 70, 5, 10, 0.15)]),
    "Turf toe": ("foot", False, {"twist": 3, "pile": 1.5},
                 [("minor", 30, 1, 1, 0), ("moderate", 40, 2, 4, 0), ("serious", 30, 5, 9, 0.05)]),
    "Lisfranc sprain": ("foot", False, {"twist": 0.8, "pile": 0.4},
                        [("serious", 50, 6, 12, 0.15), ("season", 50, 14, 24, 0.25)]),
    "Hamstring strain": ("hamstring", True, {"strain": 22, "twist": 1},
                         [("minor", 30, 1, 1, 0), ("moderate", 45, 2, 5, 0), ("serious", 25, 4, 9, 0.03)]),
    "Groin strain": ("hip", True, {"strain": 6, "twist": 1},
                     [("minor", 40, 1, 1, 0), ("moderate", 50, 2, 3, 0), ("serious", 10, 4, 7, 0)]),
    "Hip flexor strain": ("hip", True, {"strain": 3},
                          [("minor", 50, 1, 1, 0), ("moderate", 50, 2, 3, 0)]),
    "Quad strain": ("thigh", True, {"strain": 3},
                    [("minor", 45, 1, 1, 0), ("moderate", 45, 2, 3, 0), ("serious", 10, 4, 7, 0)]),
    "Calf strain": ("lower leg", True, {"strain": 5},
                    [("minor", 40, 1, 1, 0), ("moderate", 50, 2, 3, 0), ("serious", 10, 4, 6, 0)]),
    "Back spasms": ("back", True, {"strain": 2.5, "pile": 3, "contact": 1},
                    [("knock", 40, 0, 0, 0), ("minor", 50, 1, 1, 0), ("moderate", 10, 2, 3, 0)]),
    "Torn Achilles": ("lower leg", True, {"strain": 1.5, "twist": 0.4},
                      [("season", 100, 38, 52, 0.55)]),
}

# Where a position's body takes the stress (multiplies those types' weights for him)
POSITION_TYPES = {
    "QB": {"Shoulder sprain": 1.6, "Broken hand": 1.3, "Concussion": 1.2, "Elbow sprain": 1.4},
    "RB": {"Torn ACL": 1.3, "High ankle sprain": 1.2, "Concussion": 1.1},
    "WR": {"Hamstring strain": 1.3, "Concussion": 1.1},
    "TE": {"Concussion": 1.1},
    "OT": {"Knee sprain (MCL)": 1.3, "Back spasms": 1.3, "High ankle sprain": 1.2, "Torn pectoral": 1.3},
    "IOL": {"Knee sprain (MCL)": 1.4, "Back spasms": 1.4, "Torn pectoral": 1.3, "Broken hand": 1.2},
    "DT": {"Torn pectoral": 1.3, "Torn triceps": 1.4, "Knee sprain (MCL)": 1.2},
    "EDGE": {"Torn pectoral": 1.2, "Torn triceps": 1.3},
    "LB": {"Concussion": 1.2, "Stinger": 1.3},
    "CB": {"Hamstring strain": 1.3, "Groin strain": 1.2},
    "S": {"Concussion": 1.25, "Hamstring strain": 1.15, "Stinger": 1.2},
}

# ── The player's susceptibility profile ───────────────────────────────────────

AGE_RISK = 0.045         # extra risk per (year past his own decline age) ** AGE_POWER
AGE_POWER = 1.4
LOAD_RISK = 80.0         # carried workload that adds 100% to his risk
FATIGUE_START = 85.0     # energy below which tiredness raises the odds
FATIGUE_RISK = 0.9       # extra risk at FATIGUE_START - 40 energy (steeper below)
COND_RISK = 0.9          # conditioning's effect on soft-tissue injuries per 100 points
RECOVERING_RISK = 0.6    # extra recurrence on the region he is still coming back from

# Recurrence: how much an injury raises later odds for the same body region, by tier and
# region. It fades a little every week and by about half each offseason.
RECUR_ADD = {"knock": 0.0, "minor": 0.20, "moderate": 0.45, "serious": 0.65, "season": 0.55}
RECUR_REGION = {"hamstring": 1.6, "head": 1.5, "hip": 1.2, "lower leg": 1.1, "thigh": 1.0,
                "ankle": 1.0, "shoulder": 1.0, "knee": 0.8, "back": 1.0, "foot": 0.9,
                "neck": 1.0, "chest": 0.4, "hand": 0.4, "arm": 0.5}
RECUR_WEEK = 0.97
RECUR_OFFSEASON = 0.55
RECUR_MAX = 3.0


def durability_mult(p):
    """Durability (injury_resistance): 70 is normal, 90 about a quarter safer, 40 a third riskier."""
    return (1.55 - p.attrs.get("injury_resistance", 70) / 100.0) / 0.85


def body_clock(p):
    """
    The age at which his body starts to break down more often: his own decline age (a
    position average shifted per player, so some veterans age gracefully), nudged by a
    personal factor of its own.
    """
    shift = getattr(p, "inj_clock", None)
    if shift is None:
        rng = random.Random(zlib.crc32(f"inj:{p.id}".encode()))
        shift = round(max(-2.5, min(2.5, rng.gauss(0, 1.1))), 2)
        p.inj_clock = shift
    try:
        prime = p.curve()[1]
    except Exception:
        prime = 29
    return prime + shift


def age_mult(p):
    """Not a straight line: nothing until his body clock runs out, then faster every year."""
    over = p.age - body_clock(p) + 1.0
    return 1.0 + AGE_RISK * over ** AGE_POWER if over > 0 else 1.0


def fatigue_mult(energy):
    gap = FATIGUE_START - energy
    return 1.0 + FATIGUE_RISK * (gap / 40.0) ** 1.5 if gap > 0 else 1.0


def conditioning(p):
    """His conditioning this season, 1-100 (set each preseason by `new_season`)."""
    c = getattr(p, "cond", None)
    if c is None:
        c = roll_conditioning(p)
    return c


def roll_conditioning(p, rng=random):
    """How fit he reports: work habits, stamina, and a holdout costs him camp."""
    work = p.hidden.get("work_rate", 50)
    c = 58 + (work - 50) * 0.45 + (p.attrs.get("stamina", 70) - 70) * 0.2 + rng.gauss(0, 10)
    if getattr(p, "holdout", False):
        c -= 15
    p.cond = int(max(5, min(99, round(c))))
    return p.cond


def cond_mult(p):
    return 1.0 + (60 - conditioning(p)) / 100.0 * COND_RISK


def conditioning_label(c):
    return "Excellent" if c >= 75 else "Good" if c >= 62 else "Average" if c >= 48 else "Poor"


# Precomputed per (event, position): {region: [soft weight, other weight]} and the total
_CACHE = {}


def _type_weights(event, pos):
    key = (event, pos)
    w = _CACHE.get(key)
    if w is not None:
        return w
    mix = MECHANISM[event]
    totals = {m: sum(t[2].get(m, 0) for t in INJURY_TYPES.values()) for m in mix}
    pos_m = POSITION_TYPES.get(pos, {})
    types = []
    for name, (region, soft, mech, _) in INJURY_TYPES.items():
        v = sum(share * mech.get(m, 0) / totals[m] for m, share in mix.items() if totals[m])
        v *= pos_m.get(name, 1.0)
        if v > 0:
            types.append((name, region, soft, v))
    regions = {}
    for _, region, soft, v in types:
        r = regions.setdefault(region, [0.0, 0.0])
        r[0 if soft else 1] += v
    total = sum(t[3] for t in types)
    w = (types, regions, total)
    _CACHE[key] = w
    return w


def _recur(p):
    rec = getattr(p, "recur", None) or {}
    old = p.old_injury                         # a college injury that never healed right (homework.py)
    if old:
        rec = dict(rec)
        rec[old["region"]] = max(rec.get(old["region"], 0.0), old["risk"])
    r = getattr(p, "recovery", None)
    if r:
        rec = dict(rec)
        rec[r["region"]] = rec.get(r["region"], 0.0) + RECOVERING_RISK
    return rec


def risk(p, event, energy=100.0):
    """R: his risk on this event right now, relative to a healthy, rested, average player."""
    _, regions, total = _type_weights(event, p.position)
    fat = fatigue_mult(energy)
    soft = cond_mult(p) * fat                  # muscles give out when tired and unfit
    rec = _recur(p)
    h = 0.0
    for region, (ws, wo) in regions.items():
        h += (1.0 + rec.get(region, 0.0)) * (ws * soft + wo)
    h /= total
    load = getattr(p, "load", 0.0) or 0.0
    return durability_mult(p) * age_mult(p) * (1.0 + load / LOAD_RISK) * fat * h


def chance(p, event, energy=100.0, exposure_mult=1.0, rate=1.0):
    """P(injury) = 1 - (1 - BASE) ** (E * R) for one event."""
    e = EXPOSURE[event] * exposure_mult * rate * risk(p, event, energy)
    return 1.0 - (1.0 - BASE) ** e


def pick_type(p, event, energy=100.0):
    """Which injury this event caused (his history and conditioning shift the odds)."""
    types, _, _ = _type_weights(event, p.position)
    soft = cond_mult(p) * fatigue_mult(energy)
    rec = _recur(p)
    weights = [v * (1.0 + rec.get(region, 0.0)) * (soft if s else 1.0) for _, region, s, v in types]
    return random.choices(types, weights=weights, k=1)[0][0]


# ── Severity ──────────────────────────────────────────────────────────────────

def recovery_mult(p):
    """Older bodies and poor work habits heal slower."""
    age = max(0.0, p.age - 28) * 0.035
    work = 1.10 - p.hidden.get("work_rate", 50) / 100.0 * 0.20
    return (1.0 + age) * work


def roll_injury(player, weeks_left_in_season=17, event="tackler", energy=100.0, name=None):
    """Create an injury dict for `player`: the type, its grade and the games it costs."""
    if name is None or name not in INJURY_TYPES:
        name = pick_type(player, event, energy)
    region, soft, _, grades = INJURY_TYPES[name]
    tier, _, lo, hi, dmg = random.choices(grades, weights=[g[1] for g in grades], k=1)[0]
    if hi <= 0:
        weeks = 0
    else:
        raw = lo + (hi - lo) * random.random() ** 1.3
        mult = settings["injury_severity"]
        if tier not in ("minor",):
            mult *= recovery_mult(player)
        weeks = max(1, int(round(raw * mult)))
    # the staff's first estimate: a range around the truth
    spread = 0 if weeks <= 1 else max(1, int(round(weeks * 0.25)))
    est = (max(1, weeks - spread), weeks + spread) if weeks else (0, 0)
    return {
        "name": name,
        "region": region,
        "soft": soft,
        "tier": tier,
        "weeks": weeks,
        "total": weeks,
        "est": est,
        "season_ending": tier == "season" or weeks > weeks_left_in_season,
        "lasting": random.random() < dmg,
    }


def tier_of(name, weeks):
    """The tier of an injury from its name and games (for old saves and box scores)."""
    t = INJURY_TYPES.get(name)
    if weeks <= 0:
        if t is not None and all(g[0] != "knock" for g in t[3]):
            return t[3][0][0]            # an old save's injury whose clock has already run down
        return "knock"
    if t is not None:
        for g in t[3]:
            if g[2] <= weeks <= max(g[3], g[2]) and g[0] != "knock":
                return g[0]
    if weeks <= 1:
        return "minor"
    if weeks <= 4:
        return "moderate"
    return "serious" if weeks <= 17 else "season"


def region_of(name):
    t = INJURY_TYPES.get(name)
    return t[0] if t else "body"


def estimate_text(inj):
    """How the staff describe the timeline."""
    lo, hi = inj.get("est") or (inj.get("weeks", 0), inj.get("weeks", 0))
    if inj.get("season_ending"):
        return "out for the season"
    if hi <= 0:
        return "day to day"
    if lo == hi:
        return f"out {lo} week{'s' if lo != 1 else ''}"
    return f"out {lo}-{hi} weeks"


def stage(p):
    """Where he is in his recovery: Out, Rehab, Questionable, Limited, Returning or ''."""
    inj = p.injury
    if inj is not None:
        if inj.get("play"):
            return "Playing hurt"
        w = inj.get("weeks", 0)
        if w == 1:
            return "Questionable"
        total = inj.get("total", w) or w
        return "Out" if (total - w) < total * 0.4 else "Rehab"
    r = getattr(p, "recovery", None)
    if r:
        return "Limited" if r.get("limited") else "Returning"
    return ""


# ── Recovery: the injury clock and the return period ─────────────────────────

SETBACK = {True: 0.05, False: 0.025}      # per week of rehab (soft tissue / other), moderate or worse
AHEAD = 0.05                              # per week: ahead of schedule
# Return period after he is cleared: games it lasts, attribute points at the start (fading
# linearly), and the energy he is short of game shape in his first game back.
RETURN = {"minor": (1, 2.0, 0.0), "moderate": (2, 4.0, 5.0), "serious": (4, 6.0, 9.0),
          "season": (6, 8.0, 13.0)}
REGION_ATTRS = {
    "hamstring": ("speed", "acceleration"),
    "thigh": ("speed", "acceleration"),
    "hip": ("acceleration", "agility"),
    "lower leg": ("speed", "acceleration", "jumping"),
    "ankle": ("agility", "acceleration", "speed"),
    "foot": ("acceleration", "agility"),
    "knee": ("speed", "acceleration", "agility", "jumping"),
    "shoulder": ("strength", "tackling", "throw_power", "pass_block", "run_block", "block_shedding"),
    "arm": ("strength", "throw_power", "catching", "block_shedding"),
    "hand": ("catching", "ball_security", "catch_in_traffic"),
    "chest": ("strength", "pass_block", "block_shedding"),
    "back": ("strength", "agility"),
    "neck": ("tackling", "hit_power"),
    "head": ("awareness", "play_recognition"),
}
LASTING_ATTRS = {
    "knee": ("speed", "acceleration", "agility"),
    "lower leg": ("speed", "acceleration", "jumping"),
    "foot": ("acceleration", "agility"),
    "ankle": ("agility", "acceleration"),
    "hamstring": ("speed",),
    "shoulder": ("strength", "throw_power"),
    "chest": ("strength",),
    "arm": ("strength",),
    "hip": ("agility",),
}


def weekly_progress(p):
    """
    One week on the injury clock. Returns "cleared", "setback", "ahead" or None. Soft-tissue
    injuries that are rushed come back worse; some players are ahead of schedule.
    """
    inj = p.injury
    if not inj:
        return None
    if inj.pop("new", False):
        return "cleared" if inj.get("weeks", 0) <= 0 else None
    inj["weeks"] -= 1
    if inj["weeks"] <= 0:
        return "cleared"
    tier = inj.get("tier") or tier_of(inj["name"], inj.get("total", inj["weeks"]))
    if tier in ("moderate", "serious") and inj["weeks"] >= 1:
        if random.random() < SETBACK[bool(inj.get("soft"))]:
            inj["weeks"] += random.randint(1, 2)
            inj["total"] = inj.get("total", inj["weeks"]) + 1
            return "setback"
        if inj["weeks"] >= 2 and random.random() < AHEAD:
            inj["weeks"] -= 1
            return "ahead"
    return None


def start_return(p, inj):
    """He is medically cleared: the return period begins (none after a knock)."""
    tier = inj.get("tier") or tier_of(inj.get("name", ""), inj.get("total", inj.get("weeks", 0)))
    region = inj.get("region") or region_of(inj.get("name", ""))
    spec = RETURN.get(tier)
    if spec is None or (tier == "minor" and not inj.get("soft")):
        p.recovery = None
        return
    games, pts, rust = spec
    attrs = REGION_ATTRS.get(region, ())
    pen = {}
    for a in attrs:
        if a in p.attrs:
            pen[a] = round(pts * random.uniform(0.6, 1.2), 1)
    p.recovery = {"name": inj.get("name", ""), "region": region, "tier": tier, "games": games,
                  "left": games, "pen": pen, "rust": rust, "limited": rust > 0}


def recovery_penalties(p):
    """Attribute points he is still missing ({attr: points}), fading over the return period."""
    r = getattr(p, "recovery", None)
    if not r or r.get("left", 0) <= 0:
        return {}
    f = r["left"] / max(1, r["games"])
    return {a: v * f for a, v in r["pen"].items()}


def kickoff_rust(p):
    """Energy short of game shape in his first game back (the engine starts him there)."""
    r = getattr(p, "recovery", None)
    return r.get("rust", 0.0) if r and r.get("limited") else 0.0


def ease_points(p):
    """How far a CPU staff drops a returning player on its depth chart for his first game back."""
    r = getattr(p, "recovery", None)
    if not r or not r.get("limited"):
        return 0.0
    return {"moderate": 2.0, "serious": 4.5, "season": 7.0}.get(r["tier"], 0.0)


def week_passed(p):
    """A week of his return period has gone (after his team's game or bye)."""
    r = getattr(p, "recovery", None)
    if not r:
        return
    r["limited"] = False
    r["left"] = r.get("left", 0) - 1
    if r["left"] <= 0:
        p.recovery = None


def fade_recurrence(p, offseason=False):
    rec = getattr(p, "recur", None)
    if not rec:
        return
    k = RECUR_OFFSEASON if offseason else RECUR_WEEK
    p.recur = {r: round(v * k, 3) for r, v in rec.items() if v * k >= 0.03}


def add_recurrence(p, inj):
    tier = inj.get("tier", "minor")
    region = inj.get("region") or region_of(inj.get("name", ""))
    add = RECUR_ADD.get(tier, 0.0) * RECUR_REGION.get(region, 0.8)
    if add <= 0:
        return
    rec = dict(getattr(p, "recur", None) or {})
    rec[region] = round(min(RECUR_MAX, rec.get(region, 0.0) + add), 3)
    p.recur = rec


def prone_label(p):
    """The staff's word on a body part that keeps going (strongest recurrence), or ''."""
    rec = dict(getattr(p, "recur", None) or {})
    if p.old_injury:
        rec[p.old_injury["region"]] = max(rec.get(p.old_injury["region"], 0.0), p.old_injury["risk"])
    if not rec:
        return ""
    region, v = max(rec.items(), key=lambda kv: kv[1])
    if v >= 1.2:
        return f"Recurring {region} problems"
    if v >= 0.6:
        return f"{region.capitalize()} worth watching"
    return ""


def apply_lasting_damage(player, injury):
    """
    Only some serious injuries leave a mark (`injury["lasting"]`, rolled at diagnosis): a
    step of speed after a torn ACL, some strength after a torn pectoral. Older players and
    poor workers lose more. Durability is not touched: history and durability stay separate.
    """
    if not injury.get("lasting"):
        return []
    region = injury.get("region") or region_of(injury.get("name", ""))
    attrs = LASTING_ATTRS.get(region, ())
    if not attrs:
        return []
    tier = injury.get("tier", "serious")
    level = 2.0 if tier == "season" else 1.0
    rehab = (1.2 - player.hidden.get("work_rate", 50) / 120.0) * (1.0 + max(0, player.age - 28) * 0.06)
    changes = []
    for attr in attrs:
        if attr not in player.attrs or random.random() > 0.75:
            continue
        loss = int(round(random.uniform(0.5, 2.0) * level * rehab))
        if loss > 0:
            player.attrs[attr] = max(1, player.attrs[attr] - loss)
            changes.append((attr, -loss))
    if changes and tier == "season":
        pa_loss = int(round(random.uniform(0, 3) * rehab))
        player.pa = max(player.ca, player.pa - pa_loss)
    if changes:
        player.recalc()
        log = list(getattr(player, "lasting", None) or [])
        log.append((injury.get("year"), injury.get("name"), changes))
        player.lasting = log
    return changes
