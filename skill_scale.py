"""
skill_scale.py - what a player's skills read, position by position (plain data and small functions, no UI).

The match engine works with raw attributes (Player.attrs). They were tuned as a set, and a raw 70 does not
mean the same everywhere: receivers and corners are so fast that an average starter's technique sits in the
high 60s, while a slow quarterback's sits near 80. So, like OVR, every skill the manager sees is read on a
scale of its own position: SKILL_SCALE holds, for each skill, the raw number an average starter has and what
that should read next to the rest of the league. Receivers have better hands than tight ends, tight ends than
backs, backs than corners.

The order never changes, 99 stays 99, and nothing in the simulation reads this file: a skill's reading can be
moved here without changing a single result. Skills that are not listed read as they are.
"""

# {position: {attribute: (raw number of an average starter, what it reads)}}. The raw numbers were measured on
# settled leagues (four leagues, 48 seasons, players with 8 or more starts).
SKILL_SCALE = {
    "QB": {"throw_power": (79, 84), "short_accuracy": (78, 80), "speed": (67, 70), "acceleration": (69, 74)},
    "RB": {"vision": (74, 80), "speed": (83, 88), "acceleration": (86, 89), "agility": (82, 85),
           "break_tackle": (68, 79), "contact_balance": (70, 79), "juke_spin": (69, 80), "stiff_arm": (61, 76),
           "ball_security": (66, 82), "catching": (62, 68), "catch_in_traffic": (48, 58),
           "spectacular_catch": (46, 54), "short_route_running": (61, 64), "medium_route_running": (48, 51),
           "release": (46, 50), "separation": (52, 56), "pass_block": (59, 58), "strength": (60, 66),
           "awareness": (59, 78), "stamina": (77, 83)},
    "FB": {"run_block": (68, 70), "impact_block": (63, 74), "pass_block": (62, 62), "catching": (56, 62),
           "awareness": (58, 74)},
    "WR": {"catching": (71, 83), "catch_in_traffic": (66, 79), "spectacular_catch": (64, 80),
           "short_route_running": (69, 79), "medium_route_running": (70, 79), "deep_route_running": (68, 78),
           "release": (69, 78), "separation": (69, 79), "speed": (83, 90), "acceleration": (83, 90),
           "agility": (81, 87), "jumping": (72, 84), "ball_security": (60, 74), "awareness": (61, 79),
           "vision": (48, 64), "juke_spin": (51, 68), "break_tackle": (59, 64)},
    "TE": {"catching": (73, 79), "catch_in_traffic": (70, 78), "spectacular_catch": (66, 73),
           "short_route_running": (70, 72), "medium_route_running": (70, 70), "deep_route_running": (66, 63),
           "release": (66, 66), "separation": (68, 66), "run_block": (66, 66), "pass_block": (65, 61),
           "impact_block": (63, 65), "speed": (74, 81), "acceleration": (73, 82), "agility": (68, 77),
           "strength": (72, 74), "jumping": (69, 80), "awareness": (63, 79), "ball_security": (62, 72)},
    "OT": {"pass_block": (76, 81), "run_block": (70, 78), "footwork": (73, 80), "impact_block": (67, 78),
           "pulling": (65, 74), "strength": (83, 87), "awareness": (67, 80)},
    "IOL": {"run_block": (71, 80), "pass_block": (69, 78), "impact_block": (67, 80), "pulling": (67, 77),
            "footwork": (68, 76), "strength": (83, 87), "awareness": (66, 80)},
    "DT": {"block_shedding": (75, 79), "run_stop": (74, 80), "power_move": (72, 79), "finesse_move": (67, 70),
           "pass_rush_iq": (71, 76), "gap_awareness": (68, 79), "tackling": (70, 77), "strength": (89, 87),
           "play_recognition": (64, 74), "acceleration": (69, 78)},
    "EDGE": {"power_move": (73, 79), "finesse_move": (74, 79), "pass_rush_iq": (72, 79),
             "block_shedding": (74, 77), "run_stop": (70, 75), "tackling": (71, 76), "gap_awareness": (65, 74),
             "pursuit": (67, 80), "play_recognition": (64, 74), "speed": (76, 82), "acceleration": (84, 87),
             "strength": (77, 79)},
    "LB": {"tackling": (79, 84), "play_recognition": (72, 80), "pursuit": (75, 83), "block_shedding": (72, 74),
           "run_stop": (71, 79), "zone_coverage": (69, 70), "man_coverage": (65, 63), "hit_power": (71, 80),
           "pass_rush_iq": (66, 68), "power_move": (65, 66), "awareness": (70, 80), "speed": (77, 84),
           "acceleration": (79, 86), "agility": (72, 80), "strength": (70, 74), "interception": (46, 58),
           "pass_breakup": (51, 62)},
    "CB": {"man_coverage": (72, 80), "zone_coverage": (70, 79), "press_technique": (65, 77),
           "anticipation": (64, 80), "pass_breakup": (65, 80), "interception": (65, 77), "tackling": (59, 62),
           "catching": (48, 60), "speed": (84, 90), "acceleration": (84, 91), "agility": (82, 88),
           "jumping": (73, 84), "awareness": (59, 78), "play_recognition": (56, 76)},
    "S": {"zone_coverage": (72, 79), "man_coverage": (68, 69), "anticipation": (67, 80),
          "play_recognition": (66, 79), "interception": (64, 73), "pass_breakup": (65, 74),
          "tackling": (67, 77), "hit_power": (63, 77), "pursuit": (64, 80), "speed": (81, 87),
          "acceleration": (81, 88), "agility": (77, 83), "awareness": (63, 79), "catching": (44, 58),
          "jumping": (70, 80)},
    "K": {"kick_power": (69, 81), "kick_accuracy": (71, 80), "composure": (70, 79)},
    "P": {"punt_power": (71, 80), "punt_accuracy": (69, 80), "composure": (67, 78)},
}

BELOW = 0.8         # points read per raw point below an average starter
TOP = 99


def read(value, attr, position):
    """A raw attribute (1-99) as it reads at a position, 1-99."""
    ref = SKILL_SCALE.get(position, {}).get(attr)
    if ref is None:
        return int(round(value))
    raw, target = ref
    if value >= raw:
        v = target + (TOP - target) * (value - raw) / float(TOP - raw)
    else:
        v = target - BELOW * (raw - value)
    return max(1, min(TOP, int(round(v))))


def skill(player, attr, slot=None):
    """
    What the manager sees for one of a player's skills, on the scale of `slot` (default: his own position).
    A player converting to a new position moves from his old position's scale to the new one as he learns it.
    """
    value = player.attrs.get(attr, 0)
    pos = slot or player.position
    old = player.converted_from
    if slot is None and old and old != pos:
        import position_fit
        start = position_fit.start_familiarity(old, pos)
        know = (position_fit.familiarity(player, pos) - start) / max(1.0, position_fit.SETTLED - start)
        know = max(0.0, min(1.0, know))
        return int(round(read(value, attr, old) * (1.0 - know) + read(value, attr, pos) * know))
    return read(value, attr, pos)


def skills(player):
    """All of his skills as the manager sees them: {attribute: 1-99}."""
    return {a: skill(player, a) for a in player.attrs}
