"""
Draft class identities: classes differ, the media name them from their board, and history judges them later.

    python -m pytest tests/test_draft_classes.py
"""
import copy
import os
import pickle
import random
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import draft                                # noqa: E402
import draft_classes as dc                  # noqa: E402
import roster_rules as rr                   # noqa: E402
from ratings import ca_from_ovr             # noqa: E402
from worldgen import new_league             # noqa: E402

random.seed(4)
LG = new_league(user_abbr="DAL", seed=4)
LG.pipeline = {g: 0.0 for g in LG.pipeline}


def classes(kind, n=8, v=1.0):
    """[(prospects, what the media wrote)] for n classes of one identity."""
    real, out = dc.roll, []
    dc.roll = lambda lg, rng=random: dc.build(kind, v, rng)
    try:
        for _ in range(n):
            lg = copy.copy(LG)
            lg.news, lg.draft_classes = [], {}
            out.append((draft.generate_class(lg), lg.draft_classes[lg.year + 1]))
    finally:
        dc.roll = real
    return out


def average(cls, pos, cut=84):
    return sum(p.pot >= cut for c, _ in cls for p in c if p.position in pos) / len(cls)


def test_every_identity_lifts_its_own_positions():
    random.seed(11)
    plain = classes("ordinary", v=0.0)
    for kind, d in dc.IDENTITIES.items():
        if d["deep"]:
            pos = tuple(d["deep"])
            assert average(classes(kind), pos) > 1.4 * average(plain, pos), kind


def test_a_weak_class_is_poor_but_has_its_franchise_talents():
    random.seed(12)
    weak, plain = classes("weak"), classes("ordinary", v=0.0)
    assert average(weak, dc.POSITIONS) < 0.75 * average(plain, dc.POSITIONS)
    assert average(weak, dc.POSITIONS, 95) >= 1.5


def test_headline_receivers_are_different_kinds():
    random.seed(13)
    kinds = dc.star_archetypes(LG, "WR", 4)
    assert len(set(kinds)) == 4


def test_averages_are_divided_back_out():
    """Over all identities each position keeps its usual share of prospects and its usual ceilings."""
    random.seed(14)
    tot = sum(d["weight"] for d in dc.IDENTITIES.values())
    n = 400
    for pos in dc.POSITIONS:
        depth = lift = 0.0
        for kind, d in dc.IDENTITIES.items():
            b = [dc.build(kind) for _ in range(n)]
            depth += d["weight"] / tot * sum(x["depth"][pos] for x in b) / n
            lift += d["weight"] / tot * sum(x["lift"][pos] for x in b) / n
        assert abs(depth - 1) < 0.04 and abs(lift) < 0.4, (pos, depth, lift)


def test_the_setting_at_zero_turns_identities_off():
    b = dc.build("ordinary", 0.0)
    assert set(b["depth"].values()) == {1.0} and set(b["lift"].values()) == {0.0}
    assert not b["stars"] and not b["thin"] and b["strength"] == 0 and set(b["elite"].values()) == {1.0}


def test_a_hot_pipeline_brings_its_class_more_often():
    random.seed(15)

    def share(pipe):
        lg = copy.copy(LG)
        lg.pipeline = dict(LG.pipeline, QB=pipe)
        return sum(dc.roll(lg)["kind"] == "qb" for _ in range(1500)) / 1500
    assert share(6.0) > 1.8 * share(-4.0)


def test_the_media_usually_name_a_class_right_but_not_always():
    random.seed(16)
    names = [rec["label"] for _, rec in classes("receiver", 30)]
    assert 0.5 <= names.count("The Receiver Class") / 30
    assert all(rec["blurb"].endswith(".") for _, rec in classes("top_heavy", 3))


def test_a_strong_class_makes_early_picks_worth_more():
    lg = copy.copy(LG)
    abbr, year = next(iter(lg.teams)), lg.year + 1
    val = {}
    for z in (-2.0, 0.0, 2.0):
        lg.draft_classes = {year: {"strength_z": z, "verdict": None}}
        val[z] = rr.pick_value(lg, year, 1, abbr), rr.pick_value(lg, year, 6, abbr), rr.pick_value(lg, year + 1, 1, abbr)
    assert val[-2.0][0] < val[0.0][0] < val[2.0][0] <= 1.121 * val[0.0][0]
    assert val[-2.0][1:] == val[2.0][1:]


def test_a_needed_position_running_dry_is_worth_more():
    lg = copy.copy(LG)
    lg.phase, lg.draft_index = "draft", 0

    class P:
        def __init__(self, pos, rank):
            self.position, self.proj_rank = pos, rank
    lg.draft_class = [P("QB", 1)] + [P("WR", i) for i in range(2, 9)]
    assert dc.run_value(lg, lg.draft_class[0], 1.0) > 0 > dc.run_value(lg, lg.draft_class[1], 1.0)
    assert dc.run_value(lg, lg.draft_class[0], 0.1) == 0


class Man(SimpleNamespace):
    __hash__ = object.__hash__


def judged(levels, label="A Balanced Class"):
    """A class whose players peaked at these levels, five seasons on."""
    lg = copy.copy(LG)
    year = lg.year - 4
    lg.news, lg.teams, lg.retired = [], {}, []
    lg.free_agents = [Man(id=i, name=f"Player {i}", position=pos, ca=60, draft={"year": year},
                          ca_history={year: ca_from_ovr(peak, pos)})
                      for i, (pos, peak) in enumerate(levels)]
    rec = {"label": label, "blurb": "", "verdict": None}
    lg.draft_classes = {year: rec}
    dc.judge(lg)
    return rec, lg


def test_history_remembers_a_legendary_class_and_a_bust():
    rec, lg = judged([("QB", 94)] * 5 + [("WR", 86)] * 6, "The Quarterback Class")
    assert rec["verdict"] == "The Legendary Quarterback Class" and "lived up to its name" in rec["verdict_text"]
    assert any("Legendary Quarterback Class" in str(n) for n in lg.news)
    assert dc.named_after(lg, lg.year - 4) == rec["verdict"]
    before = len(lg.news)
    dc.judge(lg)
    assert len(lg.news) == before               # told once, not every season
    rec, _ = judged([("QB", 85), ("WR", 80)], "The Quarterback Class")
    assert rec["verdict"] == "A Bust Class"
    rec, _ = judged([("S", 70)])
    assert rec["verdict"] == "A Bust Class"


def test_old_saves_name_the_class_already_on_the_board():
    lg = pickle.loads(pickle.dumps(LG))
    del lg.__dict__["draft_classes"], lg.__dict__["class_identity"]
    lg = pickle.loads(pickle.dumps(lg))
    assert dc.current(lg)["label"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
