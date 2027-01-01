"""What skills read by position (display only), and how different two players of the same overall are."""
import os
import random
import re
import statistics as st
import sys

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HOME)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import position_fit                                                             # noqa: E402
import skill_scale                                                              # noqa: E402
from player import PROFILE_GROUPS, generate_player                              # noqa: E402
from ratings import ATTRIBUTES, OVR_ANCHORS, PHYSICAL_ATTRS, POSITION_WEIGHTS, ca_from_ovr   # noqa: E402


def men(pos, ovr, n=250, seed=5):
    random.seed(seed)
    return [generate_player(pos, 26, ca_from_ovr(ovr, pos)) for _ in range(n)]


def test_order_never_changes_and_99_stays_99():
    for pos, table in skill_scale.SKILL_SCALE.items():
        for attr in table:
            seen = [skill_scale.read(v, attr, pos) for v in range(1, 100)]
            assert seen == sorted(seen), (pos, attr)
            assert seen[-1] == 99 and seen[0] >= 1, (pos, attr)
            raw, reads = table[attr]
            assert skill_scale.read(raw, attr, pos) == reads


def test_the_tables_name_real_positions_and_skills():
    assert set(skill_scale.SKILL_SCALE) == set(PROFILE_GROUPS) == set(OVR_ANCHORS)
    for pos in PROFILE_GROUPS:
        assert set(skill_scale.SKILL_SCALE[pos]) <= set(ATTRIBUTES)
        flat = [a for g in PROFILE_GROUPS[pos] for a in g]
        assert len(flat) == len(set(flat)) and set(flat) <= set(ATTRIBUTES), pos


def test_nothing_in_the_sim_reads_the_scale():
    """A reading may be moved without changing a result, so only screens and the export may use it."""
    allowed = {"skill_scale.py", "player.py", "save_manager.py"}
    for name in [os.path.basename(p) for p in app_paths.code_files()]:
        if not name.endswith(".py") or name.startswith("ui_") or name in allowed:
            continue
        text = open(app_paths.code_file(name), encoding="utf-8").read()
        assert "skill_scale" not in text and not re.search(r"\.skill\(", text), name
    text = open(app_paths.code_file("player.py"), encoding="utf-8").read()
    assert text.count("skill_scale.skill(") == text.count("skill_scale.s") == 1, "only Player.skill reads the scale"


def test_screens_never_show_raw_skills():
    for name in [os.path.basename(p) for p in app_paths.code_files()]:
        if name.startswith("ui_") and name.endswith(".py"):
            text = open(app_paths.code_file(name), encoding="utf-8").read()
            raw = [k for k in re.findall(r"\.attrs(?:\[|\.get\()\"?(\w+)", text) if k != "injury_resistance"]
            raw += re.findall(r"\.a\(['\"](\w+)", text)
            assert not raw, (name, raw)


def test_hands_go_receivers_tight_ends_backs_corners():
    hands = [st.mean(p.skill("catching") for p in men(pos, 80, 150)) for pos in ("WR", "TE", "RB", "CB")]
    assert hands == sorted(hands, reverse=True), hands
    assert hands[0] >= 79 and hands[0] - hands[3] >= 10, hands


def test_an_average_starter_reads_like_one_at_his_job():
    """Tight ends read lower: half their job is blocking, and they block below the linemen."""
    for pos in ("QB", "RB", "WR", "TE", "OT", "IOL", "DT", "EDGE", "LB", "CB", "S"):
        top = sorted(POSITION_WEIGHTS[pos], key=lambda a: -POSITION_WEIGHTS[pos][a])[:6]
        mean = st.mean(p.skill(a) for p in men(pos, 78, 120) for a in top)
        assert (70 if pos == "TE" else 74) <= mean <= 86, (pos, round(mean, 1))


def test_no_set_skills_for_an_overall():
    """Two receivers at 92 may be very different men, and every position has its own kinds."""
    group = men("WR", 92)
    assert all(abs(p.ovr - 92) <= 2 for p in group)
    for attr in ("catching", "short_route_running", "deep_route_running"):
        got = [p.skill(attr) for p in group]
        assert st.pstdev(got) >= 4 and max(got) - min(got) >= 18, (attr, st.pstdev(got))
    slow_craftsmen = [p for p in group if p.skill("speed") <= 91 and p.skill("short_route_running") >= 90]
    burners = [p for p in group if p.skill("speed") >= 96 and p.skill("short_route_running") <= 86]
    assert slow_craftsmen and burners
    edge = men("EDGE", 80)
    rush = [(p.skill("power_move") + p.skill("finesse_move")) / 2 - p.skill("run_stop") for p in edge]
    assert min(rush) <= -9 and max(rush) >= 12, (min(rush), max(rush))
    qbs = men("QB", 84)
    mind = [p.skill("throw_power") - p.skill("decision_making") for p in qbs]
    assert min(mind) <= -15 and max(mind) >= 15, (min(mind), max(mind))


def test_variety_never_moves_the_overall():
    for pos in OVR_ANCHORS:
        for ovr in (66, 77, 90):
            got = [p.ovr for p in men(pos, ovr, 60)]
            assert abs(st.mean(got) - ovr) <= 1.0, (pos, ovr, st.mean(got))


def test_a_position_change_has_no_jump():
    """The day he moves he reads as before; once he knows the job he reads on its scale."""
    random.seed(3)
    p = generate_player("WR", 23, ca_from_ovr(80, "WR"))
    before = skill_scale.skills(p)
    assert position_fit.move(p, "CB") and p.converted_from == "WR"
    assert max(abs(v - before[a]) for a, v in skill_scale.skills(p).items()) <= 1
    p.familiarity["CB"] = position_fit.SETTLED
    assert skill_scale.skills(p) == {a: skill_scale.read(v, a, "CB") for a, v in p.attrs.items()}


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
