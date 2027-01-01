"""
Usage explorer: the play lines agree with the box score, never change a result, and read back into sensible splits.

    python -m pytest tests/test_player_usage.py     (~10 s)
"""
import copy
import os
import random
import sys
from collections import Counter

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import pytest                                                  # noqa: E402

import engine                                                  # noqa: E402
import player_usage as pu                                      # noqa: E402
import season                                                  # noqa: E402
from ratings import POSITIONS                                  # noqa: E402
from worldgen import new_league                                # noqa: E402


@pytest.fixture(scope="module")
def lg():
    random.seed(11)
    lg = new_league(seed=11)
    while lg.phase != "regular":
        season.advance(lg)
    for _ in range(4):
        season.advance(lg)
    return lg


def _players(lg):
    return [p for t in lg.teams.values() for p in t.roster]


def test_lines_match_the_box_score(lg):
    for _wk, res in pu.season_games(lg):
        got = {}
        for ln in res.usage:
            assert len(ln) == len(pu.FIELDS)
            for role in pu.ROLE_NAMES:
                for pid in pu.players_in(role, ln):
                    pu.add(got.setdefault((pid, role), Counter()), role, ln)
        if any("Lateral" in t[4] or "fake" in t[4].lower() for t in res.plays):
            continue                             # last-second laterals and fake-kick passes are not logged
        for pid, line in res.player_stats.items():
            c = got.get((pid, "pass"), Counter())
            assert (c["n"], c["cmp"], c["yds"], c["int"], c["td"]) == \
                (line["dropbacks"], line["pass_cmp"], line["pass_yds"], line["pass_int"], line["pass_td"])
            c = got.get((pid, "recv"), Counter())
            assert (c["n"], c["cmp"], c["yds"], c["td"]) == \
                (line["targets"], line["rec"], line["rec_yds"], line["rec_td"])
            assert got.get((pid, "rush"), Counter())["td"] == line["rush_td"]
            assert got.get((pid, "prush"), Counter())["sk"] == line["sacks"]
            assert got.get((pid, "cover"), Counter())["n"] == line["tgt_allowed"]


def test_a_cancelled_play_leaves_no_stats(lg, monkeypatch):
    """Undo gives back exactly the sheet before the snap, apart from snaps played and the penalty itself."""
    real, seen = engine.GameSim._undo_play_stats, []
    keep = engine.GameSim.KEPT_ON_NO_PLAY
    before = {}

    def sheet(sim):
        lines = {**sim.res.player_stats, **sim.res.team_stats}
        return {k: {a: v for a, v in c.items() if v and a not in keep and not a.startswith("pers|")
                    and a != "gun_snaps"} for k, c in lines.items()}

    snap = engine.GameSim.snap

    def spy_snap(sim):
        before["sheet"] = sheet(sim)
        snap(sim)

    def spy_undo(sim, out):
        real(sim, out)
        now = sheet(sim)
        assert {k: v for k, v in now.items() if v} == {k: v for k, v in before["sheet"].items() if v}
        seen.append(out["kind"])

    monkeypatch.setattr(engine.GameSim, "snap", spy_snap)
    monkeypatch.setattr(engine.GameSim, "_undo_play_stats", spy_undo)
    clubs = list(lg.teams.values())
    random.seed(9)
    for i in range(6):
        engine.simulate_game(*copy.deepcopy(clubs[2 * i:2 * i + 2]))
    assert {"run", "pass"} <= set(seen)


def test_every_line_points_at_its_play(lg):
    _wk, res = pu.season_games(lg)[0]
    word = {"S": "SACKED", "P": "pass", "R": "rush", "X": "scrambles"}
    for ln in res.usage:
        assert res.plays[ln[pu.PBP]][5] == "play"
        if ln[pu.CODE] in word:
            assert word[ln[pu.CODE]] in res.plays[ln[pu.PBP]][4]


def test_logging_never_changes_a_result(lg, monkeypatch):
    clubs = list(lg.teams.values())[:2]
    out = []
    for off in (False, True):
        if off:
            monkeypatch.setattr(engine.GameSim, "_record_usage", lambda *a, **k: None)
        a, b = copy.deepcopy(clubs)              # a game leaves injuries behind
        random.seed(5)
        r = engine.simulate_game(a, b)
        out.append((r.home_score, r.away_score, random.random()))
    assert out[0] == out[1]


def test_splits_add_up_and_film_filters(lg):
    p = max(_players(lg), key=lambda q: q.season_stats["targets"])
    s = pu.plays_for(lg, p)
    lines = s["roles"]["recv"]
    base = pu.baseline(lg, p.position, "recv")
    for dim, _name in pu.dimensions_for("recv"):
        rows = pu.splits("recv", lines, dim, base)
        assert sum(c["n"] for _l, c, _b in rows) == len(lines), dim
        for lab, c, b in rows:
            assert b is not None and b["n"] >= c["n"]
            assert len(pu.matching(lines, dim, lab)) == c["n"]
            assert pu.where(dim, lab)
    assert sum(c["n"] for _g, c, _s in pu.by_game(s, "recv")) == len(lines)


def test_everyone_can_be_read_and_old_saves_open(lg):
    for pos in POSITIONS:
        for p in [q for q in _players(lg) if q.position == pos][:12]:
            s = pu.plays_for(lg, p)
            for role in pu.roles_for(p, s):
                base = pu.baseline(lg, pos, role)
                verdict, text = pu.staff_read(s, role, base, p, p.ovr)
                assert verdict and text
                pu.key_numbers(s, role, base)
    old = engine.GameResult.__new__(engine.GameResult)          # a game saved before the explorer
    assert old.usage == () and not old.usage_snaps


def test_consistency_words():
    assert pu.consistency([70, 70]) is None
    assert pu.consistency([68, 70, 72, 71])[0] == "Very steady"
    assert pu.consistency([0, 5, 160, 10, 140])[0] == "Boom or bust"


def _season(n, epa, slot):
    """n targets worth `epa` each, `slot` of them from the slot."""
    out = []
    for i in range(n):
        ln = [None] * len(pu.FIELDS)
        ln[pu.PBP], ln[pu.CODE], ln[pu.DOWN], ln[pu.TOGO], ln[pu.YL], ln[pu.Q], ln[pu.DIFF] = -1, "P", 1, 10, 40, 1, 0
        ln[pu.PERS], ln[pu.FORM], ln[pu.SLOT] = "11", "Gun Doubles", "SL" if i < slot else "X"
        ln[pu.AIR], ln[pu.YDS], ln[pu.EPA], ln[pu.COMP] = 5, 8, epa(i), True
        out.append((0, tuple(ln)))
    game = {"line": Counter(gp=1), "snaps": Counter(r=n * 5), "team_tgt": n * 5, "tgt_epa": n * 5 * .25,
            "team_runs": 0, "run_epa": 0.0}
    return {"games": [game], "roles": {"recv": out}}


def test_staff_read_tells_misuse_from_poor_play():
    class P:
        position, attrs = "WR", {}
    pool = _season(2000, lambda i: .25 + (1 if i % 2 else -1), 1000)["roles"]["recv"]
    dims = [d for d in pu.DIMENSIONS if "recv" in d[3]]
    base = {"all": pu.totals("recv", pool), "snaps": Counter(r=10000), "games": 100, "league": Counter(n=2000, epa=500),
            "dims": {d[0]: {lab: c for lab, c, _b in pu.splits("recv", pool, d[0])} for d in dims}}
    noise = lambda i: .3 if i % 2 else -.3                      # noqa: E731
    poor = _season(120, lambda i: -.2 + noise(i), 60)
    assert pu.staff_read(poor, "recv", base, P, 84)[0] == "Underperforming"
    assert pu.staff_read(poor, "recv", base, P, 66)[0] == "Overmatched"
    wasted = _season(120, lambda i: (1.3 if i < 20 else .1) + noise(i), 20)      # great in the slot, rarely there
    verdict, text = pu.staff_read(wasted, "recv", base, P, 84)
    assert verdict == "Used in the wrong places" and any("in the slot" in t for t in text)
