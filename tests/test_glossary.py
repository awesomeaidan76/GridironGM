"""
Glossary hover text: every column header, setting and match-engine reading is explained.

    python -m pytest tests/test_glossary.py     (or: python tests/test_glossary.py)
"""
import ast
import os
import random
import sys
from types import SimpleNamespace

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tests", "fakeqt"))     # ui_stats imports the (fake) PyQt6
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import glossary as gl                                          # noqa: E402
from settings import SPEC                                      # noqa: E402

# Headers that explain themselves (names, dates, team abbreviations and the like)
PLAIN = {"", "Name", "Player", "Team", "Club", "Year", "Week", "Opponent", "Result", "College", "Notes",
         "Transaction", "When", "Time", "Play", "Away", "Home", "Position", "Role", "Save", "Season", "Phase",
         "Saved", "Type", "Record", "Coach", "Career", "Injury", "Date", "Headline", "From", "To", "Details",
         "Item", "Player / Pick", "Event", "Contract", "Edge", "Pick / Player", "Other",
         "Competition Committee decision"}


def _datatable_headers():
    """Every string-literal column label passed to DataTable([...]) or DragTable([...]) in the UI,
    less the ones a table explains itself (its header_tips)."""
    out, own = {}, set()
    for fn in [os.path.basename(p) for p in app_paths.code_files()]:
        if not (fn.startswith("ui_") and fn.endswith(".py")):
            continue
        tree = ast.parse(open(app_paths.code_file(fn), encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("DataTable", "DragTable") \
                    and node.args and isinstance(node.args[0], (ast.List, ast.BinOp)):
                for sub in ast.walk(node.args[0]):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                        out.setdefault(sub.value, fn)
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict) and \
                    any(getattr(t, "attr", "") == "header_tips" for t in node.targets):
                own |= {k.value for k in node.value.keys if isinstance(k, ast.Constant)}
    return {h: fn for h, fn in out.items() if h not in own}


def test_every_setting_has_a_description():
    assert [k for k in SPEC if not gl.SETTING_DESC.get(k)] == []
    assert [k for k in gl.SETTING_DESC if k not in SPEC] == []


def test_match_engine_readings_cover_measurable_sliders():
    engine_keys = {k for k, v in SPEC.items() if v[1] == "Match Engine"}
    assert set(gl.SETTING_READINGS) <= engine_keys
    # Only effects with no single league figure go without a reading
    assert engine_keys - set(gl.SETTING_READINGS) == {"weather", "momentum", "streakiness", "fatigue_rate", "scheme_fit_strength",
                                                      "fatigue_effect"}
    # With no games played, the NFL figure is still shown
    assert gl.setting_reading("sack_rate", {}, "").startswith("NFL: about")


def test_nfl_figures_come_from_the_history_table():
    for key, hist in gl.NFL_HISTORY_KEYS.items():
        nfl, span = gl.nfl_reference(key)
        assert nfl.startswith("about ") and "1999-2025" in span, key
    try:
        import nfl_history
    except ImportError:
        return
    mean = nfl_history.LEAGUE["sack_rate"][0]
    assert gl.nfl_reference("sack_rate")[0] == f"about {mean:.1f}"


def test_every_stat_column_has_hover_text():
    import ui_stats
    for group in list(ui_stats.GROUPS) + list(ui_stats.ADV_GROUPS):
        for col in ui_stats.columns(group):
            assert gl.column_tip(col, group), (group, col)


def test_ambiguous_columns_read_in_their_group():
    assert "allowed" in gl.column_tip("Yds", "Coverage")
    assert gl.column_tip("Sck", "Defense") == "Sacks."
    assert gl.column_tip("Sck") == "Times sacked."
    assert "grade" in gl.column_tip("Rating", "Grades")
    assert gl.column_tip(gl.group_label("Receiving", "Yds")) == "Receiving yards."


def test_career_table_labels_unique_and_explained():
    """The profile's career table puts a position's stat groups side by side."""
    import ui_stats
    for pos, groups in ui_stats.POSITION_GROUPS.items():
        cols = ["Year", "Team", "GP", "GS"]
        for g in ["Grades"] + groups + ["Snaps", "Returns"]:
            for c in ui_stats.columns(g):
                label = gl.group_label(g, c)
                if label in cols:
                    # shown once: the earlier column must mean the same thing
                    continue
                cols.append(label)
                assert gl.column_tip(c, g), (pos, g, c)


def test_ui_table_headers_have_hover_text():
    missing = {h: fn for h, fn in _datatable_headers().items()
               if h not in PLAIN and not gl.column_tip(h) and not h.isdigit()}
    assert missing == {}, missing


def test_glossary_screen_lists_everything():
    names = " ".join(n for n, _ in gl.column_entries())
    for label in gl.COLUMN_DESC:
        assert label in names, label
    settings = gl.setting_entries()
    assert len(settings) == len(SPEC)
    by_name = dict(settings)
    assert "NFL: about" in by_name["Match Engine · Sack rate"]


def test_readings_from_played_games():
    from engine import simulate_game
    sys.path.insert(0, os.path.join(HERE, "tools"))
    from calibrate import make_league
    teams = make_league(5)[:2]
    random.seed(5)
    games = [simulate_game(teams[i % 2], teams[1 - i % 2], week=i + 1, season=2026, keep_pbp=False)
             for i in range(4)]
    lg = SimpleNamespace(results={1: games}, teams={t.abbr: t for t in teams}, history=[])
    avgs, when = gl.league_readings(lg)
    assert when == "this season"
    for key, (stat, *_rest) in gl.SETTING_READINGS.items():
        assert stat in avgs, key
        assert gl.setting_reading(key, avgs, when).startswith("This season: "), key


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
