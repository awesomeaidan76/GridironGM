"""
The match view draws the men who are really on the field: eleven a side, each once,
nobody on another's spot, nobody lined up past the end line; old saves still draw.
"""
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests", "fakeqt"))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import engine  # noqa: E402
import playbook as pb  # noqa: E402
from ui_live import PlayView, defense_men, match_side, slot_position  # noqa: E402
from worldgen import new_league  # noqa: E402


def diagrams():
    lg = new_league(user_abbr="NOL", seed=4)
    teams = list(lg.teams.values())
    random.seed(9)
    for g in range(4):
        res = engine.simulate_game(teams[2 * g], teams[2 * g + 1], rules=lg.rules, diagrams=True)
        yield from ((d, p[4]) for d, p in zip(res.diagrams, res.plays) if d)


def test_eleven_a_side():
    plays = 0
    for d, _text in diagrams():
        plays += 1
        men = defense_men(d)
        listed = sorted(n for unit in d["dfn"].values() for n, *_rest in unit)
        assert sorted(m[3] for m in men) == listed and len(men) == 11, d["front"]
        assert len({m[1:3] for m in men}) == 11, d["front"]
        assert all(d["los"] + y < 110 for _r, _x, y, _n in men)
        assert len(d["oln"]) == 5 and d["qbn"]
        for slot in pb.FORMATIONS[d["form"]]["slots"]:
            assert slot_position(slot, d) == d["names"][slot][2]
        old = {k: v for k, v in d.items() if k not in ("qbn", "oln", "dfn")}      # a save from before
        old["names"] = {k: v[:2] for k, v in d["names"].items()}
        assert defense_men(old) and slot_position("X", old) == "WR"
    assert plays > 300


def test_drawn_on_the_side_the_text_names():
    seen = wrong = 0
    for d, text in diagrams():
        side = -1 if " left" in text else 1 if " right" in text else 0
        if "(keep)" in text:                     # the quarterback keeps it: away from the back's side
            side = -side
        if not side or d.get("sack"):
            continue
        m = match_side(d, text)
        if d.get("run"):
            x = m["dir"]
        elif d.get("target") in m["names"]:
            slot = m["target"]
            x, y = pb.FORMATIONS[m["form"]]["slots"][slot]
            x = m.get("aim") or x * (-1 if m.get("mirror") else 1)
            route = m["routes"].get(slot)
            if route and route != "block":
                x = PlayView._point_at_depth(None, pb.route_points((x, y), route), m["air"])[0]
        else:
            continue
        seen += 1
        wrong += x * side < -1 or (bool(d.get("run")) and x != side)
    assert seen > 100 and wrong == 0, (wrong, seen)
