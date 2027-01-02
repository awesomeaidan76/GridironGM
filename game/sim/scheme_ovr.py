"""
Scheme overalls: what a player is worth in one team's system.

A player's OVR rates him against the usual mix of jobs at his position. A system asks for
some of those jobs more than others: a Power Run offense wants backs who break tackles
and finish runs, an Air Raid wants backs who catch and run routes. His scheme OVR re-weights
his position's attributes toward the roles the system wants (development.SCHEME_FIT: "+"
roles it gets the most out of, "-" roles it wastes), so the same ratings read higher in a
system that suits them and lower in one that doesn't (a versatile receiving back who is a
90 in general can read 83 in a power-run offense).

It says what kind of player he is, never how good: his attributes are read against what is usual for a man
of his ability at the position (REF), so no system marks the better players down for being better.

On the field a share of it goes into the skills the system asks for, and only those (`focus`,
engine.GameSim._fit_edges, FIT_FORM points per point of edge, scaled by the scheme_fit_strength setting): a
receiving back who suits an Air Raid is better on the passes thrown his way, and no harder to tackle on a run
up the middle; a poor fit is asked for things he does poorly and is his usual self at the rest. It also shapes
how coaches order the depth chart and how front offices value players
(front_office.player_mult), and it moves whenever a club changes systems.

Plain tables and small functions, for the port.
"""
from development import SCHEME_FIT, OFF_POS
from position_fit import _cached
from ratings import _role_weights, grade_from_shown, shown_from_grade, OVR_ANCHORS, OVR_SPREAD

CA_PER_POINT = 2.6      # CA per point of weighted attribute average (ratings.ca_from_average)

DEF_POS = {"DT", "EDGE", "LB", "CB", "S"}

WANT = 3.0          # how much more a system leans on a role it wants than on a neutral one
WASTE = 0.2         # ... and on a role it wastes
STRENGTH = 7.0      # CA difference between the system's mix and the usual mix, scaled up to scheme OVR
MAX_UP = 6.0        # a perfect fit adds at most about this many OVR points
MAX_DOWN = 10.0     # a poor fit costs at most about this many
FOCUS_MIN = 0.15    # skills a system leans on by less than this share of its favorite are left alone on the field
FOCUS_CAP = 2.5     # the most of his edge that goes into one skill (1.0 = what it would be spread over them all)
OFF_FIELD = {"leadership", "stamina"}     # no play is decided by these

# What every attribute usually is for a man of a given ability: {position: (CA, {attribute: (its usual level at that
# CA, points it rises per point of CA)})}, fitted by tools/scheme_probe.py --fit on new and settled leagues. Fit is
# measured from these, so a system that leans on an attribute most players at a position lack doesn't mark the
# whole position down, and one that leans on speed doesn't mark down good backs because their vision is what
# stands out.
REF = {
    "QB": (119, {"acceleration": (67.2, 0.188), "agility": (64.5, 0.185), "awareness": (66.5, 0.42),
           "ball_security": (64.5, 0.399), "composure": (66.4, 0.431), "decision_making": (67.8, 0.419),
           "deep_accuracy": (66.8, 0.383), "leadership": (66.7, 0.446), "medium_accuracy": (65.7, 0.387),
           "play_action": (66.6, 0.413), "pocket_presence": (65.0, 0.402), "progression_reads": (66.7, 0.406),
           "screen_accuracy": (66.2, 0.394), "short_accuracy": (64.3, 0.379), "speed": (64.1, 0.192),
           "strength": (48.0, 0.185), "throw_power": (66.9, 0.392), "throw_under_pressure": (64.3, 0.395),
           "touch": (65.7, 0.408), "vision": (55.3, 0.461)}),
    "RB": (108, {"acceleration": (79.8, 0.185), "agility": (75.3, 0.2), "awareness": (50.8, 0.496),
           "ball_security": (54.0, 0.546), "break_tackle": (51.0, 0.513), "catching": (52.3, 0.468),
           "contact_balance": (54.3, 0.518), "juke_spin": (54.4, 0.523), "pass_block": (51.7, 0.476),
           "short_route_running": (52.5, 0.467), "speed": (75.4, 0.203), "stamina": (71.9, 0.214),
           "stiff_arm": (51.7, 0.527), "strength": (52.7, 0.241), "vision": (54.3, 0.514)}),
    "FB": (100, {"acceleration": (64.4, 0.112), "awareness": (56.5, 0.377), "ball_security": (54.0, 0.387),
           "break_tackle": (52.5, 0.35), "catching": (51.6, 0.379), "contact_balance": (52.2, 0.393),
           "impact_block": (59.5, 0.417), "pass_block": (56.8, 0.461), "run_block": (58.3, 0.413),
           "short_route_running": (49.9, 0.355), "speed": (61.5, 0.112), "stamina": (72.8, 0.138),
           "strength": (69.0, 0.206), "vision": (52.2, 0.36)}),
    "WR": (113, {"acceleration": (80.0, 0.167), "agility": (77.6, 0.168), "awareness": (55.0, 0.5),
           "ball_security": (54.5, 0.47), "break_tackle": (54.8, 0.462), "catch_in_traffic": (57.4, 0.49),
           "catching": (57.4, 0.484), "deep_route_running": (58.1, 0.468), "jumping": (70.5, 0.185),
           "medium_route_running": (56.7, 0.491), "release": (58.7, 0.478), "separation": (57.1, 0.472),
           "short_route_running": (58.7, 0.502), "spectacular_catch": (58.5, 0.484), "speed": (79.8, 0.152),
           "strength": (44.4, 0.25)}),
    "TE": (106, {"acceleration": (70.6, 0.149), "agility": (64.8, 0.167), "awareness": (58.2, 0.47),
           "ball_security": (57.0, 0.46), "catch_in_traffic": (58.3, 0.463), "catching": (58.1, 0.459),
           "deep_route_running": (61.2, 0.448), "impact_block": (57.3, 0.435), "jumping": (66.8, 0.152),
           "medium_route_running": (57.8, 0.466), "pass_block": (57.7, 0.438), "release": (58.1, 0.468),
           "run_block": (55.1, 0.419), "separation": (60.5, 0.482), "short_route_running": (60.9, 0.479),
           "spectacular_catch": (61.1, 0.459), "speed": (71.1, 0.136), "strength": (66.5, 0.22)}),
    "OT": (111, {"acceleration": (55.1, 0.16), "agility": (53.0, 0.134), "awareness": (58.8, 0.486),
           "footwork": (60.8, 0.481), "impact_block": (59.4, 0.46), "pass_block": (63.2, 0.479),
           "pulling": (58.6, 0.468), "run_block": (59.0, 0.459), "stamina": (75.8, 0.189),
           "strength": (78.0, 0.198)}),
    "IOL": (114, {"acceleration": (56.3, 0.17), "agility": (51.2, 0.166), "awareness": (60.7, 0.486),
           "footwork": (62.5, 0.435), "impact_block": (60.5, 0.452), "pass_block": (58.9, 0.459),
           "pulling": (63.7, 0.456), "run_block": (62.4, 0.443), "stamina": (75.8, 0.179),
           "strength": (78.5, 0.179)}),
    "DT": (111, {"acceleration": (64.1, 0.177), "agility": (51.4, 0.179), "block_shedding": (60.5, 0.473),
           "finesse_move": (55.5, 0.448), "gap_awareness": (57.9, 0.489), "pass_rush_iq": (62.7, 0.451),
           "play_recognition": (58.3, 0.497), "power_move": (61.3, 0.445), "run_stop": (58.7, 0.467),
           "speed": (46.7, 0.194), "stamina": (70.5, 0.2), "strength": (82.0, 0.175), "tackling": (58.9, 0.474)}),
    "EDGE": (111, {"acceleration": (77.2, 0.191), "agility": (66.5, 0.206), "block_shedding": (60.0, 0.486),
           "finesse_move": (57.5, 0.483), "gap_awareness": (56.6, 0.495), "pass_rush_iq": (58.1, 0.492),
           "play_recognition": (57.1, 0.515), "power_move": (59.1, 0.477), "pursuit": (56.9, 0.499),
           "run_stop": (56.6, 0.482), "speed": (69.4, 0.194), "strength": (67.8, 0.242),
           "tackling": (57.7, 0.478)}),
    "LB": (113, {"acceleration": (74.9, 0.163), "agility": (69.2, 0.164), "awareness": (61.2, 0.471),
           "block_shedding": (61.0, 0.474), "hit_power": (64.0, 0.474), "leadership": (42.1, 0.249),
           "man_coverage": (57.1, 0.449), "pass_rush_iq": (60.3, 0.456), "play_recognition": (61.0, 0.471),
           "power_move": (60.8, 0.452), "pursuit": (61.9, 0.474), "run_stop": (61.7, 0.456), "speed": (71.8, 0.162),
           "strength": (63.4, 0.229), "tackling": (62.5, 0.447), "zone_coverage": (57.9, 0.434)}),
    "CB": (113, {"acceleration": (80.1, 0.164), "agility": (78.1, 0.172), "anticipation": (55.1, 0.512),
           "awareness": (52.4, 0.526), "interception": (56.2, 0.517), "jumping": (69.2, 0.188),
           "man_coverage": (57.5, 0.528), "pass_breakup": (53.7, 0.511), "play_recognition": (49.8, 0.531),
           "press_technique": (55.6, 0.519), "speed": (79.9, 0.162), "strength": (46.4, 0.141),
           "tackling": (51.7, 0.467), "zone_coverage": (52.9, 0.51)}),
    "S": (110, {"acceleration": (77.3, 0.17), "agility": (74.7, 0.173), "anticipation": (59.2, 0.474),
           "awareness": (56.8, 0.507), "hit_power": (57.9, 0.479), "interception": (56.7, 0.453),
           "jumping": (68.2, 0.161), "man_coverage": (58.2, 0.475), "pass_breakup": (57.2, 0.471),
           "play_recognition": (59.7, 0.498), "pursuit": (56.4, 0.462), "speed": (76.7, 0.152),
           "strength": (55.2, 0.235), "tackling": (57.9, 0.479), "zone_coverage": (57.3, 0.447)}),
}


def scheme_for(team, position):
    """The system a team plays at a position (its head coach's offense or defense), or None."""
    if team is None or getattr(team, "coach", None) is None:
        return None
    if position in OFF_POS:
        return team.coach.off_scheme
    if position in DEF_POS:
        return team.coach.def_scheme
    return None


def demand(scheme, position):
    """{role: weight} the system puts on each role at a position, or None when it has no preference."""
    from player import ARCHETYPES
    roles = ARCHETYPES.get(position, {})
    fit = SCHEME_FIT.get(scheme or "", {})
    want, waste = fit.get("+", ()), fit.get("-", ())
    if not any(r in want or r in waste for r in roles):
        return None
    return {r: v[0] * (WANT if r in want else WASTE if r in waste else 1.0) for r, v in roles.items()}


_WEIGHTS = {}


def _mix(position, dem):
    out = {}
    tot = float(sum(dem.values()))
    for role, d in dem.items():
        for a, w in _role_weights(position, role):
            out[a] = out.get(a, 0.0) + w * d / tot
    return out


def weights(scheme, position):
    """(system weights, usual weights) over the position's attributes, or None with no preference."""
    key = (scheme, position)
    if key not in _WEIGHTS:
        from player import ARCHETYPES
        dem = demand(scheme, position)
        if dem is None:
            _WEIGHTS[key] = None
        else:
            usual = {r: v[0] for r, v in ARCHETYPES[position].items()}
            _WEIGHTS[key] = (_mix(position, dem), _mix(position, usual))
    return _WEIGHTS[key]


def _soft(d):
    """Soft limits: small differences pass through, large ones level off."""
    import math
    cap = MAX_UP if d > 0 else MAX_DOWN
    return cap * math.tanh(d / cap)


def delta_for(player, scheme):
    """Scheme OVR minus OVR for a player in a system (0.0 where the system has no preference)."""
    if scheme is None or player.position in ("K", "P"):
        return 0.0

    def calc():
        w = weights(scheme, player.position)
        if w is None:
            return 0.0
        sys_w, usual = w
        a = player.attrs
        ca, ref = REF[player.position]
        above = player.ca - ca
        d_avg = 0.0
        for k in sorted(set(sys_w) | set(usual)):
            level, rise = ref.get(k, (50.0, 0.0))
            d_avg += (sys_w.get(k, 0.0) - usual.get(k, 0.0)) * (a.get(k, 30) - level - rise * above)
        d_ca = d_avg * CA_PER_POINT
        return _soft(STRENGTH * d_ca * OVR_SPREAD / OVR_ANCHORS[player.position][1])

    return _cached(player, ("scheme", scheme), calc)


_FOCUS = {}


def focus(scheme, position):
    """
    {attribute: share} of the skills a system asks for at a position more than usual: where fit shows on the
    field. The shares are set so that, over the usual mix, they are worth as much as 1.0 on every skill, as far
    as FOCUS_CAP allows. Empty where the system has no preference.
    """
    key = (scheme, position)
    if key not in _FOCUS:
        w = weights(scheme, position)
        out = {}
        if w is not None:
            sys_w, usual = w
            lean = {k: v - usual.get(k, 0.0) for k, v in sys_w.items() if k not in OFF_FIELD}
            top = max(lean.values())
            lean = {k: v / top for k, v in lean.items() if v > FOCUS_MIN * top}
            lo, hi = 0.0, 60.0
            for _ in range(40):                     # the scale that makes the shares worth 1.0 in all
                mid = (lo + hi) / 2.0
                if sum(usual.get(k, 0.0) * min(FOCUS_CAP, mid * v) for k, v in lean.items()) < 1.0:
                    lo = mid
                else:
                    hi = mid
            out = {k: min(FOCUS_CAP, hi * v) for k, v in lean.items()}
        _FOCUS[key] = out
    return _FOCUS[key]


def delta(player, team):
    """Scheme OVR minus OVR in a team's system."""
    return delta_for(player, scheme_for(team, player.position))


def scheme_ovr(player, team, base=None):
    """
    His OVR in a team's system (base: the OVR to adjust, for example the scouts' estimate).
    Without a team (a free agent) it is his plain OVR.
    """
    b = player.ovr if base is None else base
    v = shown_from_grade(grade_from_shown(b) + delta(player, team))     # the edge is in grade points
    return int(round(max(1.0, min(99.0, v))))


def wanted_roles(scheme, position):
    """(roles the system wants, roles it wastes) at a position, for display."""
    from player import ARCHETYPES
    fit = SCHEME_FIT.get(scheme or "", {})
    roles = list(ARCHETYPES.get(position, {}))
    return [r for r in roles if r in fit.get("+", ())], [r for r in roles if r in fit.get("-", ())]


def explain(player, team):
    """One plain-language line on how he fits a team's system."""
    scheme = scheme_for(team, player.position)
    if scheme is None:
        return "Kickers and punters are rated the same in every system."
    want, waste = wanted_roles(scheme, player.position)
    side = "offense" if player.position in OFF_POS else "defense"
    if not want and not waste:
        return f"The {scheme} {side} has no special demands at {player.position}: he rates his usual OVR."
    d = delta(player, team)
    role = player.best_role[0]
    parts = []
    if want:
        parts.append(f"wants {', '.join(want)}")
    if waste:
        parts.append(f"gets less from {', '.join(waste)}")
    verdict = ("a strong fit" if d >= 3 else "a good fit" if d >= 1 else "a poor fit" if d <= -4
               else "an awkward fit" if d <= -1 else "a neutral fit")
    return (f"The {scheme} {side} {' and '.join(parts)} at {player.position}. His game is as a {role}: "
            f"{verdict} ({d:+.0f}).")
