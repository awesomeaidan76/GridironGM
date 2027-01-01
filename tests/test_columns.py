"""
The column catalogue of the player tables and the user's own column layout.

    python -m pytest tests/test_columns.py     (~10 s)
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tests", "fakeqt"))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import pytest                                                   # noqa: E402
import glossary                                                 # noqa: E402
import season                                                   # noqa: E402
import ui_columns as uc                                         # noqa: E402
import ui_hover                                                 # noqa: E402
import ui_state                                                 # noqa: E402
import worldgen                                                 # noqa: E402
from ui_widgets import DataTable                                # noqa: E402

PRESETS = {"main": ["Name", "Pos", "OVR"]}


@pytest.fixture(scope="module")
def lg():
    random.seed(4)
    league = worldgen.new_league(user_abbr="NOL", seed=4)
    while league.phase != "regular":
        season.advance(league)
    season.advance(league)
    return league


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch, tmp_path):
    monkeypatch.setattr(ui_state, "STATE_FILE", str(tmp_path / "state.json"))
    ui_state.reset()


def shown(value):
    return value["text"] if isinstance(value, dict) else str(value)


def test_every_column_is_explained_and_unique():
    labels = [label for label, _g, _m in uc.COLUMNS]
    assert len(labels) == len(set(labels))
    plain = {"Name", "Team", "College", "Injury", "Season"}
    assert [x for x in labels if x not in plain and not glossary.column_tip(x)] == []


def test_every_column_works_for_every_kind_of_player(lg):
    ctx = uc.Context(lg)
    state = random.getstate()
    for p in list(lg.user_team.roster) + lg.free_agents[:60] + lg.draft_class[:20]:
        for label, _g, _m in uc.COLUMNS:
            uc.make(label, p, ctx)
    assert random.getstate() == state


def test_unsigned_rookies_keep_their_skills_hidden(lg):
    p = lg.draft_class[0]
    assert shown(uc.make("SPD", p, uc.Context(lg))) == "—"
    assert shown(uc.make("SPD", lg.user_team.roster[0], uc.Context(lg))) != "—"


def test_your_own_men_show_their_true_rating(lg):
    ctx, mine = uc.Context(lg), lg.user_team.roster[0]
    other = next(t for t in lg.teams.values() if t is not lg.user_team).roster[0]
    assert ctx.ovr(mine) == mine.ovr
    assert ctx.ovr(other) == other.scouted_ovr(lg.user_team.scouting)


def test_career_counts_this_season_once(lg):
    p = max(lg.user_team.roster, key=lambda x: x.season_stats["gp"])
    before = uc.Context(lg).career(p)["gp"]
    assert before == p.season_stats["gp"] > 0
    p.career[lg.year] = {"team": p.team, "stats": p.season_stats}       # the season is archived
    assert uc.Context(lg).career(p)["gp"] == before
    del p.career[lg.year]


def test_chooser_keeps_order_and_adds_new_columns_last():
    cat = uc.available()
    assert uc.chooser_order(["Name", "OVR", "Pos"], {"Pos", "OVR", "Name", "Age", "SPD"}, cat) == \
        ["Name", "OVR", "Pos", "Age", "SPD"]


def test_column_set_is_remembered_and_reset():
    s = uc.ColumnSet("t", PRESETS)
    s.choose("main", ["Name", "SPD"])
    assert uc.ColumnSet("t", PRESETS).columns("main") == ["Name", "SPD"]
    ui_state.set("colset.t.main", ["Gone", 7])                          # a column that no longer exists
    assert s.columns("main") == PRESETS["main"]
    s.reset("main")
    assert s.chosen("main") is None


def test_sort_follows_its_column_when_columns_change():
    ui_state.set("table.t", [2, 1, "OVR"])
    t = DataTable(["Name", "Age"], stretch=0)
    t.remember("t")
    assert not t._user_sorted                       # that column is not here: wait for it
    t.set_columns(["Name", "OVR"])
    t.set_rows([["A", 70]])
    assert t._user_sorted and t._pending_sort is None


def test_damaged_layout_is_ignored():
    ui_state.set("columns.t", {"order": 3, "hidden": None, "widths": {"Name": "wide", "OVR": 90}})
    t = DataTable(["Name", "OVR"], stretch=0)
    t.remember("t")
    assert t._layout == {"order": [], "hidden": [], "widths": {"OVR": 90}}


class HidingTable(DataTable):
    """The fake Qt does not keep hidden columns, so this does."""

    def __init__(self, *args, **kw):
        self.gone = set()
        super().__init__(*args, **kw)

    def setColumnHidden(self, c, hide):
        (self.gone.add if hide else self.gone.discard)(c)

    def isColumnHidden(self, c):
        return c in self.gone


def test_hiding_never_leaves_an_empty_table():
    t = HidingTable(["Name", "OVR"], stretch=0)
    t.hide_column("OVR")
    assert t.isColumnHidden(1) and not t.isColumnHidden(0)
    t.hide_column("Name")
    assert not t.isColumnHidden(0)
    t.reset_columns()
    assert not t.isColumnHidden(1)


def test_hover_words(lg):
    for p in list(lg.user_team.roster) + lg.free_agents[:40]:
        assert ui_hover.career_words(p)
        assert ui_hover.career_line(p, uc.Context(lg).career(p))
        assert len(ui_hover.best_ratings(p)) >= 3
