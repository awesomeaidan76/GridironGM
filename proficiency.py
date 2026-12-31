"""
proficiency.py - situational strengths and weaknesses, read from the ratings a player already has (plain data
and small functions, no UI).

Two quarterbacks can both have 90 short accuracy and still be different passers: one lives on quick slants and
reads underneath coverage, the other is at his best outside the numbers and on anticipation throws. No new
numbers are added for that. Each football situation is a blend of existing attributes (SITUATIONS), and a
player's proficiency in it is how far that blend stands above or below HIS OWN average over his position's
situations, measured against what is normal at the position (REF, fitted on settled leagues by
tools/proficiency_probe.py --fit).

So proficiency says what kind of player he is, never how good: an elite passer and a backup can both be
"especially good from a clean pocket". How good he is stays the job of his overall and his skills.

The match engine uses it a little (GameSim._prof_edge): in the situations it can see on a play, a player plays
up to EDGE_PER_SD attribute points better per standard deviation of proficiency, worse in his weak ones. Because
every player's situations are read against his own average, the edges add up to about nothing over his game and
over the league: they move who does well where, not how much the league produces.
"""

import math

# {position: {situation: (name, attribute weights)}}. Weights add up to 1. The engine looks a situation up by its
# key, so a key named in engine.py must stay; one the engine never asks about is still a true blend of ratings the
# engine uses in that situation, shown to the manager only.
_RECEIVER = {
    "quick_routes": ("Quick routes", {"short_route_running": 0.4, "agility": 0.2, "release": 0.2,
                                      "acceleration": 0.2}),
    "intermediate": ("Intermediate routes", {"medium_route_running": 0.45, "separation": 0.25, "release": 0.15,
                                             "awareness": 0.15}),
    "deep_threat": ("Getting deep", {"speed": 0.35, "deep_route_running": 0.35, "release": 0.15,
                                    "spectacular_catch": 0.15}),
    "vs_press": ("Beating press", {"release": 0.45, "strength": 0.3, "agility": 0.25}),
    "vs_zone": ("Finding holes in zones", {"awareness": 0.4, "medium_route_running": 0.25,
                                           "short_route_running": 0.2, "catching": 0.15}),
    "contested": ("Contested catches", {"catch_in_traffic": 0.35, "spectacular_catch": 0.3, "jumping": 0.2,
                                        "strength": 0.15}),
    "after_catch": ("Yards after the catch", {"speed": 0.25, "agility": 0.25, "break_tackle": 0.2, "juke_spin": 0.15,
                                        "vision": 0.15}),
    "red_zone": ("Red-zone catches", {"jumping": 0.25, "spectacular_catch": 0.25, "catch_in_traffic": 0.25,
                                     "short_route_running": 0.25}),
    "third_down": ("Moving the chains", {"catching": 0.3, "short_route_running": 0.2,
                                         "medium_route_running": 0.2, "awareness": 0.3}),
}

SITUATIONS = {
    "QB": {
        "quick_game": ("Quick game (slants, hitches)", {"short_accuracy": 0.4, "decision_making": 0.25,
                                                        "progression_reads": 0.2, "awareness": 0.15}),
        "outside": ("Throws outside the numbers", {"throw_power": 0.3, "medium_accuracy": 0.3, "deep_accuracy": 0.1,
                                            "touch": 0.15, "anticipation": 0.15}),
        "anticipation": ("Anticipation throws", {"anticipation": 0.45, "progression_reads": 0.2,
                                                 "medium_accuracy": 0.2, "decision_making": 0.15}),
        "underneath": ("Reading underneath coverage", {"progression_reads": 0.35, "decision_making": 0.3,
                                                       "awareness": 0.2, "short_accuracy": 0.15}),
        "deep_ball": ("Deep ball", {"deep_accuracy": 0.45, "throw_power": 0.25, "touch": 0.3}),
        "clean_pocket": ("Throwing from a clean pocket", {"short_accuracy": 0.25, "medium_accuracy": 0.3,
                                                 "progression_reads": 0.25, "touch": 0.2}),
        "pressure": ("Throwing under pressure", {"throw_under_pressure": 0.45, "pocket_presence": 0.25, "composure": 0.15,
                                        "throw_power": 0.15}),
        "play_action": ("Play-action throws", {"play_action": 0.5, "medium_accuracy": 0.2, "deep_accuracy": 0.15,
                                        "awareness": 0.15}),
        "screens": ("Screens and touch passes", {"screen_accuracy": 0.6, "touch": 0.2, "awareness": 0.2}),
        "red_zone": ("Red-zone throws", {"touch": 0.3, "short_accuracy": 0.2, "decision_making": 0.25,
                                  "composure": 0.25}),
        "third_down": ("Third-down throws", {"composure": 0.3, "decision_making": 0.25, "progression_reads": 0.25,
                                      "medium_accuracy": 0.2}),
    },
    "RB": {
        "inside": ("Inside runs", {"vision": 0.3, "contact_balance": 0.25, "break_tackle": 0.2, "strength": 0.15,
                                   "acceleration": 0.1}),
        "outside": ("Outside runs", {"speed": 0.35, "acceleration": 0.25, "agility": 0.2, "juke_spin": 0.2}),
        "short_yardage": ("Short yardage", {"strength": 0.3, "contact_balance": 0.3, "break_tackle": 0.2,
                                            "vision": 0.2}),
        "breakaway": ("Breakaway runs", {"speed": 0.5, "juke_spin": 0.2, "agility": 0.2, "vision": 0.1}),
        "receiving": ("Catching out of the backfield", {"catching": 0.35, "short_route_running": 0.3,
                                                         "agility": 0.15, "vision": 0.2}),
        "pass_pro": ("Pass protection", {"pass_block": 0.55, "strength": 0.25, "awareness": 0.2}),
    },
    "FB": {
        "lead_block": ("Lead blocking", {"impact_block": 0.4, "run_block": 0.4, "strength": 0.2}),
        "short_yardage": ("Short yardage", {"strength": 0.3, "contact_balance": 0.3, "break_tackle": 0.2,
                                            "vision": 0.2}),
        "receiving": ("Catching out of the backfield", {"catching": 0.35, "short_route_running": 0.3,
                                                         "agility": 0.15, "vision": 0.2}),
        "pass_pro": ("Pass protection", {"pass_block": 0.55, "strength": 0.25, "awareness": 0.2}),
    },
    "WR": dict(_RECEIVER),
    "TE": dict(_RECEIVER, inline=("In-line blocking", {"run_block": 0.5, "strength": 0.3, "impact_block": 0.2}),
               pass_pro=("Pass protection", {"pass_block": 0.55, "strength": 0.25, "awareness": 0.2})),
    "OT": {
        "vs_speed": ("Pass protection against speed", {"footwork": 0.4, "pass_block": 0.35, "agility": 0.15,
                                                       "awareness": 0.1}),
        "vs_power": ("Anchoring against power", {"strength": 0.45, "pass_block": 0.4, "footwork": 0.15}),
        "passing_down": ("Protecting on obvious passing downs", {"pass_block": 0.4, "footwork": 0.3, "awareness": 0.2,
                                                   "composure": 0.1}),
        "zone_run": ("Zone runs", {"footwork": 0.35, "run_block": 0.35, "agility": 0.15, "awareness": 0.15}),
        "gap_run": ("Gap and power runs", {"impact_block": 0.4, "strength": 0.35, "run_block": 0.25}),
        "pulling": ("Pulling and getting to the second level", {"pulling": 0.5, "agility": 0.2, "speed": 0.15,
                                                                "impact_block": 0.15}),
    },
    "IOL": {
        "vs_speed": ("Pass protection against quickness", {"footwork": 0.4, "pass_block": 0.35, "agility": 0.15,
                                                           "awareness": 0.1}),
        "vs_power": ("Anchoring against power", {"strength": 0.45, "pass_block": 0.4, "footwork": 0.15}),
        "passing_down": ("Protecting on obvious passing downs", {"pass_block": 0.4, "footwork": 0.3, "awareness": 0.2,
                                                   "composure": 0.1}),
        "zone_run": ("Zone runs", {"footwork": 0.35, "run_block": 0.35, "agility": 0.15, "awareness": 0.15}),
        "gap_run": ("Gap and power runs", {"impact_block": 0.4, "strength": 0.35, "run_block": 0.25}),
        "pulling": ("Pulling and getting to the second level", {"pulling": 0.5, "agility": 0.2, "speed": 0.15,
                                                                "impact_block": 0.15}),
        "short_yardage": ("Short yardage push", {"strength": 0.4, "run_block": 0.35, "impact_block": 0.25}),
    },
    "DT": {
        "speed_rush": ("Quickness rush", {"finesse_move": 0.35, "acceleration": 0.35, "agility": 0.2,
                                          "pass_rush_iq": 0.1}),
        "power_rush": ("Power rush", {"power_move": 0.4, "strength": 0.4, "pass_rush_iq": 0.2}),
        "passing_down": ("Rushing on passing downs", {"pass_rush_iq": 0.4, "acceleration": 0.25,
                                                      "finesse_move": 0.2, "power_move": 0.15}),
        "hold_point": ("Holding the point against the run", {"block_shedding": 0.35, "strength": 0.35,
                                                             "run_stop": 0.3}),
        "double_team": ("Taking on double teams", {"strength": 0.5, "block_shedding": 0.3, "run_stop": 0.2}),
        "pursuit": ("Chasing down plays", {"pursuit": 0.4, "speed": 0.3, "tackling": 0.3}),
    },
    "EDGE": {
        "speed_rush": ("Speed rush", {"finesse_move": 0.35, "acceleration": 0.35, "speed": 0.2,
                                      "pass_rush_iq": 0.1}),
        "power_rush": ("Power rush", {"power_move": 0.4, "strength": 0.4, "pass_rush_iq": 0.2}),
        "passing_down": ("Rushing on passing downs", {"pass_rush_iq": 0.4, "acceleration": 0.25,
                                                      "finesse_move": 0.2, "power_move": 0.15}),
        "set_edge": ("Setting the edge", {"block_shedding": 0.3, "strength": 0.25, "run_stop": 0.25,
                                          "gap_awareness": 0.2}),
        "pursuit": ("Chasing down plays", {"pursuit": 0.4, "speed": 0.3, "tackling": 0.3}),
        "drops": ("Dropping into coverage", {"zone_coverage": 0.5, "play_recognition": 0.3, "agility": 0.2}),
    },
    "LB": {
        "run_fits": ("Fitting the run", {"gap_awareness": 0.35, "block_shedding": 0.25, "run_stop": 0.25,
                                  "play_recognition": 0.15}),
        "zone": ("Zone drops", {"zone_coverage": 0.5, "play_recognition": 0.25, "awareness": 0.25}),
        "man": ("Covering backs and tight ends", {"man_coverage": 0.5, "speed": 0.3, "agility": 0.2}),
        "blitz": ("Blitzing", {"pass_rush_iq": 0.3, "acceleration": 0.3, "power_move": 0.2, "finesse_move": 0.2}),
        "pursuit": ("Running sideline to sideline", {"pursuit": 0.4, "speed": 0.3, "tackling": 0.3}),
    },
    "CB": {
        "press": ("Press-man coverage", {"press_technique": 0.45, "man_coverage": 0.3, "agility": 0.15, "strength": 0.1}),
        "off_man": ("Off-man coverage", {"man_coverage": 0.4, "speed": 0.25, "acceleration": 0.15, "anticipation": 0.2}),
        "zone": ("Zone coverage", {"zone_coverage": 0.45, "anticipation": 0.25, "play_recognition": 0.3}),
        "deep": ("Carrying deep routes", {"speed": 0.45, "man_coverage": 0.25, "jumping": 0.15,
                                          "anticipation": 0.15}),
        "ball_skills": ("Playing the ball", {"interception": 0.5, "pass_breakup": 0.2, "jumping": 0.15,
                                             "catching": 0.15}),
        "run_support": ("Run support", {"tackling": 0.5, "pursuit": 0.2, "hit_power": 0.15,
                                        "block_shedding": 0.15}),
    },
    "S": {
        "deep_middle": ("Covering the deep middle", {"zone_coverage": 0.35, "speed": 0.25, "anticipation": 0.2,
                                        "play_recognition": 0.2}),
        "zone": ("Underneath zones", {"zone_coverage": 0.45, "play_recognition": 0.3, "awareness": 0.25}),
        "man": ("Covering tight ends", {"man_coverage": 0.45, "strength": 0.2, "speed": 0.2, "jumping": 0.15}),
        "box": ("Playing in the box", {"tackling": 0.3, "run_stop": 0.25, "block_shedding": 0.2,
                                       "hit_power": 0.25}),
        "ball_skills": ("Taking the ball away", {"interception": 0.5, "pass_breakup": 0.2, "jumping": 0.15,
                                      "catching": 0.15}),
        "blitz": ("Blitzing", {"pass_rush_iq": 0.35, "acceleration": 0.35, "tackling": 0.3}),
    },
    "K": {
        "long": ("Long field goals", {"kick_power": 0.6, "kick_accuracy": 0.4}),
        "short": ("Chip shots and extra points", {"kick_accuracy": 0.8, "composure": 0.2}),
        "clutch": ("Clutch kicks", {"composure": 0.6, "kick_accuracy": 0.4}),
    },
    "P": {
        "distance": ("Booming punts", {"punt_power": 0.7, "punt_accuracy": 0.3}),
        "placement": ("Pinning teams deep", {"punt_accuracy": 0.7, "composure": 0.3}),
        "pressure": ("Punting under pressure", {"composure": 0.6, "punt_power": 0.4}),
    },
}

# {position: {situation: (mean, standard deviation)}} of the blend against his own average, among starters of
# settled leagues. Fitted by tools/proficiency_probe.py --fit; a position or situation missing here reads as
# (0, 4).
REF = {
    "QB": {"quick_game": (1.82, 3.96), "outside": (-2.97, 4.54), "anticipation": (-9.75, 4.12), "underneath": (2.64, 5.00), "deep_ball": (1.04, 6.54), "clean_pocket": (0.78, 4.33), "pressure": (0.90, 6.84), "play_action": (0.82, 4.88), "screens": (0.50, 6.04), "red_zone": (1.66, 3.55), "third_down": (2.57, 3.23)},
    "RB": {"inside": (-3.37, 4.42), "outside": (9.01, 5.77), "short_yardage": (-6.45, 5.91), "breakaway": (6.62, 5.28), "receiving": (-0.13, 6.58), "pass_pro": (-5.67, 5.77)},
    "FB": {"lead_block": (4.15, 5.54), "short_yardage": (0.79, 5.07), "receiving": (-5.29, 6.09), "pass_pro": (0.35, 4.44)},
    "WR": {"quick_routes": (5.92, 4.48), "intermediate": (-1.87, 4.83), "deep_threat": (4.24, 5.29), "vs_press": (-2.95, 5.11), "vs_zone": (-2.28, 4.57), "contested": (-3.87, 6.62), "after_catch": (3.26, 5.52), "red_zone": (-0.18, 4.88), "third_down": (-2.28, 4.07)},
    "TE": {"quick_routes": (1.78, 4.21), "intermediate": (0.42, 5.82), "deep_threat": (2.90, 4.93), "vs_press": (0.44, 4.03), "vs_zone": (0.95, 5.04), "contested": (0.84, 5.58), "after_catch": (-8.09, 4.33), "red_zone": (1.04, 3.95), "third_down": (0.90, 5.07), "inline": (-1.25, 8.96), "pass_pro": (0.07, 7.57)},
    "OT": {"vs_speed": (-0.78, 5.00), "vs_power": (6.78, 3.98), "passing_down": (-1.09, 4.61), "zone_run": (-1.98, 3.12), "gap_run": (3.77, 7.90), "pulling": (-6.69, 6.04)},
    "IOL": {"vs_speed": (-2.88, 5.61), "vs_power": (5.47, 4.40), "passing_down": (-3.03, 5.63), "zone_run": (-2.04, 2.90), "gap_run": (4.20, 6.76), "pulling": (-6.87, 7.02), "short_yardage": (5.16, 6.50)},
    "DT": {"speed_rush": (-5.88, 7.68), "power_rush": (6.98, 5.23), "passing_down": (-0.64, 5.95), "hold_point": (4.11, 6.19), "double_team": (6.82, 5.85), "pursuit": (-11.40, 6.15)},
    "EDGE": {"speed_rush": (4.77, 6.76), "power_rush": (1.19, 7.52), "passing_down": (3.01, 4.27), "set_edge": (1.18, 6.77), "pursuit": (0.86, 5.26), "drops": (-11.02, 4.26)},
    "LB": {"run_fits": (-1.75, 6.89), "zone": (-1.37, 5.95), "man": (0.79, 6.07), "blitz": (-0.03, 6.52), "pursuit": (2.36, 5.49)},
    "CB": {"press": (-0.44, 6.79), "off_man": (7.07, 3.81), "zone": (-3.53, 7.93), "deep": (9.14, 3.55), "ball_skills": (-2.08, 6.60), "run_support": (-10.15, 6.89)},
    "S": {"deep_middle": (6.90, 5.29), "zone": (2.31, 5.87), "man": (5.68, 5.11), "box": (-9.70, 6.34), "ball_skills": (0.54, 7.45), "blitz": (-5.73, 5.37)},
    "K": {"long": (-2.52, 6.85), "short": (0.51, 4.35), "clutch": (2.01, 3.99)},
    "P": {"distance": (-0.67, 4.90), "placement": (-0.10, 7.41), "pressure": (0.77, 5.11)},
}

# Situations the match engine does not look up itself: the run game and run defense already weigh these ratings
# play by play (trenches.py, by run concept), kickers and punters by distance. They are shown, not added again.
READ_ONLY = {"TE": {"inline"}, "FB": {"lead_block"},
             "OT": {"zone_run", "gap_run", "pulling"}, "IOL": {"zone_run", "gap_run", "pulling", "short_yardage"},
             "DT": {"speed_rush", "power_rush", "hold_point", "double_team", "pursuit"},
             "EDGE": {"speed_rush", "power_rush", "set_edge", "pursuit", "drops"},
             "LB": {"run_fits", "pursuit"}, "CB": {"run_support"}, "S": {"box"},
             "K": {"long", "short", "clutch"}, "P": {"distance", "placement", "pressure"}}


def on_field(position, key):
    """True when the match engine adds this situation's edge on plays where it comes up."""
    return key in SITUATIONS.get(position, {}) and key not in READ_ONLY.get(position, ())


# Short and intermediate routes by the throw they ask of a quarterback (deep balls and screens have their own)
ROUTE_FAMILY = {r: "quick_game" for r in ("slant", "hitch", "stick", "drag", "spot", "whip", "angle", "arrow",
                                          "jerk", "choice", "option", "pop", "checkdown", "flat")}
ROUTE_FAMILY.update({r: "outside" for r in ("quick out", "out", "deep out", "comeback", "back-shoulder", "bench",
                                            "sail")})

CAP = 6.0                # most attribute points all of a play's situations together can add or take away
EDGE_PER_SD = 2.0        # attribute points on the field per standard deviation of proficiency
Z_CAP = 2.5
SPECIALTY, STRENGTH, WEAKNESS = 1.6, 0.8, -0.8


def _blend(attrs, weights):
    return sum(attrs.get(a, 30) * w for a, w in weights.items())


def raw(attrs, position):
    """{situation: blend - his own average over the position's situations}, in attribute points."""
    table = SITUATIONS.get(position)
    if not table:
        return {}
    b = {k: _blend(attrs, w) for k, (_, w) in table.items()}
    own = sum(b.values()) / len(b)
    return {k: v - own for k, v in b.items()}


def scores(attrs, position):
    """{situation: z}: how far each situation stands out in his game, against what is normal at the position."""
    ref = REF.get(position, {})
    out = {}
    for k, v in raw(attrs, position).items():
        m, sd = ref.get(k, (0.0, 4.0))
        out[k] = max(-Z_CAP, min(Z_CAP, (v - m) / max(0.5, sd)))
    return out


def edges(player):
    """{situation: attribute points} the match engine adds in that situation (zero on average)."""
    return {k: z * EDGE_PER_SD for k, z in scores(player.attrs, player.position).items()}


def name(position, key):
    return SITUATIONS.get(position, {}).get(key, (key.replace("_", " ").capitalize(), None))[0]


def tier(z):
    if z >= SPECIALTY:
        return "Specialty"
    if z >= STRENGTH:
        return "Strength"
    if z <= WEAKNESS:
        return "Weakness"
    return "Solid"


def grade(z):
    """A letter for a proficiency, A+ .. D, read against his own game (C = like the rest of his game)."""
    for floor, g in ((1.6, "A+"), (1.1, "A"), (0.6, "B"), (-0.6, "C"), (-1.1, "C-")):
        if z >= floor:
            return g
    return "D"


def profile(player, slot=None):
    """
    [(situation, name, z, tier, [the two ratings behind it])] for the manager, strongest first. `slot` reads him
    at another position's situations (a converted player, a depth chart slot).
    """
    pos = slot or player.position
    table = SITUATIONS.get(pos, {})
    out = []
    for k, z in scores(player.attrs, pos).items():
        w = table[k][1]
        top = sorted(w, key=lambda a: -w[a])[:2]
        out.append((k, table[k][0], z, tier(z), top))
    out.sort(key=lambda r: -r[2])
    return out


def highlights(player, n_good=3, n_bad=2):
    """(strengths, weaknesses): the situations that stand out, as profile() rows."""
    rows = profile(player)
    good = [r for r in rows if r[2] >= STRENGTH][:n_good]
    bad = [r for r in reversed(rows) if r[2] <= WEAKNESS][:n_bad]
    return good, bad


def summary(player):
    """One plain line for a hover card or a scouting note, or '' when nothing stands out."""
    good, bad = highlights(player, 2, 1)
    parts = []
    if good:
        parts.append("Best at " + " and ".join(_low(r[1]) for r in good))
    if bad:
        parts.append(("weakest at " if good else "Weakest at ") + _low(bad[0][1]))
    return "; ".join(parts)


def _low(label):
    return label[0].lower() + label[1:]


def spread(position):
    """How many standard deviations wide the league reads (used by tests): sqrt of the number of situations."""
    return math.sqrt(len(SITUATIONS.get(position, {})))
