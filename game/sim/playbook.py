"""
playbook.py — formations, routes, plays and defensive coverages.

Everything here is built from standard football vocabulary (formations,
route trees, run schemes and coverage shells that every coach uses), so it
can be extended freely. Coaches' systems weight the concepts they like, and
extra plays can be dropped into the `playbooks/` folder as JSON files (see
docs/PLAYBOOK_FORMAT.md).

Coordinates are in yards from the ball, from the offense's point of view:
x is left (-) / right (+), y is downfield (+) / backfield (-).
Field width is 53.3 yards, so the sidelines are at about x = ±26.6.
"""
import json
import os
import random

from app_paths import HOME

# ── Formations ────────────────────────────────────────────────────────────────
# Skill slots: X (split end), Z (flanker), SL / SL2 (slots), TE / TE2 / TE3, RB, FB
# (in 20 personnel the FB spot is a second running back).
# Linemen and the QB are added automatically.

OL = {"LT": (-4.4, -0.6), "LG": (-2.2, -0.5), "C": (0.0, -0.4), "RG": (2.2, -0.5), "RT": (4.4, -0.6)}

FORMATIONS = {
    # 11 personnel
    "Gun Doubles":      {"pers": "11", "qb": -5, "slots": {"X": (-22, -0.5), "SL": (-12, -1.2), "Z": (21, -1.2),
                                                           "TE": (6.6, -0.6), "RB": (1.5, -5.2)}},
    "Gun Trips Right":  {"pers": "11", "qb": -5, "slots": {"X": (-22, -0.5), "SL": (11, -1.2), "Z": (21, -1.2),
                                                           "TE": (6.6, -0.6), "RB": (-1.5, -5.2)}},
    "Gun Bunch Right":  {"pers": "11", "qb": -5, "slots": {"X": (-22, -0.5), "TE": (8.5, -0.8), "SL": (10, -2.2),
                                                           "Z": (11.5, -0.8), "RB": (-1.5, -5.2)}},
    "Singleback Trips": {"pers": "11", "qb": -1, "slots": {"X": (-22, -0.5), "SL": (11, -1.2), "Z": (20, -1.2),
                                                           "TE": (6.6, -0.6), "RB": (0, -7)}},
    "Pistol Doubles":   {"pers": "11", "qb": -4, "slots": {"X": (-22, -0.5), "SL": (-11, -1.2), "Z": (21, -1.2),
                                                           "TE": (6.6, -0.6), "RB": (0, -7)}},
    # 12 personnel
    "Singleback Ace":   {"pers": "12", "qb": -1, "slots": {"X": (-21, -0.5), "TE": (-6.6, -0.6), "TE2": (6.6, -0.6),
                                                           "Z": (21, -1.2), "RB": (0, -7)}},
    "Gun Y-Trips":      {"pers": "12", "qb": -5, "slots": {"X": (-22, -0.5), "TE2": (-6.6, -0.6), "TE": (10, -1.2),
                                                           "Z": (20, -1.2), "RB": (1.5, -5.2)}},
    "Singleback Wing":  {"pers": "12", "qb": -1, "slots": {"X": (-21, -0.5), "TE": (6.6, -0.6), "TE2": (8.2, -1.6),
                                                           "Z": (21, -1.2), "RB": (0, -7)}},
    # 21 / 22 personnel
    "I-Form Pro":       {"pers": "21", "qb": -1, "slots": {"X": (-21, -0.5), "TE": (6.6, -0.6), "Z": (20, -1.2),
                                                           "FB": (0, -4.5), "RB": (0, -7)}},
    "Strong I":         {"pers": "21", "qb": -1, "slots": {"X": (-21, -0.5), "TE": (6.6, -0.6), "Z": (20, -1.2),
                                                           "FB": (2.4, -4.5), "RB": (0, -7)}},
    "I-Form Heavy":     {"pers": "22", "qb": -1, "slots": {"X": (-18, -0.5), "TE": (-6.6, -0.6), "TE2": (6.6, -0.6),
                                                           "FB": (0, -4.5), "RB": (0, -7)}},
    # 10 personnel
    "Gun Spread":       {"pers": "10", "qb": -5, "slots": {"X": (-22, -0.5), "SL": (-12, -1.2), "SL2": (12, -1.2),
                                                           "Z": (22, -1.2), "RB": (1.5, -5.2)}},
    "Gun Trips Empty":  {"pers": "10", "qb": -5, "slots": {"X": (-22, -0.5), "RB": (-12, -1.2), "SL": (9, -1.2),
                                                           "SL2": (15, -1.2), "Z": (22, -1.2)}},
    "Gun Twins":        {"pers": "11", "qb": -5, "slots": {"X": (-22, -0.5), "SL": (-15, -1.2), "Z": (21, -1.2),
                                                           "TE": (6.6, -0.6), "RB": (1.5, -5.2)}},
    "Gun Wing":         {"pers": "11", "qb": -5, "slots": {"X": (-22, -0.5), "SL": (-12, -1.2), "Z": (21, -1.2),
                                                           "TE": (8.2, -1.6), "RB": (-1.5, -5.2)}},
    "Singleback Bunch": {"pers": "11", "qb": -1, "slots": {"X": (-21, -0.5), "TE": (8.5, -0.8), "SL": (10, -2.2),
                                                           "Z": (11.5, -0.8), "RB": (0, -7)}},
    "Pistol Ace":       {"pers": "12", "qb": -4, "slots": {"X": (-21, -0.5), "TE": (-6.6, -0.6), "TE2": (6.6, -0.6),
                                                           "Z": (21, -1.2), "RB": (0, -7)}},
    "Pistol Wing":      {"pers": "12", "qb": -4, "slots": {"X": (-21, -0.5), "TE": (6.6, -0.6), "TE2": (8.2, -1.6),
                                                           "Z": (21, -1.2), "RB": (0, -7)}},
    "Pro Set":          {"pers": "21", "qb": -1, "slots": {"X": (-21, -0.5), "TE": (6.6, -0.6), "Z": (20, -1.2),
                                                           "FB": (-2.4, -5), "RB": (2.4, -5)}},
    "Wing-T":           {"pers": "21", "qb": -1, "slots": {"X": (-20, -0.5), "TE": (6.6, -0.6), "Z": (8.4, -1.6),
                                                           "FB": (0, -4.5), "RB": (-2.6, -5)}},
    "Flexbone":         {"pers": "10", "qb": -1, "slots": {"X": (-20, -0.5), "SL": (-6.2, -1.4), "SL2": (6.2, -1.4),
                                                           "Z": (20, -0.5), "RB": (0, -4.5)}},
    "Gun Quads":        {"pers": "10", "qb": -5, "slots": {"X": (-22, -0.5), "SL": (8, -1.2), "SL2": (13, -1.2),
                                                           "Z": (21, -1.2), "RB": (17, -0.5)}},
    # 13 personnel: three tight ends
    "Singleback Jumbo": {"pers": "13", "qb": -1, "slots": {"X": (-21, -0.5), "TE": (-6.6, -0.6), "TE2": (6.6, -0.6),
                                                           "TE3": (8.2, -1.6), "RB": (0, -7)}},
    "Gun Trey":         {"pers": "13", "qb": -5, "slots": {"X": (-22, -0.5), "TE": (6.6, -0.6), "TE2": (9.0, -1.4),
                                                           "TE3": (11.5, -1.4), "RB": (-1.5, -5.2)}},
    # 20 personnel: two running backs, no tight end
    "Gun Split Backs":  {"pers": "20", "qb": -5, "slots": {"X": (-22, -0.5), "SL": (-12, -1.2), "Z": (21, -1.2),
                                                           "RB": (-2.2, -5.2), "FB": (2.2, -5.2)}},
    "Pistol Pony":      {"pers": "20", "qb": -4, "slots": {"X": (-22, -0.5), "SL": (11, -1.2), "Z": (21, -1.2),
                                                           "RB": (0, -7), "FB": (-2.6, -4.6)}},
    # 23 personnel: the goal-line jumbo package
    "Goal Line":        {"pers": "23", "qb": -1, "slots": {"TE": (-6.6, -0.6), "TE2": (6.6, -0.6), "TE3": (8.2, -1.6),
                                                           "FB": (0, -4.2), "RB": (0, -6.5)}},
}

PERSONNEL_SLOTS = {"11": ["X", "Z", "SL", "TE", "RB"], "12": ["X", "Z", "TE", "TE2", "RB"],
                   "21": ["X", "Z", "TE", "FB", "RB"], "22": ["X", "TE", "TE2", "FB", "RB"],
                   "10": ["X", "Z", "SL", "SL2", "RB"], "13": ["X", "TE", "TE2", "TE3", "RB"],
                   "20": ["X", "Z", "SL", "FB", "RB"], "23": ["TE", "TE2", "TE3", "FB", "RB"]}
# A slot a play gives no route takes the route of the first of these it does have
ROUTE_ALIAS = {"TE3": ("SL", "Z"), "SL2": (), "TE2": ()}


def route_for(play, slot):
    """The route a formation slot runs in a pass play ('block' if none)."""
    routes = play["routes"]
    if slot in routes:
        return routes[slot]
    for alt in ROUTE_ALIAS.get(slot, ()):
        if alt in routes:
            return routes[alt]
    return "block"

# ── Routes ────────────────────────────────────────────────────────────────────
# Waypoints relative to the receiver's alignment. dx > 0 means *toward the
# sideline on his side* ("outside"), dx < 0 toward the middle. Each route has a
# depth class the engine understands and a nominal catch depth.
ROUTES = {
    "go":        {"cls": "deep",   "depth": 24, "path": [(0, 0), (0.5, 10), (0.5, 32)]},
    "post":      {"cls": "deep",   "depth": 20, "path": [(0, 0), (0, 12), (-8, 26)]},
    "corner":    {"cls": "deep",   "depth": 18, "path": [(0, 0), (0, 11), (8, 22)]},
    "seam":      {"cls": "deep",   "depth": 18, "path": [(0, 0), (0, 28)]},
    "wheel":     {"cls": "deep",   "depth": 18, "path": [(0, 0), (5, 2), (8, 7), (8, 26)]},
    "dig":       {"cls": "medium", "depth": 13, "path": [(0, 0), (0, 13), (-13, 13)]},
    "deep out":  {"cls": "medium", "depth": 12, "path": [(0, 0), (0, 12), (7, 12)]},
    "comeback":  {"cls": "medium", "depth": 13, "path": [(0, 0), (0, 16), (3, 13)]},
    "curl":      {"cls": "medium", "depth": 11, "path": [(0, 0), (0, 12), (-1.5, 10)]},
    "cross":     {"cls": "medium", "depth": 14, "path": [(0, 0), (0, 6), (-26, 15)]},
    "sail":      {"cls": "medium", "depth": 13, "path": [(0, 0), (0, 8), (8, 14)]},
    "hitch":     {"cls": "short",  "depth": 6,  "path": [(0, 0), (0, 7), (0, 5.5)]},
    "slant":     {"cls": "short",  "depth": 6,  "path": [(0, 0), (0, 2), (-7, 9)]},
    "quick out": {"cls": "short",  "depth": 5,  "path": [(0, 0), (0, 5), (6, 5)]},
    "stick":     {"cls": "short",  "depth": 6,  "path": [(0, 0), (0, 6), (1, 5)]},
    "drag":      {"cls": "short",  "depth": 4,  "path": [(0, 0), (-1, 2), (-20, 5)]},
    "flat":      {"cls": "short",  "depth": 2,  "path": [(0, 0), (4, 1), (11, 3)]},
    "angle":     {"cls": "short",  "depth": 4,  "path": [(0, 0), (4, 1), (1, 6)]},
    "checkdown": {"cls": "short",  "depth": 3,  "path": [(0, 0), (1, 2), (-2, 4)]},
    "swing":     {"cls": "screen", "depth": -1, "path": [(0, 0), (5, -1.5), (10, 0)]},
    "bubble":    {"cls": "screen", "depth": 0,  "path": [(0, 0), (3, -1.5), (6, -0.5)]},
    "screen":    {"cls": "screen", "depth": -1, "path": [(0, 0), (-3, -2), (-2, -1)]},
    "skinny post": {"cls": "deep", "depth": 18, "path": [(0, 0), (0, 10), (-3, 24)]},
    "fade":      {"cls": "deep",   "depth": 20, "path": [(0, 0), (2, 8), (4, 26)]},
    "sluggo":    {"cls": "deep",   "depth": 22, "path": [(0, 0), (0, 2), (-3, 5), (-2, 8), (0, 30)]},
    "out-and-up": {"cls": "deep",  "depth": 20, "path": [(0, 0), (0, 6), (4, 7), (4, 28)]},
    "post-corner": {"cls": "deep", "depth": 20, "path": [(0, 0), (0, 10), (-3, 14), (5, 23)]},
    "climb":     {"cls": "medium", "depth": 14, "path": [(0, 0), (-3, 8), (-4, 15), (-4, 14)]},
    "bench":     {"cls": "medium", "depth": 12, "path": [(0, 0), (0, 9), (8, 14)]},
    "hook":      {"cls": "medium", "depth": 10, "path": [(0, 0), (0, 11), (-1, 9)]},
    "spot":      {"cls": "short",  "depth": 5,  "path": [(0, 0), (-1, 4), (-3, 5.5)]},
    "whip":      {"cls": "short",  "depth": 5,  "path": [(0, 0), (-3, 4), (3, 5)]},
    "choice":    {"cls": "short",  "depth": 7,  "path": [(0, 0), (0, 7), (-1, 7)]},
    "option":    {"cls": "short",  "depth": 6,  "path": [(0, 0), (0, 5), (2, 6)]},
    "arrow":     {"cls": "short",  "depth": 3,  "path": [(0, 0), (6, 3), (11, 4)]},
    "tunnel":    {"cls": "screen", "depth": -1, "path": [(0, 0), (-3, -1), (-6, 1)]},
    "slip":      {"cls": "screen", "depth": -1, "path": [(0, 0), (1, 1), (-2, -1), (-4, 0)]},
    "banana":    {"cls": "medium", "depth": 12, "path": [(0, 0), (1, 4), (4, 9), (7, 12)]},
    "leak":      {"cls": "deep",   "depth": 18, "path": [(0, 0), (-1, 1), (-6, 4), (-18, 16)]},
    "pop":       {"cls": "short",  "depth": 8,  "path": [(0, 0), (0, 2), (0.5, 9)]},
    "jailbreak": {"cls": "screen", "depth": -1, "path": [(0, 0), (0, 1.5), (-4, -1), (-8, 0)]},
    "block":     {"cls": "block",  "depth": 0,  "path": []},
}

# ── Pass concepts ─────────────────────────────────────────────────────────────
# routes by slot; any slot not listed stays in to block. "cls" is the depth the
# concept is built to attack (matches the engine's call); tags help filtering.

PASS_PLAYS = [
    {"name": "Four Verticals", "cls": "deep", "routes": {"X": "go", "Z": "go", "SL": "seam", "SL2": "seam",
                                                         "TE": "seam", "TE2": "seam", "RB": "checkdown"}},
    {"name": "Post-Dig", "cls": "deep", "routes": {"X": "dig", "Z": "post", "SL": "go", "TE": "drag",
                                                   "TE2": "flat", "RB": "checkdown", "FB": "flat"}},
    {"name": "Go-Corner", "cls": "deep", "routes": {"X": "go", "Z": "corner", "SL": "corner", "TE": "seam",
                                                    "TE2": "flat", "RB": "flat"}},
    {"name": "Dagger", "cls": "medium", "routes": {"X": "go", "SL": "seam", "Z": "dig", "TE": "dig",
                                                   "TE2": "flat", "RB": "checkdown", "SL2": "dig"}},
    {"name": "Smash", "cls": "medium", "routes": {"X": "hitch", "SL": "corner", "Z": "hitch", "TE": "corner",
                                                  "SL2": "corner", "RB": "flat", "TE2": "flat"}},
    {"name": "Flood", "cls": "medium", "routes": {"Z": "go", "SL": "deep out", "TE": "flat", "X": "post",
                                                  "SL2": "deep out", "TE2": "deep out", "RB": "checkdown"}},
    {"name": "Levels", "cls": "medium", "routes": {"X": "go", "SL": "dig", "TE": "drag", "Z": "deep out",
                                                   "SL2": "dig", "TE2": "drag", "RB": "angle"}},
    {"name": "Curl-Flat", "cls": "medium", "routes": {"X": "curl", "Z": "curl", "SL": "flat", "TE": "flat",
                                                      "SL2": "curl", "TE2": "curl", "RB": "checkdown"}},
    {"name": "Y-Cross", "cls": "medium", "routes": {"X": "go", "Z": "post", "TE": "cross", "SL": "sail",
                                                    "SL2": "drag", "TE2": "flat", "RB": "checkdown"}},
    {"name": "Comeback", "cls": "medium", "routes": {"X": "comeback", "Z": "comeback", "SL": "seam",
                                                     "TE": "drag", "SL2": "seam", "RB": "flat"}},
    {"name": "Mesh", "cls": "short", "routes": {"SL": "drag", "TE": "drag", "X": "corner", "Z": "sail",
                                                "SL2": "drag", "TE2": "flat", "RB": "angle"}},
    {"name": "Stick", "cls": "short", "routes": {"TE": "stick", "SL": "flat", "Z": "go", "X": "slant",
                                                 "SL2": "stick", "TE2": "flat", "RB": "swing"}},
    {"name": "Slant-Flat", "cls": "short", "routes": {"X": "slant", "Z": "slant", "SL": "flat", "TE": "seam",
                                                      "SL2": "flat", "TE2": "flat", "RB": "checkdown", "FB": "flat"}},
    {"name": "All Hitch", "cls": "short", "routes": {"X": "hitch", "Z": "hitch", "SL": "hitch", "SL2": "hitch",
                                                     "TE": "stick", "TE2": "hitch", "RB": "checkdown"}},
    {"name": "Shallow Cross", "cls": "short", "routes": {"SL": "drag", "TE": "dig", "X": "go", "Z": "curl",
                                                         "SL2": "drag", "TE2": "flat", "RB": "checkdown"}},
    {"name": "Quick Outs", "cls": "short", "routes": {"X": "quick out", "Z": "quick out", "SL": "slant",
                                                      "SL2": "slant", "TE": "stick", "RB": "flat"}},
    {"name": "RB Screen", "cls": "screen", "routes": {"RB": "screen", "X": "go", "Z": "go", "SL": "drag",
                                                      "TE": "block"}},
    {"name": "Bubble Screen", "cls": "screen", "routes": {"SL": "bubble", "SL2": "bubble", "X": "block",
                                                          "Z": "block", "TE": "block", "RB": "block"}},
    {"name": "Swing", "cls": "screen", "routes": {"RB": "swing", "X": "go", "Z": "slant", "SL": "hitch",
                                                  "TE": "drag", "FB": "flat"}},
    # Play-action
    {"name": "PA Boot", "cls": "medium", "pa": True, "routes": {"X": "dig", "Z": "go", "TE": "flat",
                                                                 "FB": "flat", "TE2": "cross", "SL": "corner"}},
    {"name": "PA Shot", "cls": "deep", "pa": True, "routes": {"X": "post", "Z": "go", "TE": "corner",
                                                               "SL": "go", "TE2": "block"}},
    {"name": "PA Crossers", "cls": "medium", "pa": True, "routes": {"X": "cross", "Z": "dig", "TE": "drag",
                                                                     "SL": "go", "TE2": "flat", "FB": "flat"}},
    # ── Air Raid ──
    {"name": "Snag", "cls": "short", "routes": {"SL": "spot", "Z": "corner", "RB": "arrow", "X": "slant",
                                                "TE": "spot", "SL2": "spot", "TE2": "arrow"}},
    {"name": "Y-Option", "cls": "short", "routes": {"TE": "option", "X": "go", "Z": "go", "SL": "hitch",
                                                    "SL2": "option", "RB": "swing"}},
    {"name": "Shallow", "cls": "short", "routes": {"SL": "drag", "TE": "dig", "X": "skinny post", "Z": "curl",
                                                   "SL2": "dig", "TE2": "drag", "RB": "checkdown"}},
    # ── West Coast ──
    {"name": "Spacing", "cls": "short", "routes": {"X": "hitch", "SL": "hitch", "TE": "stick", "Z": "curl",
                                                   "SL2": "hitch", "TE2": "flat", "RB": "flat", "FB": "flat"}},
    {"name": "Drive", "cls": "short", "routes": {"SL": "drag", "TE": "dig", "X": "go", "Z": "curl",
                                                 "SL2": "drag", "TE2": "flat", "RB": "checkdown"}},
    {"name": "Hank", "cls": "medium", "routes": {"X": "curl", "Z": "curl", "SL": "hook", "TE": "hook",
                                                 "SL2": "hook", "TE2": "flat", "RB": "swing"}},
    {"name": "Texas", "cls": "short", "routes": {"RB": "angle", "TE": "seam", "X": "curl", "Z": "curl",
                                                 "SL": "seam", "TE2": "flat", "FB": "flat"}},
    {"name": "Sluggo", "cls": "deep", "routes": {"X": "sluggo", "Z": "go", "SL": "curl", "TE": "drag",
                                                 "SL2": "curl", "RB": "checkdown"}},
    # ── Run and Shoot ──
    {"name": "Choice", "cls": "short", "forms": ["Gun Spread", "Gun Trips Empty"],
     "routes": {"SL": "choice", "SL2": "choice", "X": "go", "Z": "go", "RB": "checkdown", "TE": "choice"}},
    {"name": "Go", "cls": "deep", "forms": ["Gun Spread", "Gun Quads"],
     "routes": {"X": "go", "Z": "go", "SL": "bench", "SL2": "hitch", "RB": "checkdown", "TE": "bench"}},
    {"name": "Switch", "cls": "deep", "forms": ["Gun Spread", "Gun Twins"],
     "routes": {"X": "out-and-up", "SL": "fade", "Z": "post-corner", "SL2": "seam", "TE": "seam",
                "RB": "checkdown"}},
    # ── Pro Style / Coryell ──
    {"name": "Yankee", "cls": "deep", "pa": True, "routes": {"X": "post", "Z": "cross", "TE": "block",
                                                             "RB": "block", "SL": "go", "TE2": "flat", "FB": "flat"}},
    {"name": "Mills", "cls": "deep", "routes": {"Z": "post", "SL": "dig", "X": "go", "TE": "dig",
                                                "SL2": "dig", "RB": "checkdown"}},
    {"name": "Hi-Lo", "cls": "medium", "routes": {"SL": "drag", "TE": "dig", "X": "go", "Z": "curl",
                                                  "SL2": "dig", "RB": "flat"}},
    # ── Spread / RPO ──
    {"name": "Glance RPO", "cls": "short", "rpo": True, "routes": {"X": "skinny post", "Z": "hitch",
                                                                   "SL": "seam", "TE": "block", "RB": "block"}},
    {"name": "Bubble RPO", "cls": "screen", "rpo": True, "routes": {"SL": "bubble", "SL2": "bubble",
                                                                    "X": "block", "Z": "block", "TE": "block",
                                                                    "RB": "block"}},
    {"name": "Stick RPO", "cls": "short", "rpo": True, "routes": {"TE": "stick", "SL": "stick", "SL2": "stick",
                                                                  "X": "go", "Z": "slant", "RB": "block"}},
    {"name": "Slant RPO", "cls": "short", "rpo": True, "routes": {"X": "slant", "Z": "slant", "SL": "slant",
                                                                  "TE": "block", "RB": "block"}},
    {"name": "Climb", "cls": "medium", "routes": {"Z": "go", "SL": "quick out", "X": "cross", "SL2": "climb",
                                                  "TE": "climb", "RB": "checkdown"}},
    {"name": "Spot", "cls": "short", "routes": {"X": "go", "SL": "spot", "TE": "arrow", "Z": "corner",
                                                "SL2": "spot", "RB": "flat"}},
    # ── Wing-T / Flexbone ──
    {"name": "Waggle", "cls": "medium", "pa": True, "forms": ["Wing-T"],
     "routes": {"X": "post", "TE": "corner", "Z": "flat", "FB": "flat", "RB": "block"}},
    {"name": "Keep Pass", "cls": "short", "pa": True, "forms": ["Wing-T"],
     "routes": {"TE": "drag", "Z": "corner", "X": "go", "FB": "flat", "RB": "block"}},
    {"name": "Option Pass", "cls": "deep", "pa": True, "forms": ["Flexbone"],
     "routes": {"SL": "wheel", "SL2": "seam", "X": "post", "Z": "go", "RB": "block"}},
    {"name": "Flexbone Seams", "cls": "medium", "pa": True, "forms": ["Flexbone"],
     "routes": {"SL": "seam", "SL2": "seam", "X": "curl", "Z": "curl", "RB": "block"}},
    # ── Screens ──
    {"name": "Tunnel Screen", "cls": "screen", "routes": {"Z": "tunnel", "X": "block", "SL": "block",
                                                          "TE": "block", "RB": "block"}},
    {"name": "TE Slip Screen", "cls": "screen", "routes": {"TE": "slip", "X": "go", "Z": "go", "SL": "drag",
                                                           "RB": "flat"}},
    # ── Modern NFL concepts ──
    {"name": "Spider 2 Y Banana", "cls": "medium", "pa": True,
     "routes": {"TE": "banana", "FB": "flat", "RB": "flat", "X": "go", "Z": "post", "SL": "dig",
                "TE2": "flat"}},
    {"name": "Leak", "cls": "deep", "pa": True, "routes": {"X": "post", "Z": "dig", "TE": "leak", "SL": "go",
                                                          "TE2": "block", "FB": "flat", "RB": "block"}},
    {"name": "Scissors", "cls": "deep", "routes": {"X": "post", "SL": "corner", "Z": "post", "SL2": "corner",
                                                   "TE": "corner", "TE2": "drag", "RB": "checkdown"}},
    {"name": "Hoss", "cls": "short", "routes": {"X": "hitch", "SL": "seam", "Z": "hitch", "SL2": "seam",
                                                "TE": "seam", "TE2": "hitch", "RB": "checkdown"}},
    {"name": "Jailbreak Screen", "cls": "screen", "routes": {"Z": "jailbreak", "X": "block", "SL": "block",
                                                              "TE": "block", "RB": "block"}},
    {"name": "Pop Pass", "cls": "short", "rpo": True, "motion": {"slot": "SL", "kind": "jet"},
     "routes": {"TE": "pop", "X": "go", "Z": "hitch", "SL": "flat", "RB": "block"}},
    # Specials
    {"name": "Flea Flicker", "cls": "deep", "pa": True, "trick": True,
     "routes": {"X": "post", "Z": "go", "TE": "block", "SL": "go", "TE2": "block"}},
    {"name": "Hail Mary", "cls": "hail", "routes": {"X": "go", "Z": "go", "SL": "go", "SL2": "go",
                                                    "TE": "go", "TE2": "go", "RB": "checkdown"}},
]

# ── Run plays ─────────────────────────────────────────────────────────────────
# path: the ball carrier's track (relative to his alignment, x toward play side)
RUN_PATHS = {
    "inside zone":  [(0, 0), (1.5, 2), (2.5, 6), (2, 12)],
    "outside zone": [(0, 0), (5, 2.5), (9, 6), (11, 12)],
    "power":        [(0, 0), (2, 3), (3, 7), (3.5, 12)],
    "counter":      [(0, 0), (-1.5, 1), (2.5, 4), (4, 11)],
    "draw":         [(0, 0), (0, 1.5), (0.5, 6), (0, 12)],
    "toss":         [(0, 0), (6, 1), (11, 4), (14, 12)],
    "jet sweep":    [(0, 0), (-10, -2), (-18, 0), (-20, 8)],
    "reverse":      [(0, 0), (-8, -3), (-18, -1), (-22, 8)],
    "sneak":        [(0, 0), (0, 1.5), (0, 2.5)],
    "trap":         [(0, 0), (0.5, 2), (0.5, 6), (0, 12)],
    "lead":         [(0, 0), (1.5, 3), (2, 7), (2, 12)],
    "buck sweep":   [(0, 0), (-2, -1), (6, 1), (12, 5), (14, 12)],
    "pitch":        [(0, 0), (8, 0), (14, 4), (16, 12)],
    "dive":         [(0, 0), (1, 2), (1.5, 6), (1, 12)],
    "qb run":       [(0, 0), (3, 1), (5, 5), (6, 12)],
    "zone read":    [(0, 0), (1.5, 2), (2.5, 6), (2, 12)],
    "keep":         [(0, 0), (-3, 0.5), (-6, 4), (-7, 12)],
    "inverted veer": [(0, 0), (7, 0), (12, 4), (14, 12)],
    "veer keep":    [(0, 0), (1, 1.5), (1.5, 6), (1, 12)],
    "midline":      [(0, 0), (0.3, 2), (0.5, 6), (0, 12)],
    "speed option": [(0, 0), (4, 1), (7, 4), (8, 12)],
    "scramble":     [(0, 0), (-3, -2), (6, 2), (8, 10)],
    "duo":          [(0, 0), (0.8, 2), (1.2, 6), (1, 12)],
    "split zone":   [(0, 0), (1.5, 2), (1.5, 6), (0, 12)],
    "pin and pull": [(0, 0), (4, 1.5), (8, 4), (10, 12)],
    "qb counter":   [(0, 0), (-1.5, 0.5), (2.5, 3), (4, 11)],
    "qb power":     [(0, 0), (1.5, 2), (3, 6), (3.5, 12)],
    "crack toss":   [(0, 0), (6, 1), (12, 4), (15, 12)],
    "wildcat":      [(0, 0), (1.5, 2.5), (2.5, 7), (2.5, 12)],
}

# Run concepts the engine can call (key = engine name)
RUN_CONCEPT_INFO = {
    "inside zone": "Linemen step playside together; the back reads the first down lineman and cuts",
    "outside zone": "Stretch play: the line reaches toward the sideline and the back bends it back or bounces",
    "power": "Gap scheme with the backside guard pulling to lead through the hole",
    "counter": "Misdirection: the back steps away, then follows two pullers back the other way",
    "draw": "Linemen show pass, then the back takes a delayed hand-off; good against pass rushes",
    "toss": "Quick pitch to the back running for the edge",
    "jet sweep": "A receiver in motion takes the hand-off at full speed to the perimeter",
    "trap": "A defensive lineman is let through and kicked out by a pulling guard",
    "lead": "Iso / lead: the fullback leads through the hole and takes on the linebacker",
    "buck sweep": "Wing-T staple: both guards pull and the tailback follows them around the end",
    "zone read": "Inside zone where the QB reads the backside end: hand off, or keep it himself",
    "inverted veer": "The back runs wide while the QB reads the end and keeps it inside behind a pulling guard",
    "triple option": "Flexbone option: give to the dive back, keep, or pitch to the trailing back",
    "midline": "Option off the defensive tackle: give inside to the fullback or the QB keeps up the middle",
    "speed option": "QB attacks the edge and pitches to the back when the end commits",
    "duo": "Downhill gap run with double teams on both sides of the ball and no pullers; the back reads the "
           "middle linebacker. Best against two-high shells with a light box",
    "split zone": "Inside zone with a tight end or fullback coming back across the formation to kick out the "
                  "unblocked backside end",
    "pin and pull": "Outside run: playside linemen block down (pin) while the others pull around them to lead "
                    "the back to the edge",
    "qb counter": "Designed quarterback run: the back fakes one way, two linemen pull and the QB follows them "
                  "back the other way",
    "qb power": "Designed quarterback power: the back becomes a lead blocker, giving the offense an extra hat "
                "at the point of attack",
    "crack toss": "A toss where the receivers block down on the linebacker and safety (crack) and a lineman "
                  "pulls around for the corner",
    "wildcat": "Direct snap to a running back with the QB split wide; he reads the end and keeps it or hands "
               "off to the man in jet motion. An extra blocker, but no passing threat",
}

# Which formations each personnel group uses for runs and passes
RUN_FORMS = {"11": ["Gun Doubles", "Singleback Trips", "Pistol Doubles", "Gun Trips Right", "Gun Twins",
                    "Gun Wing"],
             "12": ["Singleback Ace", "Singleback Wing", "Pistol Ace", "Pistol Wing"],
             "21": ["I-Form Pro", "Strong I", "Pro Set", "Wing-T"],
             "22": ["I-Form Heavy"], "10": ["Gun Spread", "Flexbone"],
             "13": ["Singleback Jumbo", "Gun Trey"], "20": ["Gun Split Backs", "Pistol Pony"],
             "23": ["Goal Line"]}
PASS_FORMS = {"11": ["Gun Doubles", "Gun Trips Right", "Gun Bunch Right", "Singleback Trips", "Pistol Doubles",
                     "Gun Twins", "Gun Wing", "Singleback Bunch"],
              "12": ["Singleback Ace", "Gun Y-Trips", "Singleback Wing", "Pistol Ace", "Pistol Wing"],
              "21": ["I-Form Pro", "Strong I", "Pro Set", "Wing-T"],
              "22": ["I-Form Heavy"], "10": ["Gun Spread", "Gun Trips Empty", "Gun Quads", "Flexbone"],
              "13": ["Singleback Jumbo", "Gun Trey"], "20": ["Gun Split Backs", "Pistol Pony"],
              "23": ["Goal Line"]}

# Systems: how much each scheme likes each pass concept (default 1.0)
SCHEME_CONCEPTS = {
    "Air Raid":      {"Mesh": 3.0, "Four Verticals": 2.5, "Y-Cross": 2.2, "Stick": 1.8, "Shallow Cross": 1.6},
    "West Coast":    {"Slant-Flat": 2.4, "Curl-Flat": 2.0, "Shallow Cross": 2.0, "Stick": 1.6, "Swing": 1.8},
    "Pro Style":     {"Dagger": 1.8, "Smash": 1.8, "PA Boot": 1.6, "Levels": 1.4},
    "Air Coryell":   {"Post-Dig": 2.6, "Go-Corner": 2.2, "Comeback": 2.2, "Dagger": 1.6},
    "Run and Shoot": {"Four Verticals": 2.0, "Flood": 1.8, "Quick Outs": 1.8, "All Hitch": 1.6},
    "Spread Option": {"Bubble Screen": 2.4, "Slant-Flat": 1.6, "Stick": 1.5, "Four Verticals": 1.3},
    "Power Run":     {"PA Boot": 2.4, "PA Shot": 2.0, "Curl-Flat": 1.5, "Flood": 1.4},
    "Zone Run":      {"PA Boot": 2.6, "PA Crossers": 2.4, "Shallow Cross": 1.5, "Dagger": 1.3, "Yankee": 1.6},
    "Pistol":        {"PA Boot": 2.0, "Glance RPO": 2.2, "Stick RPO": 1.8, "Spot": 1.6, "Climb": 1.6,
                      "Sluggo": 1.4},
    "Wing-T":        {"Waggle": 6.0, "Keep Pass": 4.0, "PA Boot": 2.0, "Yankee": 1.5},
    "Flexbone":      {"Option Pass": 6.0, "Flexbone Seams": 4.0, "PA Shot": 2.0},
}
SCHEME_CONCEPTS["Air Raid"].update({"Snag": 1.8, "Y-Option": 1.6, "Shallow": 2.6})
SCHEME_CONCEPTS["West Coast"].update({"Spacing": 2.2, "Drive": 2.2, "Hank": 1.8, "Texas": 1.8})
SCHEME_CONCEPTS["Run and Shoot"].update({"Choice": 3.0, "Go": 2.4, "Switch": 1.8})
SCHEME_CONCEPTS["Pro Style"].update({"Yankee": 1.8, "Mills": 1.6, "Hi-Lo": 1.6, "Drive": 1.3})
SCHEME_CONCEPTS["Air Coryell"].update({"Mills": 2.4, "Yankee": 2.0, "Sluggo": 1.6})
SCHEME_CONCEPTS["Spread Option"].update({"Glance RPO": 2.4, "Bubble RPO": 2.4, "Stick RPO": 2.0,
                                         "Slant RPO": 1.8, "Climb": 1.8, "Spot": 1.6, "Tunnel Screen": 1.6})
SCHEME_CONCEPTS["Power Run"].update({"Yankee": 2.0, "Leak": 1.6, "Spider 2 Y Banana": 1.5})
SCHEME_CONCEPTS["Wide Zone"] = {"PA Boot": 2.8, "PA Crossers": 2.6, "Leak": 2.4, "Spider 2 Y Banana": 2.2,
                                "Yankee": 1.8, "Drive": 1.5, "Dagger": 1.3, "Jailbreak Screen": 1.4,
                                "Shallow Cross": 1.4}
SCHEME_CONCEPTS["Air Raid"]["Hoss"] = 2.2
SCHEME_CONCEPTS["Run and Shoot"]["Hoss"] = 1.4
SCHEME_CONCEPTS["West Coast"].update({"Spider 2 Y Banana": 2.4, "Jailbreak Screen": 1.3})
SCHEME_CONCEPTS["Pro Style"].update({"Spider 2 Y Banana": 1.6, "Scissors": 1.6, "Leak": 1.3})
SCHEME_CONCEPTS["Air Coryell"]["Scissors"] = 2.2
SCHEME_CONCEPTS["Spread Option"].update({"Pop Pass": 2.0, "Jailbreak Screen": 1.4, "Hoss": 1.3})
SCHEME_CONCEPTS["Pistol"].update({"Pop Pass": 1.6, "Leak": 1.4})
SCHEME_CONCEPTS["Zone Run"].update({"Leak": 1.8, "Spider 2 Y Banana": 1.4})

# Formation preferences by system (multiplies the base weight)
SCHEME_FORMS = {
    "Air Raid": {"Gun Doubles": 2.0, "Gun Trips Right": 2.0, "Gun Spread": 2.0, "Gun Twins": 1.5},
    "Run and Shoot": {"Gun Spread": 4.0, "Gun Twins": 2.0, "Gun Quads": 1.5},
    "Spread Option": {"Gun Doubles": 1.5, "Gun Trips Right": 1.5, "Gun Spread": 1.5, "Pistol Doubles": 1.5},
    "Pistol": {"Pistol Doubles": 4.0, "Pistol Ace": 4.0, "Pistol Wing": 3.0, "Pistol Pony": 3.0},
    "Power Run": {"I-Form Pro": 2.0, "Strong I": 2.0, "I-Form Heavy": 2.0, "Pro Set": 1.5},
    "Pro Style": {"I-Form Pro": 1.5, "Singleback Ace": 1.5, "Pro Set": 1.5, "Singleback Trips": 1.3},
    "Zone Run": {"Singleback Ace": 2.0, "Singleback Wing": 2.0, "Gun Wing": 1.5, "Pistol Wing": 1.5},
    "West Coast": {"Singleback Trips": 1.5, "Gun Doubles": 1.3, "Pro Set": 1.5, "Singleback Bunch": 1.5},
    "Air Coryell": {"Singleback Ace": 1.5, "I-Form Pro": 1.5, "Gun Doubles": 1.3},
    "Wing-T": {"Wing-T": 12.0},
    "Flexbone": {"Flexbone": 12.0},
    "Wide Zone": {"Singleback Wing": 1.8, "I-Form Pro": 1.6, "Pro Set": 1.4, "Gun Wing": 1.2,
                  "Singleback Ace": 1.3},
}

# Run game by system: extra weight added to the engine's base run-concept mix
SCHEME_RUNS = {
    "Power Run": {"power": 0.9, "lead": 0.6, "counter": 0.3, "trap": 0.2},
    "Zone Run": {"inside zone": 0.6, "outside zone": 0.9},
    "Spread Option": {"zone read": 1.2, "inverted veer": 0.6, "speed option": 0.3, "draw": 0.2},
    "Pistol": {"zone read": 0.9, "inverted veer": 0.4, "power": 0.3, "counter": 0.2},
    "Wing-T": {"buck sweep": 1.4, "trap": 0.9, "counter": 0.7, "inside zone": -0.4, "lead": 0.3},
    "Flexbone": {"triple option": 2.4, "midline": 0.9, "toss": 0.5, "trap": 0.4, "inside zone": -0.6,
                 "outside zone": -0.4},
    "Air Raid": {"draw": 0.4, "zone read": 0.2},
    "Run and Shoot": {"draw": 0.5, "trap": 0.2},
    "Pro Style": {"lead": 0.3, "power": 0.2},
    "West Coast": {"outside zone": 0.2, "trap": 0.2},
    "Air Coryell": {"power": 0.2, "lead": 0.2},
    "Wide Zone": {"outside zone": 1.2, "split zone": 0.5, "duo": 0.2, "toss": 0.15, "crack toss": 0.15,
                  "inside zone": -0.2},
}
SCHEME_RUNS["Zone Run"].update({"split zone": 0.4, "duo": 0.15})
SCHEME_RUNS["Power Run"].update({"duo": 0.5, "pin and pull": 0.15})
SCHEME_RUNS["Spread Option"].update({"qb counter": 0.25, "qb power": 0.2, "crack toss": 0.1})
SCHEME_RUNS["Pistol"].update({"qb counter": 0.15, "pin and pull": 0.1, "split zone": 0.2})
SCHEME_RUNS["Pro Style"]["duo"] = 0.3
SCHEME_RUNS["West Coast"].update({"pin and pull": 0.2, "split zone": 0.15})
SCHEME_RUNS["Wing-T"]["crack toss"] = 0.2

# ── Expanded library (Dec 2026) ──────────────────────────────────────────────
# More formations, routes, pass concepts and run schemes, all written from the
# standard coaching vocabulary (concept names every staff uses; the routes are
# our own drawings of them). Two more offensive systems use them most:
# Erhardt-Perkins (one-word concepts run from many formations) and Veer and Shoot
# (very wide splits, vertical shots off the run game).
FORMATIONS.update({
    # condensed splits: receivers tight to the formation for crossers, rubs and crack blocks
    "Singleback Tight": {"pers": "11", "qb": -1, "slots": {"X": (-11, -0.5), "SL": (-7.5, -1.2), "Z": (11, -1.2),
                                                           "TE": (6.6, -0.6), "RB": (0, -7)}},
    # detached tight end as the middle man of trips
    "Gun Trips TE":     {"pers": "11", "qb": -5, "slots": {"X": (-22, -0.5), "TE": (10, -1.2), "SL": (15, -1.2),
                                                           "Z": (21, -1.2), "RB": (-1.5, -5.2)}},
    "I-Form Twins":     {"pers": "21", "qb": -1, "slots": {"TE": (-6.6, -0.6), "Z": (13, -1.2), "X": (21, -0.5),
                                                           "FB": (0, -4.5), "RB": (0, -7)}},
    "Weak I":           {"pers": "21", "qb": -1, "slots": {"X": (-21, -0.5), "TE": (6.6, -0.6), "Z": (20, -1.2),
                                                           "FB": (-2.4, -4.5), "RB": (0, -7)}},
    "Gun Bunch Empty":  {"pers": "10", "qb": -5, "slots": {"X": (-22, -0.5), "RB": (-12, -1.2), "SL": (8.5, -0.8),
                                                           "SL2": (10, -2.2), "Z": (11.5, -0.8)}},
    # Veer and Shoot: receivers split out to the numbers and beyond, the line with wide splits too
    "Gun Wide":         {"pers": "11", "qb": -5, "slots": {"X": (-25, -0.5), "SL": (-16, -1.2), "Z": (25, -1.2),
                                                           "TE": (16, -1.2), "RB": (1.5, -5.2)}},
    "Gun Wide Spread":  {"pers": "10", "qb": -5, "slots": {"X": (-25, -0.5), "SL": (-16, -1.2), "SL2": (16, -1.2),
                                                           "Z": (25, -1.2), "RB": (-1.5, -5.2)}},
})
for _pers, _names in {"11": ["Singleback Tight", "Gun Trips TE", "Gun Wide"], "21": ["I-Form Twins", "Weak I"],
                      "10": ["Gun Wide Spread"]}.items():
    RUN_FORMS[_pers] += _names
for _pers, _names in {"11": ["Singleback Tight", "Gun Trips TE", "Gun Wide"], "21": ["I-Form Twins", "Weak I"],
                      "10": ["Gun Bunch Empty", "Gun Wide Spread"]}.items():
    PASS_FORMS[_pers] += _names
# Formations only one kind of system lines up in (others use them about one time in twenty)
SIGNATURE_FORMS = {"Wing-T": ("Wing-T",), "Flexbone": ("Flexbone",),
                   "Gun Wide": ("Veer and Shoot",), "Gun Wide Spread": ("Veer and Shoot",)}

ROUTES.update({
    "out":       {"cls": "medium", "depth": 10, "path": [(0, 0), (0, 10), (7, 10)]},
    "over":      {"cls": "medium", "depth": 17, "path": [(0, 0), (0, 8), (-22, 18)]},
    "drift":     {"cls": "medium", "depth": 10, "path": [(0, 0), (0, 4), (-5, 11)]},
    "dino":      {"cls": "deep",   "depth": 20, "path": [(0, 0), (0, 6), (1, 5), (2, 8), (7, 24)]},
    "jerk":      {"cls": "short",  "depth": 6,  "path": [(0, 0), (0, 5), (-6, 6), (-5, 6.5), (4, 6)]},
    "back-shoulder": {"cls": "medium", "depth": 12, "path": [(0, 0), (2, 8), (3, 14), (2.5, 12)]},
    "now":       {"cls": "screen", "depth": 0,  "path": [(0, 0), (0, 0.8), (-0.5, -0.3)]},
    "shovel":    {"cls": "screen", "depth": 0,  "path": [(0, 0), (-3, -1.5), (-5, -1), (-5, 2)]},
})

# Plain-English descriptions of every built-in pass concept (Tactics → Playbook and the glossary)
PLAY_DESC = {
    "Four Verticals": "Four receivers go deep, two outside and two up the seams: stretches Cover 3 and Cover 2 "
                      "across the field, with the back as the outlet",
    "Post-Dig": "Coryell shot: a post over the top and a dig underneath it on the same side; the safety can "
                "only take one",
    "Go-Corner": "Shot play: a go route outside and corner routes inside, attacking the sideline deep",
    "Dagger": "A seam clears the middle and a deep dig comes in underneath it: beats Cover 3 and Cover 1",
    "Smash": "Hitch outside with a corner route behind it: the flat defender can't cover both; the classic "
             "Cover 2 beater",
    "Flood": "Three receivers at three depths to one side (go, deep out, flat): beats Cover 3 and Cover 4",
    "Levels": "In-breaking routes at two depths: the hook defender is caught between them",
    "Curl-Flat": "Curl and flat to the same side: a simple high-low read on the flat defender",
    "Y-Cross": "The tight end runs a deep crosser behind the linebackers while the outside clears: an Air "
               "Raid favourite against Cover 3 and quarters",
    "Comeback": "Outside receivers sell the go route and come back to the sideline at 13 yards",
    "Mesh": "Two shallow crossers rub past each other: deadly against man coverage, steady against zone",
    "Stick": "A tight end or slot sits at six yards inside a flat route: a quick high-low on the curl/flat "
             "defender",
    "Slant-Flat": "Slant inside, flat outside: the quickest high-low there is; a West Coast staple",
    "All Hitch": "Everyone stops at six yards: the quarterback throws to the softest cushion",
    "Shallow Cross": "A shallow crosser underneath a dig: beats man and blitzes",
    "Quick Outs": "Speed outs on both sides: time-out-of-bounds throws against soft corners",
    "RB Screen": "Linemen let the rush through, then release to block for the back behind them",
    "Bubble Screen": "The slot steps back for a quick lateral throw while the outside man blocks: punishes "
                     "light boxes and off coverage",
    "Swing": "The back swings out of the backfield into space",
    "PA Boot": "Play-action fake one way, quarterback bootlegs the other with a flat, a crosser and a deep "
               "route all flowing with him",
    "PA Shot": "Play-action, then a post and a go: the big-play call when the safeties bite on the run",
    "PA Crossers": "Play-action with receivers crossing behind linebackers who stepped up for the run",
    "Snag": "A triangle: snag (sit) route, corner over the top and a flat underneath",
    "Y-Option": "The tight end reads his defender and breaks in, out or sits: hard to cover man-to-man",
    "Shallow": "Air Raid shallow: drag underneath, dig over it, skinny post to hold the safety",
    "Spacing": "Five receivers spread across the field at five to six yards: a horizontal stretch of the "
               "underneath zones",
    "Drive": "A shallow cross with a dig behind it: the hook defender has to pick one",
    "Hank": "Curls outside and hooks inside: a zone beater that finds the windows between defenders",
    "Texas": "The back runs an angle route inside the linebacker while the tight end clears the seam",
    "Sluggo": "Slant-and-go: sells the slant to the corner, then runs past him",
    "Choice": "Run and Shoot: the slots choose their route after the snap from what the defense shows",
    "Go": "Run and Shoot go: outside receivers run vertical, the inside men bench and hitch",
    "Switch": "Outside and inside receivers swap paths with double moves: confuses man and zone alike",
    "Yankee": "Play-action deep over: a crosser from one side and a post from the other against a single "
              "deep safety",
    "Mills": "A post over the top and a dig underneath (NCAA): attacks the quarters safety",
    "Hi-Lo": "A shallow and a dig attack one defender at two depths",
    "Glance RPO": "Run-pass option: hand off, or throw the skinny post behind a linebacker who comes up for "
                  "the run",
    "Bubble RPO": "Run-pass option: hand off, or throw the bubble if the defense is short outside",
    "Stick RPO": "Run-pass option with sit routes behind the conflict defender",
    "Slant RPO": "Run-pass option: slants behind linebackers who flow to the run",
    "Climb": "A slot climbs behind the linebackers while a crosser comes underneath: a Cover 3 beater",
    "Spot": "Spot, arrow and corner: a quick triangle that beats zone in the red zone",
    "Waggle": "Wing-T bootleg: the guard pulls to protect, the end runs a corner, the wing a flat",
    "Keep Pass": "Wing-T keep: the quarterback fakes the buck sweep and keeps it with a drag and a corner",
    "Option Pass": "Flexbone: an option fake, then a wheel or seam behind the defense that came up",
    "Flexbone Seams": "Flexbone: both slotbacks release up the seams after the option fake",
    "Tunnel Screen": "A receiver comes back inside behind his linemen",
    "TE Slip Screen": "The tight end blocks, then slips out to the flat behind the rush",
    "Spider 2 Y Banana": "Play-action: the tight end arcs behind the linebackers while the fullback runs to the "
                         "flat",
    "Leak": "Play-action: a tight end slips across the field behind a defense flowing with the run",
    "Scissors": "A post and a corner from the same side cross paths: beats Cover 2 and quarters",
    "Hoss": "Hitches outside, seams inside: a quarters and Cover 3 beater",
    "Jailbreak Screen": "The receiver comes back inside behind released linemen",
    "Pop Pass": "RPO: the tight end pops up the seam off a jet sweep fake",
    "Flea Flicker": "The back takes the hand-off, then pitches it back to the quarterback for a deep throw",
    "Hail Mary": "Everyone goes to the end zone and the quarterback throws it up",
}

PASS_PLAYS[-2:-2] = [
    # Quick game
    {"name": "Tare", "cls": "short", "forms": ["Gun Trips Right", "Singleback Trips", "Gun Trips TE",
                                               "Gun Y-Trips", "Gun Trips Empty"],
     "routes": {"Z": "go", "SL": "quick out", "TE": "quick out", "SL2": "quick out", "X": "slant",
                "RB": "checkdown", "TE2": "quick out"},
     "desc": "Trips: the outside man runs off the corner, the two inside men run quick outs underneath him and "
             "the single receiver backside runs a slant against man"},
    {"name": "Pivot", "cls": "short", "routes": {"SL": "whip", "TE": "flat", "Z": "go", "X": "slant",
                                                 "SL2": "whip", "RB": "checkdown", "TE2": "flat"},
     "desc": "The slot fakes inside and whips back out while a flat route runs under him: a man-coverage "
             "beater on third and short"},
    {"name": "Jerk", "cls": "short", "routes": {"SL": "jerk", "X": "go", "Z": "dig", "TE": "drag",
                                                "SL2": "jerk", "RB": "checkdown", "TE2": "flat"},
     "desc": "The slot runs a shallow cross, plants and snaps back outside when his defender chases him: "
             "built for slot receivers against man"},
    {"name": "Fade-Out", "cls": "short", "rz": True,
     "routes": {"X": "fade", "Z": "fade", "SL": "quick out", "SL2": "quick out", "TE": "stick",
                "RB": "checkdown", "TE2": "quick out"},
     "desc": "Red zone: fades outside with quick outs underneath; the corner can't sit on the out and carry "
             "the fade"},
    {"name": "Stack Rub", "cls": "short", "rz": True,
     "routes": {"Z": "slant", "SL": "flat", "TE": "stick", "X": "fade", "SL2": "flat", "RB": "checkdown"},
     "desc": "Red zone: stacked receivers cross at the snap so their defenders run into each other: a legal "
             "pick against man coverage"},
    # Intermediate
    {"name": "Sail", "cls": "medium", "routes": {"Z": "go", "SL": "sail", "TE": "flat", "X": "dig",
                                                 "SL2": "sail", "RB": "checkdown", "TE2": "flat"},
     "desc": "Three levels to the sideline without play-action: a go clears, a sail breaks at 13 and a flat "
             "holds the cornerback down"},
    {"name": "Bench", "cls": "medium", "routes": {"SL": "bench", "X": "go", "Z": "go", "TE": "flat",
                                                  "SL2": "bench", "RB": "checkdown"},
     "desc": "The slot breaks to the sideline at 12 behind a squatting Cover 2 corner while the outside man "
             "runs him off"},
    {"name": "Sideline Outs", "cls": "medium", "two_min": True,
     "routes": {"X": "out", "Z": "out", "SL": "out", "SL2": "out", "TE": "seam", "RB": "checkdown"},
     "desc": "Two-minute drill: everyone breaks to the sideline at 10 yards so the catch stops the clock"},
    {"name": "Back-Shoulder", "cls": "medium", "rz": True,
     "routes": {"X": "back-shoulder", "Z": "back-shoulder", "SL": "spot", "TE": "flat", "SL2": "spot",
                "RB": "checkdown"},
     "desc": "Red zone and short field: the receiver stops under a fade and the ball goes to his back "
             "shoulder, away from a corner who is running with him"},
    {"name": "Divide", "cls": "deep",
     "routes": {"SL": "seam", "TE": "seam", "SL2": "seam", "X": "out", "Z": "out", "RB": "checkdown"},
     "desc": "Two seams split the single deep safety while the outside men run outs: the safety has to pick "
             "one seam"},
    {"name": "Double Post", "cls": "deep",
     "routes": {"X": "post", "SL": "skinny post", "Z": "out", "TE": "drag", "SL2": "post", "RB": "checkdown"},
     "desc": "Two posts at different depths from one side: beats single-high and quarters safeties who jump "
             "the first one"},
    {"name": "Dino", "cls": "deep",
     "routes": {"TE": "dino", "SL": "dino", "X": "curl", "Z": "go", "SL2": "stick", "RB": "flat"},
     "desc": "Stick-nod: the tight end sells the stick route, then breaks up to the corner over a defender "
             "who jumped it"},
    {"name": "Wheel", "cls": "deep",
     "routes": {"SL": "wheel", "X": "post", "Z": "dig", "TE": "drag", "RB": "wheel", "SL2": "seam"},
     "desc": "A slot or back runs to the flat and turns up the sideline while the outside man runs a post "
             "to clear: a man and Cover 3 beater"},
    # Play-action
    {"name": "Drift", "cls": "medium", "pa": True,
     "routes": {"X": "drift", "Z": "go", "TE": "drag", "SL": "drift", "FB": "flat", "TE2": "flat"},
     "desc": "Play-action: the outside receiver drifts in behind linebackers who stepped up for the run"},
    {"name": "PA Over", "cls": "deep", "pa": True,
     "routes": {"Z": "over", "X": "post", "TE": "flat", "SL": "go", "FB": "flat", "TE2": "drag",
                "RB": "block"},
     "desc": "Play-action deep over: the receiver crosses the whole field at 17 yards behind the vacated "
             "linebackers, with a post to hold the safety"},
    # Screens and RPOs
    {"name": "Now Screen", "cls": "screen",
     "routes": {"X": "now", "Z": "now", "SL": "block", "TE": "block", "RB": "block", "SL2": "block"},
     "desc": "The outside receiver turns for an instant throw while the slot blocks his corner: takes the "
             "free yards off a soft cushion"},
    {"name": "Double Screen", "cls": "screen",
     "routes": {"RB": "screen", "Z": "tunnel", "X": "go", "SL": "block", "TE": "block"},
     "desc": "A back screen to one side and a tunnel screen to the other: the quarterback throws to whichever "
             "side the rush and coverage leave open"},
    {"name": "Shovel Option", "cls": "screen",
     "routes": {"TE": "shovel", "RB": "block", "X": "go", "Z": "go", "SL": "bubble", "FB": "shovel"},
     "desc": "The quarterback runs wide and flips the ball underhand to a tight end or H-back coming across "
             "behind the line, inside the end who chased him"},
    {"name": "Now RPO", "cls": "screen", "rpo": True,
     "routes": {"X": "now", "Z": "now", "SL": "block", "TE": "block", "RB": "block"},
     "desc": "Run-pass option: hand off, or throw the now screen when the defense is short outside"},
    {"name": "Out RPO", "cls": "short", "rpo": True,
     "routes": {"SL": "quick out", "X": "go", "Z": "slant", "TE": "block", "RB": "block", "SL2": "quick out"},
     "desc": "Run-pass option: the slot's quick out behind a flat defender who stepped in for the run"},
]
for _p in PASS_PLAYS:
    if "desc" not in _p and _p["name"] in PLAY_DESC:
        _p["desc"] = PLAY_DESC[_p["name"]]


def play_desc(play):
    """A pass play's plain-English description (custom plays may not have one)."""
    return play.get("desc") or PLAY_DESC.get(play.get("name"), "")


# New run schemes (the engine applies their blocking and effects)
RUN_PATHS.update({
    "dart":        [(0, 0), (1, 2), (1.5, 6), (1, 12)],
    "wham":        [(0, 0), (0.3, 2), (0.3, 6), (0, 12)],
    "insert zone": [(0, 0), (1.5, 2), (2.0, 6), (1.5, 12)],
    "qb draw":     [(0, 0), (0, -1), (0, 2), (0.5, 8), (0, 12)],
})
RUN_CONCEPT_INFO.update({
    "dart": "Spread-era gap run: the backside tackle pulls through the hole for the linebacker while the "
            "rest of the line blocks down; one puller instead of power's guard",
    "wham": "Trap with a tight end or fullback: a defensive tackle is left unblocked and gets kicked out "
            "(whammed) by the man coming across; punishes tackles who shoot upfield",
    "insert zone": "Inside zone with a fullback or H-back inserting through the line to block the "
                   "linebacker the line can't reach",
    "qb draw": "The quarterback drops as if to pass, then runs it himself up the middle once the rushers have "
               "gone past him; a third-and-long call for a mobile quarterback",
})

# The new systems' tables
SCHEME_CONCEPTS["Erhardt-Perkins"] = {
    "Stick": 1.8, "Dagger": 1.8, "Pivot": 2.4, "Jerk": 2.4, "Tare": 1.8, "Double Post": 1.8, "Dino": 2.0,
    "Ghost": 1.0, "Smash": 1.6, "Mesh": 1.5, "Divide": 1.5, "Hoss": 1.4, "Stack Rub": 2.0, "Back-Shoulder": 1.5,
    "Y-Option": 1.6, "Spacing": 1.3, "Wheel": 1.5, "Double Screen": 1.4}
SCHEME_CONCEPTS["Veer and Shoot"] = {
    "Four Verticals": 2.4, "Divide": 2.6, "Go": 1.8, "Glance RPO": 2.6, "Now RPO": 2.4, "Bubble RPO": 1.8,
    "Now Screen": 2.2, "Comeback": 1.8, "Post-Dig": 1.8, "Sail": 1.5, "Out RPO": 1.8, "Back-Shoulder": 1.6,
    "Double Post": 1.6, "Hoss": 1.5}
for _scheme, _likes in {
    "Air Raid": {"Sail": 1.4, "Now Screen": 1.4, "Divide": 1.3, "Stack Rub": 1.2},
    "West Coast": {"Pivot": 1.5, "Drift": 1.4, "Double Screen": 1.6, "Stack Rub": 1.3},
    "Pro Style": {"Dino": 1.3, "Bench": 1.3, "PA Over": 1.4, "Fade-Out": 1.2, "Back-Shoulder": 1.3},
    "Air Coryell": {"Double Post": 2.0, "Back-Shoulder": 1.6, "Sideline Outs": 1.4, "Dino": 1.4,
                    "PA Over": 1.6},
    "Run and Shoot": {"Sideline Outs": 1.6, "Bench": 1.6, "Jerk": 1.3, "Divide": 1.4},
    "Spread Option": {"Now RPO": 2.2, "Out RPO": 1.6, "Shovel Option": 1.8, "Now Screen": 1.4},
    "Power Run": {"PA Over": 1.8, "Drift": 1.4, "Fade-Out": 1.2},
    "Zone Run": {"Drift": 1.8, "PA Over": 1.8},
    "Pistol": {"Now RPO": 1.6, "Shovel Option": 1.4, "Drift": 1.5},
    "Wide Zone": {"Drift": 2.2, "PA Over": 2.4, "Now Screen": 1.2},
    "Flexbone": {"Shovel Option": 1.4},
}.items():
    SCHEME_CONCEPTS[_scheme].update(_likes)
SCHEME_CONCEPTS["Erhardt-Perkins"].pop("Ghost")
SCHEME_FORMS["Erhardt-Perkins"] = {"Gun Trips TE": 1.6, "Singleback Bunch": 1.6, "Gun Bunch Right": 1.5,
                                   "Gun Y-Trips": 1.5, "Singleback Ace": 1.3, "Gun Bunch Empty": 1.5,
                                   "Gun Trips Empty": 1.3, "Singleback Tight": 1.2}
SCHEME_FORMS["Veer and Shoot"] = {"Gun Wide": 6.0, "Gun Wide Spread": 4.0, "Gun Doubles": 1.2}
SCHEME_FORMS["Wide Zone"].update({"Singleback Tight": 1.8, "Weak I": 1.2})
SCHEME_FORMS["West Coast"].update({"Singleback Tight": 1.3, "I-Form Twins": 1.2})
SCHEME_FORMS["Power Run"].update({"Weak I": 1.6, "I-Form Twins": 1.3})
SCHEME_FORMS["Pro Style"].update({"Weak I": 1.3, "I-Form Twins": 1.3, "Gun Trips TE": 1.2})
SCHEME_RUNS["Erhardt-Perkins"] = {"duo": 0.4, "power": 0.2, "counter": 0.15, "trap": 0.1, "wham": 0.15,
                                  "insert zone": 0.15, "draw": 0.15}
SCHEME_RUNS["Veer and Shoot"] = {"inside zone": 0.5, "zone read": 0.6, "dart": 0.35, "qb draw": 0.1,
                                 "inverted veer": 0.2, "counter": 0.1, "outside zone": -0.2}
SCHEME_RUNS["Spread Option"].update({"dart": 0.3, "qb draw": 0.12})
SCHEME_RUNS["Pistol"].update({"dart": 0.15, "qb draw": 0.06})
SCHEME_RUNS["Air Raid"].update({"qb draw": 0.06, "dart": 0.1})
SCHEME_RUNS["Power Run"].update({"wham": 0.2, "insert zone": 0.1})
SCHEME_RUNS["Zone Run"].update({"insert zone": 0.3, "wham": 0.1})
SCHEME_RUNS["Wide Zone"].update({"insert zone": 0.15, "wham": 0.1})
SCHEME_RUNS["Pro Style"].update({"insert zone": 0.15, "wham": 0.1})
SCHEME_RUNS["Wing-T"].update({"wham": 0.2})

# ── Pre-snap motion ───────────────────────────────────────────────────────────
# Kinds of motion: who usually goes in motion, how often each kind goes with runs
# and passes, and the motion man's track (relative to his alignment, x toward the ball).
MOTIONS = {
    "jet":    {"run": 1.0, "pass": 0.55, "slots": ("SL", "Z", "X", "SL2"),
               "path": [(0, 0), (-6, -0.8), (-14, -1.0)],
               "desc": "A receiver sprints across the formation at full speed just before the snap: "
                       "he can take a jet sweep, or the fake holds the backside defenders"},
    "orbit":  {"run": 0.45, "pass": 0.65, "slots": ("SL", "Z", "SL2", "X"),
               "path": [(0, 0), (-5, -2.5), (-9, -4.5), (-4, -5.5)],
               "desc": "A receiver loops behind the quarterback: a decoy for misdirection, or the man "
                       "for a screen back to the other side"},
    "across": {"run": 0.8, "pass": 1.0, "slots": ("TE", "TE2", "SL", "Z", "FB"),
               "path": [(0, 0), (-5, -0.6), (-10, -0.6)],
               "desc": "A tight end or receiver walks across the formation, moving the strength and "
                       "showing whether a defender follows him (man) or the defense shifts (zone)"},
    "shift":  {"run": 0.6, "pass": 0.6, "slots": ("TE", "SL", "Z", "RB", "X"),
               "path": [(0, 0), (-3, 0.0)],
               "desc": "Two or more players reset before the snap: the defense has to re-align and "
                       "check its calls, and a slow-reading linebacker gets caught out of place"},
}
# How much each system leans on each kind (default 1.0)
SCHEME_MOTION = {
    "Wide Zone": {"jet": 1.8, "orbit": 1.4, "across": 1.2},
    "Zone Run": {"jet": 1.4, "across": 1.2},
    "Wing-T": {"jet": 2.6, "shift": 0.6},
    "Flexbone": {"orbit": 2.4, "jet": 0.8, "shift": 0.3},
    "West Coast": {"across": 1.4, "shift": 1.3},
    "Pro Style": {"shift": 1.7, "across": 1.2},
    "Run and Shoot": {"across": 1.6, "shift": 0.5, "orbit": 0.6},
    "Air Raid": {"shift": 0.4, "across": 1.3},
    "Spread Option": {"jet": 1.3, "orbit": 1.2},
    "Pistol": {"jet": 1.3, "across": 1.1},
    "Power Run": {"shift": 1.4, "across": 1.3, "jet": 0.7},
    "Air Coryell": {"shift": 1.2},
    "Erhardt-Perkins": {"shift": 1.8, "across": 1.4, "orbit": 0.8},
    "Veer and Shoot": {"jet": 0.6, "orbit": 0.6, "shift": 0.3, "across": 0.6},
}


def motion_share(tendency):
    """Share of snaps (outside a hurry-up) with pre-snap motion for a 0-1 motion tendency."""
    return min(0.95, 0.34 + 0.66 * tendency)


def choose_motion(scheme, run, form=None, slots=(), rng=random):
    """The kind of pre-snap motion and the slot that moves (None if nobody can)."""
    allowed = FORMATIONS.get(form, {}).get("motion")
    likes = SCHEME_MOTION.get(scheme, {})
    kinds, weights = [], []
    for k, m in MOTIONS.items():
        if allowed is not None and k not in allowed:
            continue
        if not any(s in slots for s in m["slots"]):
            continue
        kinds.append(k)
        weights.append(m["run" if run else "pass"] * likes.get(k, 1.0))
    if not kinds:
        return None, None
    kind = rng.choices(kinds, weights=weights)[0]
    cand = [s for s in MOTIONS[kind]["slots"] if s in slots]
    slot = cand[0] if rng.random() < 0.7 else rng.choice(cand)
    return kind, slot

# ── Defense ───────────────────────────────────────────────────────────────────
from defense import COVERAGES, FRONTS  # noqa: E402  (the full defensive library lives there)


def pick_coverage(zone, two_high, blitz, rng=random):
    if zone:
        if two_high:
            return rng.choices(["Cover 2", "Cover 4", "Cover 6", "Tampa 2"], weights=[3, 4, 2, 1.5])[0]
        return "Cover 3"
    if blitz and not two_high and rng.random() < 0.35:
        return "Cover 0"
    return "2-Man" if two_high else "Cover 1"


def defense_alignment(front, n_lb, n_cb, n_s, coverage):
    """Pre-snap spots for the defense: [(role, x, y)] with y > 0 = defensive side."""
    out = []
    three = front == "3-4" or FRONTS.get(front, {}).get("three", False)
    dl = {"Under": [(-6.5, 1), (-1, 1), (2.5, 1), (5.5, 1)],
          "Wide 9": [(-9, 1.2), (-2, 1), (2, 1), (9, 1.2)],
          "Bear": [(-5, 1), (-2.5, 1), (0, 1), (2.5, 1)],
          "Goal Line": [(-4.5, 1), (-1.5, 1), (1.5, 1), (4.5, 1)],
          "Tite": [(-3.2, 1), (0, 1), (3.2, 1)]}.get(front)
    if dl is None:
        dl = [(-4.5, 1), (0, 1), (4.5, 1)] if three else [(-5.5, 1), (-2, 1), (2, 1), (5.5, 1)]
    for x, y in dl:
        out.append(("DL", x, y))
    if three:
        out += [("EDGE", -7.5, 1.2), ("EDGE", 7.5, 1.2)]
        n_lb = max(0, n_lb - 2)
    lb_x = {1: [0], 2: [-3, 3], 3: [-4.5, 0, 4.5], 4: [-6, -2, 2, 6]}.get(n_lb, [])
    for x in lb_x:
        out.append(("LB", x, 5))
    cb_x = [-21, 21, 11, -11][:n_cb]
    press = COVERAGES.get(coverage, (False,))[0]
    for x in cb_x:
        out.append(("CB", x, 1.5 if press else 6.5))
    deep = COVERAGES.get(coverage, (False, 2, ""))[1]
    s_spots = {0: [(-8, 7), (8, 7)], 1: [(0, 13), (6, 7)], 2: [(-10, 13), (10, 13)],
               3: [(-12, 13), (12, 13), (0, 15)]}.get(deep, [(-10, 13), (10, 13)])
    for i in range(n_s):
        x, y = s_spots[i] if i < len(s_spots) else (0, 9)
        out.append(("S", x, y))
    return out


# ── Library & selection ───────────────────────────────────────────────────────

_EXTRA_LOADED = False
USER_DIR = os.path.join(HOME, "playbooks")


def load_user_plays():
    """Merge any JSON playbooks found in the playbooks/ folder. Bad files are skipped."""
    global _EXTRA_LOADED
    if _EXTRA_LOADED:
        return []
    _EXTRA_LOADED = True
    loaded = []
    if not os.path.isdir(USER_DIR):
        return loaded
    for fn in sorted(os.listdir(USER_DIR)):
        if not fn.lower().endswith(".json"):
            continue
        try:
            with open(os.path.join(USER_DIR, fn), "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        for name, form in (data.get("formations") or {}).items():
            if isinstance(form, dict) and form.get("pers") in PERSONNEL_SLOTS and "slots" in form:
                form["slots"] = {k: tuple(v) for k, v in form["slots"].items()}
                if "motion" in form:
                    form["motion"] = [k for k in (form.get("motion") or []) if k in MOTIONS]
                FORMATIONS[name] = form
                for table in (RUN_FORMS, PASS_FORMS):
                    table.setdefault(form["pers"], []).append(name)
        for name, r in (data.get("routes") or {}).items():
            if isinstance(r, dict) and r.get("cls") in ("deep", "medium", "short", "screen", "block"):
                r["path"] = [tuple(p) for p in r.get("path", [])]
                ROUTES[name] = r
        for name, c in (data.get("coverages") or {}).items():
            loaded += _load_coverage(name, c)
        for play in data.get("plays") or []:
            if not isinstance(play, dict) or "name" not in play or "routes" not in play:
                continue
            if play.get("cls") not in ("deep", "medium", "short", "screen"):
                continue
            mo = play.get("motion")
            if mo is not None and not (isinstance(mo, dict) and mo.get("kind") in MOTIONS
                                       and isinstance(mo.get("slot"), str)):
                play.pop("motion")
            if all(rt in ROUTES for rt in play["routes"].values()):
                PASS_PLAYS.append(play)
                for scheme, w in (play.get("schemes") or {}).items():
                    SCHEME_CONCEPTS.setdefault(scheme, {})[play["name"]] = float(w)
                loaded.append(play["name"])
    return loaded


def _load_coverage(name, c):
    """A custom coverage: {"man": bool, "deep": 0-3, "desc", "edges": {route: pts}, "disguise": 0-1,
    "weight", "schemes": {system: weight}}. Built-in coverages can't be replaced."""
    import defense as dfn
    if not isinstance(c, dict) or name in dfn.COVERAGES or name in dfn.PRESSURES:
        return []
    try:
        deep = int(c.get("deep", 2))
        edges = {r: max(-6.0, min(6.0, float(v))) for r, v in (c.get("edges") or {}).items() if r in ROUTES}
        disguise = max(0.0, min(1.0, float(c.get("disguise", 0.0))))
        weight = max(0.0, float(c.get("weight", 1.0)))
        schemes = {k: float(v) for k, v in (c.get("schemes") or {}).items()}
    except (TypeError, ValueError, AttributeError):
        return []
    if deep not in (0, 1, 2, 3):
        return []
    dfn.COVERAGES[name] = (bool(c.get("man", False)), deep, str(c.get("desc", "")))
    if edges:
        dfn.COV_EDGE[name] = edges
    if disguise:
        dfn.DISGUISE[name] = disguise
    dfn.EXTRA_COVERAGES[name] = weight
    for scheme, w in schemes.items():
        dfn.SCHEME_CALLS.setdefault(scheme, {})[name] = w
    if name not in dfn.ALL_CALLS:
        dfn.ALL_CALLS.append(name)
    return [name]


GUN_SYSTEMS = ("Air Raid", "Run and Shoot", "Spread Option", "Veer and Shoot")
UNDER_CENTER_SYSTEMS = ("Power Run", "Wing-T", "Pro Style", "Wide Zone")


def choose_formation(pers, run, gun_bias=0.5, rng=random, scheme=None):
    forms = (RUN_FORMS if run else PASS_FORMS).get(pers) or ["Gun Doubles"]
    prefs = SCHEME_FORMS.get(scheme, {})
    weights = []
    for f in forms:
        gun = FORMATIONS[f]["qb"] <= -4
        w = 1.0 + (gun_bias if gun else (1 - gun_bias)) * 1.5
        if f in SIGNATURE_FORMS and scheme not in SIGNATURE_FORMS[f]:
            w *= 0.05                       # only option, Wing-T and Veer and Shoot teams line up like this
        if not gun and scheme in GUN_SYSTEMS:
            w *= 0.15                       # spread systems live in the shotgun
        elif gun and scheme in UNDER_CENTER_SYSTEMS:
            w *= 0.45
        weights.append(w * prefs.get(f, 1.0))
    return rng.choices(forms, weights=weights)[0]


# Situation plays: red-zone calls inside the 20, two-minute calls in a hurry-up (and rarely otherwise)
SIT_WEIGHT = {"rz": (2.5, 0.35), "two_min": (3.0, 0.3)}


def choose_pass_play(scheme, cls, pa=False, trick=False, rng=random, prefs=None, rpo=False, form=None, sit=None):
    if trick:
        return next(p for p in PASS_PLAYS if p.get("trick"))
    if cls == "hail":
        return next(p for p in PASS_PLAYS if p["cls"] == "hail")
    likes = SCHEME_CONCEPTS.get(scheme, {})
    cands = [p for p in PASS_PLAYS if p["cls"] == cls and not p.get("trick")
             and bool(p.get("pa")) == bool(pa) and bool(p.get("rpo")) == bool(rpo)
             and (not p.get("forms") or form is None or form in p["forms"])]
    if rpo and not cands:
        cands = [p for p in PASS_PLAYS if p.get("rpo")]
    if not cands:
        cands = [p for p in PASS_PLAYS if p["cls"] == cls and not p.get("trick")] or PASS_PLAYS[:1]
    prefs = prefs or {}
    weights = [likes.get(p["name"], 1.0) * prefs.get(p["name"], 1.0) for p in cands]
    sit = sit or {}
    for i, p in enumerate(cands):
        for tag, key in (("rz", "rz"), ("two_min", "hurry")):
            if p.get(tag):
                weights[i] *= SIT_WEIGHT[tag][0 if sit.get(key) else 1]
    if sum(weights) <= 0:
        weights = [likes.get(p["name"], 1.0) for p in cands]
    return rng.choices(cands, weights=weights)[0]


def side_of(x):
    return 1 if x >= 0 else -1


def route_points(slot_xy, route_name, flip=1):
    """Absolute field points (x, y) for a route run from an alignment."""
    r = ROUTES.get(route_name)
    if not r or not r["path"]:
        return []
    x0, y0 = slot_xy
    s = side_of(x0) * flip
    return [(x0 + dx * s, y0 + dy) for dx, dy in r["path"]]


def motion_points(slot_xy, kind):
    """Field points for a motion track, and where the man is when the ball is snapped."""
    m = MOTIONS.get(kind)
    if not m:
        return [slot_xy], slot_xy
    x0, y0 = slot_xy
    s = side_of(x0)
    pts = [(x0 + dx * s, y0 + dy) for dx, dy in m["path"]]
    # jet and orbit men are still moving at the snap; across and shift men reset first
    at_snap = pts[min(len(pts) - 1, 1)] if kind in ("jet", "orbit") else pts[-1]
    return pts, at_snap
