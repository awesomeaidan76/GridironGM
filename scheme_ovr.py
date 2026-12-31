"""
Scheme overalls: what a player is worth in one team's system.

A player's OVR rates him against the usual mix of jobs at his position. A system asks for
some of those jobs more than others: a Power Run offense wants backs who break tackles
and finish runs, an Air Raid wants backs who catch and run routes. His scheme OVR re-weights
his position's attributes toward the roles the system wants (development.SCHEME_FIT: "+"
roles it gets the most out of, "-" roles it wastes), so the same ratings read higher in a
system that suits them and lower in one that doesn't (a versatile receiving back who is a
90 in general can read 83 in a power-run offense).

It is the staff's view of fit, worked out from his real attributes. On the field a share of it goes into
his game-day form (engine.GameSim._fit_form, FIT_FORM points per point of edge, scaled by the
scheme_fit_strength setting): a man who suits the system gets called into what he does best. It also shapes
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

# Typical attribute levels at each position in a freshly generated league (6 seeds). The edge is
# measured from these, so a system that leans on an attribute most players at a position lack
# doesn't mark the whole position down: only players below the usual level there lose by it.
REF_ATTRS = {
    "QB": {"acceleration": 63, "agility": 60, "awareness": 61, "ball_security": 59, "composure": 62,
           "decision_making": 62, "deep_accuracy": 61, "leadership": 61, "medium_accuracy": 60, "play_action":
           60, "pocket_presence": 61, "progression_reads": 62, "screen_accuracy": 59, "short_accuracy": 59,
           "speed": 60, "strength": 46, "throw_power": 61, "throw_under_pressure": 59, "touch": 60, "vision":
           50},
    "RB": {"acceleration": 78, "agility": 74, "awareness": 45, "ball_security": 46, "break_tackle": 44,
           "catching": 47, "contact_balance": 47, "juke_spin": 47, "pass_block": 46, "short_route_running":
           47, "speed": 74, "stamina": 69, "stiff_arm": 45, "strength": 51, "vision": 46},
    "FB": {"acceleration": 63, "awareness": 52, "ball_security": 52, "break_tackle": 52, "catching": 51,
           "contact_balance": 53, "impact_block": 56, "pass_block": 52, "run_block": 55,
           "short_route_running": 46, "speed": 60, "stamina": 71, "strength": 70, "vision": 52},
    "WR": {"acceleration": 79, "agility": 76, "awareness": 51, "ball_security": 51, "break_tackle": 51,
           "catch_in_traffic": 52, "catching": 52, "deep_route_running": 53, "jumping": 68,
           "medium_route_running": 52, "release": 53, "separation": 52, "short_route_running": 53,
           "spectacular_catch": 53, "speed": 79, "strength": 42},
    "TE": {"acceleration": 70, "agility": 64, "awareness": 56, "ball_security": 55, "catch_in_traffic": 55,
           "catching": 55, "deep_route_running": 57, "impact_block": 56, "jumping": 65,
           "medium_route_running": 55, "pass_block": 55, "release": 55, "run_block": 55, "separation": 56,
           "short_route_running": 57, "spectacular_catch": 56, "speed": 70, "strength": 66},
    "OT": {"acceleration": 55, "agility": 53, "awareness": 58, "footwork": 59, "impact_block": 58,
           "pass_block": 60, "pulling": 57, "run_block": 58, "stamina": 75, "strength": 78},
    "IOL": {"acceleration": 54, "agility": 49, "awareness": 57, "footwork": 58, "impact_block": 56,
            "pass_block": 56, "pulling": 59, "run_block": 58, "stamina": 74, "strength": 79},
    "DT": {"acceleration": 62, "agility": 49, "block_shedding": 55, "finesse_move": 53, "gap_awareness": 54,
           "pass_rush_iq": 57, "play_recognition": 54, "power_move": 56, "run_stop": 55, "speed": 44,
           "stamina": 67, "strength": 82, "tackling": 54},
    "EDGE": {"acceleration": 76, "agility": 65, "block_shedding": 55, "finesse_move": 54, "gap_awareness": 53,
             "pass_rush_iq": 54, "play_recognition": 53, "power_move": 54, "pursuit": 53, "run_stop": 53,
             "speed": 69, "strength": 66, "tackling": 54},
    "LB": {"acceleration": 73, "agility": 67, "awareness": 55, "block_shedding": 54, "hit_power": 56,
           "leadership": 41, "man_coverage": 53, "pass_rush_iq": 55, "play_recognition": 55, "power_move": 56,
           "pursuit": 55, "run_stop": 55, "speed": 71, "strength": 62, "tackling": 55, "zone_coverage": 54},
    "CB": {"acceleration": 79, "agility": 77, "anticipation": 50, "awareness": 48, "interception": 49,
           "jumping": 67, "man_coverage": 49, "pass_breakup": 47, "play_recognition": 46, "press_technique":
           49, "speed": 79, "strength": 47, "tackling": 48, "zone_coverage": 48},
    "S": {"acceleration": 77, "agility": 74, "anticipation": 55, "awareness": 53, "hit_power": 54,
          "interception": 53, "jumping": 67, "man_coverage": 55, "pass_breakup": 53, "play_recognition": 54,
          "pursuit": 53, "speed": 77, "strength": 53, "tackling": 54, "zone_coverage": 53},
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
        ref = REF_ATTRS[player.position]
        d_avg = sum((sys_w.get(k, 0.0) - usual.get(k, 0.0)) * (a.get(k, 30) - ref.get(k, 50))
                    for k in sorted(set(sys_w) | set(usual)))
        d_ca = d_avg * CA_PER_POINT
        return _soft(STRENGTH * d_ca * OVR_SPREAD / OVR_ANCHORS[player.position][1])

    return _cached(player, ("scheme", scheme), calc)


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
