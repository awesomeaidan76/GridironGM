"""
formation.py — your lineup drawn as formations (plain data + one function, no UI code).

Each formation names the men on the field: (depth chart slot, label, across 0-1, down 0-1). `lineup` fills it the
way the engine does before a snap: one spot per man, quarterback and line first, then backs, tight ends and
receivers; a package list set by hand picks first, otherwise the base starters do. It only reads the team.
"""
import packages
from coach import DEFENSIVE_SCHEMES
from position_fit import RETURN_SLOTS

# Across: the line stands shoulder to shoulder at the ball, tight ends next to the tackles, receivers split wide.
# Down, on offense: 0 is the line of scrimmage at the top, and nobody stands past it. On defense 1 is the line, at
# the bottom. ON and OFF: seven men on the line, everybody else a step or more behind it.
ON, OFF = 0.0, 0.17
LINE = [("OT", "LT", 0.28, ON), ("IOL", "LG", 0.39, ON), ("IOL", "C", 0.50, ON), ("IOL", "RG", 0.61, ON),
        ("OT", "RT", 0.72, ON)]
QB, RB = ("QB", "QB", 0.50, 0.42), ("RB", "RB", 0.50, 0.84)
X, Z, Z_ON = ("WR", "WR X", 0.06, ON), ("WR", "WR Z", 0.94, OFF), ("WR", "WR Z", 0.94, ON)
SLOT, SLOT2 = ("SLOT", "Slot", 0.17, OFF), ("SLOT", "Slot 2", 0.83, OFF)
TE, TE2, TE2_ON = ("TE", "TE", 0.83, ON), ("TE", "TE 2", 0.17, OFF), ("TE", "TE 2", 0.17, ON)
TE3 = ("JTE", "TE 3", 0.94, OFF)
FB = ("FB", "FB", 0.39, 0.63)
FRONT = [("DT", "DT", 0.42, 1.0), ("DT", "DT", 0.58, 1.0), ("EDGE", "Edge", 0.25, 1.0), ("EDGE", "Edge", 0.75, 1.0)]
RUSH = [("RDT", "DT", 0.42, 1.0), ("RDT", "DT", 0.58, 1.0), ("RE", "Edge", 0.25, 1.0), ("RE", "Edge", 0.75, 1.0)]
CORNERS = [("CB", "CB", 0.06, 0.72), ("CB", "CB", 0.94, 0.72)]
SAFETIES = [("S", "S", 0.32, 0.0), ("S", "S", 0.68, 0.0)]
SUB_LB = [("SUBLB", "LB", 0.40, 0.52), ("SUBLB", "LB", 0.60, 0.52)]
NICKEL = ("NCB", "Nickel", 0.80, 0.58)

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
         [QB] + LINE + [("3DRB", "3rd RB", 0.64, 0.42), TE, X, Z, SLOT]),
        ("Goal line", "Two backs, three tight ends, with the power back",
         [QB] + LINE + [("PWRB", "Power", 0.50, 0.84), TE, TE2_ON, TE3, FB]),
    ],
    "def": [
        ("Base", "Against two receivers",
         FRONT + [("LB", "LB", 0.28, 0.52), ("LB", "LB", 0.50, 0.52), ("LB", "LB", 0.72, 0.52)] + CORNERS + SAFETIES),
        ("Nickel", "Against three receivers",
         FRONT + SUB_LB + CORNERS + [NICKEL] + SAFETIES),
        ("Big nickel", "A third safety instead of the nickel corner",
         FRONT + SUB_LB + CORNERS + SAFETIES + [("S3", "S 3", 0.80, 0.58)]),
        ("Dime", "Against four receivers",
         FRONT + [("SUBLB", "LB", 0.50, 0.52)] + CORNERS
         + [NICKEL, ("NCB", "Dime", 0.20, 0.58)] + SAFETIES),
        ("Pass rush", "Passing downs, with the pass-rush line",
         RUSH + SUB_LB + CORNERS + [NICKEL] + SAFETIES),
        ("Goal line", "Everybody big near the goal line",
         [("DT", "DT", 0.37, 1.0), ("DT", "DT", 0.50, 1.0), ("DT", "DT", 0.63, 1.0), ("EDGE", "Edge", 0.22, 1.0),
          ("EDGE", "Edge", 0.78, 1.0), ("LB", "LB", 0.28, 0.52), ("LB", "LB", 0.50, 0.52), ("LB", "LB", 0.72, 0.52)]
         + CORNERS + [("S", "S", 0.50, 0.0)]),
    ],
    "st": [
        ("Special teams", "Kickers and returners",
         [("KR", "KR", 0.35, 0.05), ("PR", "PR", 0.65, 0.05),
          ("K", "Kicker", 0.35, 0.85), ("P", "Punter", 0.65, 0.85)]),
    ],
}
BASE_34 = [("DT", "Nose", 0.50, 1.0), ("EDGE", "Edge", 0.30, 1.0), ("EDGE", "Edge", 0.70, 1.0),
           ("LB", "LB", 0.20, 0.60), ("LB", "LB", 0.40, 0.52), ("LB", "LB", 0.60, 0.52), ("LB", "LB", 0.80, 0.60)] \
    + CORNERS + SAFETIES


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
