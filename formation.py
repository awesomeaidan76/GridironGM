"""
formation.py — your lineup drawn as formations (plain data + small functions, no UI code).

Each formation names the men on the field: (depth chart slot, label, across 0-1, down 0-1). `lineup` fills it the
way the engine does before a snap: one spot per man, quarterback and line first, then backs, tight ends and
receivers; a package list set by hand picks first, otherwise the base starters do. It only reads the team.
"""
import packages
import position_fit as fit
from coach import DEFENSIVE_SCHEMES
from position_fit import RETURN_SLOTS

# Across: nine columns from sideline to sideline, so every man has the same room. Down, on offense: 0 is the line of
# scrimmage at the top, and nobody stands past it. On defense 1 is the line, at the bottom; safeties are the deepest.
# Each unit stands in two bands, one by the line and one behind it. ON and OFF: seven men on the line, the others off it.
ON, OFF = 0.0, 0.12
COL = [0.063, 0.172, 0.281, 0.391, 0.5, 0.609, 0.719, 0.828, 0.937]
LINE = [("OT", "LT", COL[2], ON), ("IOL", "LG", COL[3], ON), ("IOL", "C", COL[4], ON), ("IOL", "RG", COL[5], ON),
        ("OT", "RT", COL[6], ON)]
QB, RB = ("QB", "QB", 0.50, 1.0), ("RB", "RB", 0.64, 1.0)
X, Z, Z_ON = ("WR", "WR X", COL[0], ON), ("WR", "WR Z", COL[8], OFF), ("WR", "WR Z", COL[8], ON)
SLOT, SLOT2 = ("SLOT", "Slot", COL[1], OFF), ("SLOT", "Slot 2", COL[7], OFF)
TE, TE2, TE2_ON = ("TE", "TE", COL[7], ON), ("TE", "TE 2", COL[1], OFF), ("TE", "TE 2", COL[1], ON)
TE3 = ("JTE", "TE 3", COL[8], OFF)
FB = ("FB", "FB", 0.36, 1.0)
FRONT = [("DT", "DT", 0.43, 1.0), ("DT", "DT", 0.57, 1.0), ("EDGE", "Edge", COL[2], 1.0), ("EDGE", "Edge", COL[6], 1.0)]
RUSH = [("RDT", "DT", 0.43, 1.0), ("RDT", "DT", 0.57, 1.0), ("RE", "Edge", COL[2], 1.0), ("RE", "Edge", COL[6], 1.0)]
CORNERS = [("CB", "CB", COL[0], 0.9), ("CB", "CB", COL[8], 0.9)]
SUB_LB = [("SUBLB", "LB", 0.44, 0.14), ("SUBLB", "LB", 0.56, 0.14)]
NICKEL = ("NCB", "Nickel", COL[7], 0.9)
# The men behind the front, left to right: two safeties with the linebackers between them
BACKERS = [("S", "S", COL[2], 0.0), ("LB", "LB", COL[3], 0.14), ("LB", "LB", COL[4], 0.14), ("LB", "LB", COL[5], 0.14),
           ("S", "S", COL[6], 0.0)]
SAFETIES = [("S", "S", 0.32, 0.0), ("S", "S", 0.68, 0.0)]

# unit: [(name, what it is, the men)]
FORMATIONS = {
    "off": [
        ("11", "One back, one tight end, three receivers",
         [QB] + LINE + [RB, TE, X, Z, SLOT]),
        ("12", "One back, two tight ends", [QB] + LINE + [RB, TE, TE2, X, Z]),
        ("21", "Two backs, one tight end",
         [QB] + LINE + [RB, TE, X, Z, FB]),
        ("10", "One back, four receivers",
         [QB] + LINE + [RB, X, Z_ON, SLOT, SLOT2]),
        ("13", "One back, three tight ends",
         [QB] + LINE + [RB, TE, TE2, TE3, X]),
        ("3rd down", "Passing downs, with the third-down back",
         [QB] + LINE + [("3DRB", "3rd RB", 0.64, 1.0), TE, X, Z, SLOT]),
        ("Goal line", "Two backs, three tight ends, with the power back",
         [QB] + LINE + [("PWRB", "Power", 0.64, 1.0), TE, TE2_ON, TE3, FB]),
    ],
    "def": [
        ("Base", "Against two receivers",
         FRONT + CORNERS + BACKERS),
        ("Nickel", "Against three receivers",
         FRONT + SUB_LB + CORNERS + [NICKEL] + SAFETIES),
        ("Big nickel", "A third safety instead of the nickel corner",
         FRONT + SUB_LB + CORNERS + SAFETIES + [("S3", "S 3", COL[7], 0.9)]),
        ("Dime", "Against four receivers",
         FRONT + [("SUBLB", "LB", 0.50, 0.14)] + CORNERS
         + [NICKEL, ("NCB", "Dime", COL[1], 0.9)] + SAFETIES),
        ("Pass rush", "Passing downs, with the pass-rush line",
         RUSH + SUB_LB + CORNERS + [NICKEL] + SAFETIES),
        ("Goal line", "Everybody big near the goal line",
         [("DT", "DT", COL[3], 1.0), ("DT", "DT", COL[4], 1.0), ("DT", "DT", COL[5], 1.0), ("EDGE", "Edge", COL[2], 1.0),
          ("EDGE", "Edge", COL[6], 1.0)] + CORNERS + BACKERS[1:4] + [("S", "S", COL[6], 0.0)]),
    ],
    "st": [
        ("Special teams", "Kickers and returners",
         [("KR", "KR", 0.14, 0.0), ("PR", "PR", 0.38, 0.0), ("K", "Kicker", 0.62, 0.0), ("P", "Punter", 0.86, 0.0)]),
    ],
}
BASE_34 = [("DT", "Nose", COL[4], 1.0), ("EDGE", "Edge", 0.36, 1.0), ("EDGE", "Edge", 0.64, 1.0)] + CORNERS \
    + [("S", "S", 0.2275, 0.0)] + [("LB", "LB", x, 0.14) for x in (0.3365, 0.4455, 0.5545, 0.6635)] \
    + [("S", "S", 0.7725, 0.0)]
# What the men of each unit are rated as, in groups: (name, slots)
GROUPS = {
    "off": [("Quarterback", ("QB",)), ("Backfield", ("RB", "FB", "3DRB", "PWRB")), ("Receivers", ("WR", "SLOT")),
            ("Tight ends", ("TE", "JTE")), ("Offensive line", ("OT", "IOL"))],
    "def": [("Interior line", ("DT", "RDT")), ("Edge rushers", ("EDGE", "RE")), ("Linebackers", ("LB", "SUBLB")),
            ("Cornerbacks", ("CB", "NCB")), ("Safeties", ("S", "S3"))],
    "st": [("Kick return", ("KR",)), ("Punt return", ("PR",)), ("Kicker", ("K",)), ("Punter", ("P",))],
}
UNIT_POS = {"off": ("QB", "RB", "FB", "WR", "TE", "OT", "IOL"), "def": ("DT", "EDGE", "LB", "CB", "S"), "st": ("K", "P")}


def formations(team, unit):
    """The unit's formations for this team (a 3-4 coach's base has four linebackers)."""
    out = FORMATIONS[unit]
    if unit == "def" and DEFENSIVE_SCHEMES[team.coach.def_scheme]["front"] == "3-4":
        out = [("Base", "3-4, against two receivers", BASE_34)] + out[1:]
    return out


def where(slot, unit=None, name=None):
    """(unit, formation name) that shows this slot: the one asked about if it does, else the first."""
    fits = [(u, n) for u, forms in FORMATIONS.items() for n, _what, men in forms if any(m[0] == slot for m in men)]
    return (unit, name) if (unit, name) in fits else fits[0]


def lineup(team, men):
    """The player at each spot, parallel to `men` (None where nobody is left to play it)."""
    used, got = set(), {}

    def take(slot):
        spots = [i for i, m in enumerate(men) if m[0] == slot]
        if slot in RETURN_SLOTS:                       # returners also play elsewhere
            got.update({i: team.returner(slot) for i in spots})
            return
        base = packages.base_of(slot)
        pool = team.lineup(slot, len(spots) + 6)
        if base != slot:
            pool = pool + team.lineup(base, len(spots) + 6)
        pool = [p for k, p in enumerate(pool) if p.id not in used and p not in pool[:k]]
        for i, p in zip(spots, pool):
            used.add(p.id)
            got[i] = p

    slots = list(dict.fromkeys(m[0] for m in men))
    done = set()
    for slot in slots:
        if slot in done:
            continue
        extra = [s for s in slots if s != slot and packages.is_package(s) and packages.PACKAGE_SLOTS[s][3]
                 and packages.base_of(s) == slot]
        for s in [s for s in extra if team.depth_overrides.get(s)] + [slot] + extra:
            if s not in done:
                done.add(s)
                take(s)
    return [got.get(i) for i in range(len(men))]


def backups(team, men, players, per=2):
    """Up to `per` men behind each spot, parallel to `men`: the next healthy, dressed men on that spot's list who
    are not on the field. Spots that share a slot take its backups in turn (the left tackle the third tackle, the
    right tackle the fourth); each man is shown once, base slots before packages. Kickers and punters get none."""
    on = {p.id for p in players if p is not None}
    shown, out = set(), [[] for _ in men]
    slots = list(dict.fromkeys(m[0] for m in men if m[0] not in ("K", "P")))
    for slot in sorted(slots, key=packages.is_package):
        spots = [i for i, m in enumerate(men) if m[0] == slot]
        base = packages.base_of(slot)
        if slot in RETURN_SLOTS:
            pool = [p for p in return_order(team, slot) if not (p.is_injured or p.ir or p.holdout or p.inactive)]
        else:
            pool = team.depth(slot) + (team.depth(base) if base != slot else [])
        pool = [p for k, p in enumerate(pool) if p.id not in on and p.id not in shown and p not in pool[:k]]
        for k, p in enumerate(pool[:per * len(spots)]):
            out[spots[k % len(spots)]].append(p)
            shown.add(p.id)
    return out


def return_order(team, slot):
    """Everyone who could return kicks, injured men included, in the order the club turns to them: the list set by
    hand first; without one, the man it uses now and then the best returners, stars last."""
    rank = {pid: i for i, pid in enumerate(team.depth_overrides.get(slot) or [])}
    first = None if rank else team.returner(slot)
    pool = [p for p in team.roster if not p.ps and (p.position in ("RB", "WR", "CB", "S") or p.id in rank)]
    return sorted(pool, key=lambda p: (p is not first, rank.get(p.id, 999), -team.return_score(p)))


def rating_at(p, slot):
    """What he is rated in a slot; returners by what they do with a kick."""
    return p.return_rating if slot in RETURN_SLOTS else p.ovr_at(slot)


def group_ratings(unit, men, players):
    """[(group, the average rating of its men on the field)], groups with nobody on the field left out."""
    out = []
    for name, slots in GROUPS[unit]:
        got = [rating_at(p, m[0]) for m, p in zip(men, players) if p is not None and m[0] in slots]
        if got:
            out.append((name, round(sum(got) / len(got))))
    return out


def notes(team, unit, men, players, behind):
    """What a coach would point at in this lineup, the most pressing first: [(kind, who, what)]. Kinds: "hurt",
    "better" (a man behind a starter rates higher), "learning" (a starter out of position), "rising" (young, with a
    lot of room to grow)."""
    out = []
    hurt = [p for p in team.roster if p.position in UNIT_POS[unit] and not p.ps and (p.injury or p.holdout)]
    for p in sorted(hurt, key=lambda p: -p.grade):
        weeks = (p.injury or {}).get("weeks", 0)
        what = "holding out" if p.holdout and not p.injury else \
            "playing hurt" if p.injury.get("play") else "out for the season" if weeks >= 18 else \
            f"{weeks}w, {p.injury['name'].lower()}"
        out.append(("hurt", f"{p.name.split(' ', 1)[-1]} ({p.position})", what))
    told = set()
    for m, p, b in zip(men, players, behind):
        if p is None or m[0] in RETURN_SLOTS:
            continue
        for q in b:
            up, now = rating_at(q, m[0]), rating_at(p, m[0])
            if up >= now + 2 and q.id not in told:
                told.add(q.id)
                out.append(("better", f"{q.name.split(' ', 1)[-1]} ({up})",
                            f"rates above {p.name.split(' ', 1)[-1]} ({now}) at {m[1]}"))
    for m, p in zip(men, players):
        if p is not None and m[0] not in RETURN_SLOTS and p.position != packages.base_of(m[0]) \
                and not fit.natural(p, m[0]):
            out.append(("learning", f"{p.name.split(' ', 1)[-1]} ({p.position})", f"is out of position at {m[1]}"))
    # Shown to the user only, so it reads the ratings on the screen: his number at the spot and his scouted potential
    young = {}
    for m, p in zip(men, players):
        if p is not None and p.age <= 25 and m[0] not in RETURN_SLOTS:
            now, top = rating_at(p, m[0]), p.pot_range_at(m[0], team.scouting)[1]
            if top >= 84 and top - now >= 6:
                young[p.id] = (top, now, p)
    for top, now, p in sorted(young.values(), key=lambda t: -t[0])[:3]:
        out.append(("rising", f"{p.name.split(' ', 1)[-1]} ({p.position})", f"{now} today, potential {top}"))
    return out
