"""
Headless UI test: drives every screen, button and dialog through the strict
PyQt6 fake in tests/fakeqt (added to the path automatically; it validates every
call against the real PyQt6 signatures in registry.json). Any PyQt6 API misuse or
Python error fails the run.

    python tools/ui_test.py
"""
import os
import random
import sys
import traceback

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tests", "fakeqt"))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

from PyQt6 import _core, _impls  # noqa: E402  (fake)
from PyQt6.QtWidgets import QApplication, QPushButton  # noqa: E402

import settings as settings_mod  # noqa: E402
settings_mod.SETTINGS_FILE = os.path.join(HERE, "tools", "_test_settings.json")
settings_mod.settings._data = dict(settings_mod.DEFAULTS)     # never the player's own sliders
import ui_main  # noqa: E402

ERRORS = []
ui_main.log_error = lambda text: ERRORS.append(text)

settings_mod.settings.set("autosave", False)
import ui_state  # noqa: E402
ui_state.STATE_FILE = os.path.join(HERE, "tools", "_test_ui_state.json")
ui_state.reset()

app = QApplication([])
ui_main.apply_palette(app)

import save_manager  # noqa: E402
import bidding  # noqa: E402
import ui_dialogs  # noqa: E402
import ui_menu  # noqa: E402
import ui_profile  # noqa: E402
import tempfile  # noqa: E402
_saves = tempfile.mkdtemp(prefix="gridiron_ui_test_")            # never touch the player's own saves
save_manager.SAVE_DIR = _saves
save_manager.AUTO_DIR = os.path.join(_saves, "autosaves")
save_manager.EXPORT_DIR = os.path.join(_saves, "exports")
from ui_main import MainWindow  # noqa: E402

STEPS = []
LIVE = []
LIVE_BOX = []                                          # the box score opened during a match


def step(name):
    STEPS.append(name)
    if _core.STRICT_ERRORS:
        raise AssertionError(f"Strict PyQt errors after '{name}':\n" + "\n".join(_core.STRICT_ERRORS))
    if ERRORS:
        raise AssertionError(f"UI errors after '{name}':\n" + ERRORS[0])


def buttons_in(layout_owner):
    """All QPushButtons reachable through a widget's layouts."""
    out = []

    def walk_layout(lay):
        if lay is None:
            return
        for i in range(lay.count()):
            it = lay.itemAt(i)
            w = it.widget()
            if w is not None:
                walk_widget(w)
            sub = it.layout()
            if sub is not None:
                walk_layout(sub)

    def walk_widget(w):
        if isinstance(w, QPushButton):
            out.append(w)
        walk_layout(w.layout())
        inner = getattr(w, "widget", None)
        if callable(inner) and type(w).__name__ == "QScrollArea":
            iw = w.widget()
            if iw is not None:
                walk_widget(iw)
    walk_widget(layout_owner)
    return out


# ── Dialog hooks ──────────────────────────────────────────────────────────────

DIAG_SEEN = []


def select_key(table, key):
    for r in range(table.rowCount()):
        if table.key_at(r) == key:
            table.selectRow(r)
            return True
    return False


NEGOTIATIONS = []
VACATIONS, SUMMARIES = [], []                          # vacation mode: the start and welcome-back windows
VAC_CHOICE = {"staff": False, "trades": "stop"}
KEPT = []                      # players the Tag or Tender window was opened for
MOVES = []                     # ways to restructure or release offered
MOVE = {"slot": None}          # the position a PositionChangeDialog should move its player to
from ui_depth import DEPTH_SLOTS  # noqa: E402
import position_fit as fit  # noqa: E402
DEPTH_SLOT_DT = DEPTH_SLOTS.index("DT")
DEPTH_SLOT_LB = DEPTH_SLOTS.index("LB")


def on_exec(dlg):
    name = type(dlg).__name__
    if name == "OfferDialog":
        dlg._submit()                      # opening offer (usually below the ask)
        for _ in range(4):
            if dlg.result():
                break
            if dlg.counter:
                dlg._apply_counter()
            dlg._submit()
        NEGOTIATIONS.append((dlg.p.name, dlg.result(), dlg.hint.text()))
        return dlg.result()
    if name == "KeepDialog":
        KEPT.append(dlg.p.name)
        for b in dlg.buttons.values():
            if b.isEnabled():
                b.click()
                break
        return dlg.result()
    if name == "CapMoveDialog":
        MOVES.append(list(dlg.buttons))
        return dlg.reject() or 0
    if name == "PositionChangeDialog":
        for i in range(dlg.combo.count()):
            dlg.combo.setCurrentIndex(i)           # every position's preview
        assert "morale" in dlg.detail.text(), dlg.detail.text()
        if MOVE["slot"]:
            dlg.combo.setCurrentIndex(dlg.combo.findData(MOVE["slot"]))
            dlg._apply()
            return dlg.result()
        return 0
    if name == "LiveGameDialog":
        LIVE.append(dlg)
        for _ in range(5):
            dlg._tick()
        dlg.toggle()
        dlg.toggle()
        dlg._speed_changed(8)
        dlg.next_drive()
        for mode in ("score", "key", "all"):
            dlg._set_show(mode)
            dlg._tick()
        dlg.next_quarter()
        for wdg in (dlg.field, dlg.mom):
            wdg.paintEvent(None)
        diags = [d for d in getattr(dlg.res, "diagrams", []) if d]
        DIAG_SEEN.append(len(diags))
        for dg in diags[:60]:
            dlg.playview.set_play(dg, dlg.home, dlg.away, animate=True)
            for _ in range(12):
                dlg.playview._frame()
                if _ % 4 == 0:
                    dlg.playview.paintEvent(None)
            dlg.playview.t = 1.0
            dlg.playview.paintEvent(None)
        if len(LIVE) % 2:
            dlg.skip()                         # Final: straight to the box score
        else:
            shown = dlg.i
            dlg.open_box()                     # the box score so far, over a match that waits
            if dlg.res.stat_tape:
                assert not dlg.game_over and dlg.i == shown and LIVE_BOX, "the match waits under its box score"
            while not dlg.game_over:           # played to the end: the box score opens by itself
                dlg.step()
        assert dlg.game_over and dlg.show_box, "a finished match goes on to its box score"
        import live_stats
        official = live_stats.final(dlg.res)[dlg.res.home]
        assert dlg.total_lbl[0][1].text() == str(official["rush"] + official["pass"]), "the final totals are official"
        return 1
    if name == "LiveBoxDialog":
        LIVE_BOX.append(dlg)
        return 1
    if name == "JobOffersDialog":
        dlg.table.selectRow(0)
        dlg._take()
        return dlg.result()
    if name == "VacationDialog":
        VACATIONS.append(dlg.trades.count())
        want = VAC_CHOICE["trades"]
        dlg.trades.setCurrentIndex(max(0, dlg.trades.findData(want)))
        dlg.staff.setChecked(VAC_CHOICE["staff"])
        return 1
    if name == "VacationSummaryDialog":
        SUMMARIES.append(dlg)
        if len(SUMMARIES) % 2:
            dlg._restore()
        return 1
    if name == "SettingsDialog":
        for key, spec in dlg.controls.items():
            if spec[0] == "slider":
                spec[1].setValue(spec[1].maximum() // 2)
        dlg._save()
        return 1
    return None


_impls.CONFIG["on_exec"] = on_exec


def exercise_cap_planner(win, tag):
    import capplan
    win.goto("capplan")
    cp = win.screens["capplan"]
    assert cp.summary.rowCount() == 6 and cp.table.rowCount() > 0
    if cp.who.count():
        cp.who.setCurrentIndex(cp.who.count() - 1)
        pid = cp.who.currentData()
        before = capplan.plan(win.lg, win.lg.user_team)["space"]
        cp.years.setValue(4)
        cp._preview()
        after = capplan.plan(win.lg, win.lg.user_team, what_if=cp.what_if)["space"]
        assert pid in cp.what_if and before != after, (before, after)
        assert any("(preview)" in cp.table.item(r, 0).text() for r in range(cp.table.rowCount()))
        cp._clear()
        assert not cp.what_if
        cp._negotiate()
    step(f"cap planner {tag}")


def exercise_customize(win):
    """New name, colors and pictures for a club, refused mistakes, and all the way back."""
    import pickle
    import tempfile
    import ui_art
    import ui_customize as uc
    lg, me = win.lg, win.lg.user_abbr
    real, t = ui_art.FOLDER, lg.teams[me]
    before, rest = (t.city, t.name, tuple(t.colors)), len(pickle.dumps(lg.schedule))
    is_picture, ui_art.is_picture = ui_art.is_picture, lambda path: path.endswith(".png")   # no picture reader here
    logo = os.path.join(ui_art.ICON_DIR, "gridiron.png")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ui_art.FOLDER = os.path.join(tmp, "graphics")
            ui_art.reload()
            d = uc.CustomizeDialog(win, lg)
            assert d.abbr == me
            d._named("name", " Night <b> Owls ")
            d._typed(0, "#12345")                      # not a color yet
            d._typed(0, "#123456")
            d._typed(1, "ffcc00")
            d._use("logos", me, "notes.txt")           # not a picture: ignored
            d._use("logos", me, logo)
            d._use("game", "logo", logo)
            d.field.paintEvent(None)
            d.menu_pic.paintEvent(None)
            assert t.name == before[1], "changed before saving"
            d._save()
            assert (t.city, t.name, t.colors) == (before[0], "Night b Owls", ("#123456", "#ffcc00"))
            assert ui_art.own("logos", me) and ui_art.own("game", "logo")
            other = next(a for a in lg.teams if a != me)
            twice = {other: {"city": "Here", "name": "night b owls", "colors": ("#000000", "#ffffff")}}
            assert "both called" in uc.problem(lg, twice)
            assert "needs a" in uc.problem(lg, {me: {"city": "", "name": "X", "colors": t.colors}})
            d = uc.CustomizeDialog(win, lg)
            d._reset()
            d._save()
            assert (t.city, t.name, t.colors) == uc.ORIGINAL[me] and not ui_art.own("logos", me)
            assert len(os.listdir(os.path.join(ui_art.FOLDER, "replaced"))) == 1      # kept, not deleted
            uc.CustomizeDialog(win)._save()            # as opened from the main menu, with no career
            win.open_customize()
    finally:
        ui_art.FOLDER, ui_art.is_picture = real, is_picture
        ui_art.reload()
    t.city, t.name, t.colors = before
    assert len(pickle.dumps(lg.schedule)) == rest
    step("customize")


def exercise_graphics(win):
    """Your own pictures: the folder is made with instructions, new files are found, broken ones ignored."""
    import tempfile
    import ui_art
    real = ui_art.FOLDER
    with tempfile.TemporaryDirectory() as tmp:
        ui_art.FOLDER = os.path.join(tmp, "graphics")
        win.open_graphics()
        assert os.path.exists(os.path.join(ui_art.FOLDER, "READ ME.txt"))
        for kind, name in (("logos", "nol.png"), ("players", "Someone Else.jpg"), ("coaches", "notes.txt")):
            open(os.path.join(ui_art.FOLDER, kind, name), "w").close()
        win.reload_graphics()
        assert ui_art.own("logos", "NOL") and not ui_art.own("coaches", "notes"), ui_art._files
    ui_art.FOLDER = real
    ui_art.reload()
    step("own pictures")


def exercise_search(win):
    """Type in the search box, move through the results and open one of each kind."""
    lg, box = win.lg, win.search
    star = max(lg.team_list()[4].roster, key=lambda p: p.reputation)
    for text, kind, lands in ((star.name, "player", "player"), (lg.team_list()[9].full_name, "club", "team"),
                              ("cap plan", "screen", "capplan"), (lg.team_list()[9].coach.name, "coach", "team"),
                              ("development speed", "glossary", "glossary")):
        win.goto("home")
        box.setText(text)
        assert box.hits, text
        n = next(i for i, h in enumerate(box.hits) if h["kind"] == kind)
        box.step(-1)
        box.step(1)
        assert box.row == 0
        box.step(n)
        box.pick()
        assert win.current == lands, (text, win.current)
        assert not box.text() and box.index is None
    win.screens["glossary"].search.setText("")
    box.setText("zzzz")
    assert not box.hits
    box.pick()                                   # nothing to open
    box.leave()
    win.sidebar.toggle()
    assert win.sidebar.collapsed
    for g, (b, _badge) in win.sidebar.heads.items():
        b.click()
    win.sidebar.toggle()
    win.goto("home")
    step("search and sidebar")


INBOX_KINDS = set()


def exercise_inbox(win, tag):
    """Open the inbox and press every kind of button once."""
    import inbox
    from ui_screens_club import run_inbox_action
    win.goto("inbox")
    done = set()
    for _ in range(30):
        todo = [(it, a) for it in inbox.action_items(win.lg) for a, _ in it["actions"]
                if (it["kind"], a) not in done]
        if not todo:
            break
        it, a = todo[0]
        done.add((it["kind"], a))
        INBOX_KINDS.add(it["kind"])
        run_inbox_action(win, it, a)
        win.goto("inbox")
    win.goto("home")
    step(f"inbox {tag}: {sorted(k for k, _ in done)}")


def main():
    random.seed(3)
    # Start + new game dialogs
    mm = ui_menu.MainMenu()
    assert not mm.careers and mm.data is None
    dlg = ui_dialogs.SettingsDialog(mm)
    dlg._save()
    mm._start_with("NOL")
    assert (mm.choice, mm.club) == ("new", "NOL")
    step("main menu, no saves yet")
    ng = ui_menu.NewGameDialog(club="NOL")
    assert ng.selected == "NOL"
    ng.generate()
    ng.table.setCurrentCell(5, 0)
    abbr = ng.table.selected_key()
    ng._show(abbr)
    assert not hasattr(ng, "difficulty")                             # no difficulty choice: one fixed game
    ng._start()
    lg = ng.league
    assert lg.user_abbr == abbr, (lg.user_abbr, abbr)
    step("new game dialog")

    win = MainWindow(lg)
    assert "cpu_intelligence" not in settings_mod.SPEC and "cpu_intelligence" not in lg.custom_settings
    assert "gm_can_be_fired" not in settings_mod.SPEC                 # the owner can always fire you
    step("main window")
    for key in ("roster", "stats", "players"):
        win.goto(key)
    win.go_back()
    assert win.current == "stats", win.current
    win.go_back()
    assert win.current == "roster", win.current
    win.go_forward()
    assert win.current == "stats", win.current
    win.goto("home")
    assert not win.fwd_btn.isEnabled()
    win.go_forward()
    assert win.current == "home"
    step("back and forward")

    def visit_all(tag):
        for key in ui_main.SCREENS:
            win.goto(key)
            step(f"{tag}: goto {key}")

    visit_all("preseason")

    # Interactions on club screens
    scr = win.screens["roster"]
    for f, _ in __import__("ui_screens_club").POS_GROUP_FILTERS:
        scr._set_filter(f)
    for v in __import__("ui_screens_club").ROSTER_VIEWS:
        scr._set_view(v)
        scr._set_filter("QB")
        scr._set_filter("ALL")
    scr._set_view("overview")
    step("roster filters")
    dc = win.screens["depth"]
    dc.slots.setCurrentIndex(DEPTH_SLOT_DT)
    dc.rot_combo.setCurrentIndex(4)
    assert lg.user_team.rotation.get("DL") == "heavy", lg.user_team.rotation
    dc.rot_combo.setCurrentIndex(0)
    assert "DL" not in lg.user_team.rotation, lg.user_team.rotation       # back to the head coach's style
    dc.rot_combo.setCurrentIndex(4)
    dc.slots.setCurrentIndex(DEPTH_SLOT_LB)
    dc.rot_combo.setCurrentIndex(2)
    dc.inj_combo.setCurrentIndex(2)
    assert lg.user_team.injury_policy == "protect"
    dc.inj_combo.setCurrentIndex(0)
    assert lg.user_team.injury_policy is None
    for i in range(dc.slots.count()):
        dc.slots.setCurrentIndex(i)
        if dc.order.rowCount() > 1:
            dc.order.selectRow(1)
            dc._move(-1)
            dc.order.selectRow(0)
            dc._move(1)
            dc.order.selectRow(1)
            dc._to_top()
            dc._reset()
    # Every formation, and a click on every man in it
    for unit, forms in __import__("formation").FORMATIONS.items():
        for name, _what, men in forms:
            dc._set_formation(unit, name)
            assert (dc.unit, dc.form) == (unit, name), (dc.unit, dc.form)
            assert len({s[0].pid for s in dc.field.spots}) == len(men) or unit == "st", name
            for spot in [s[0] for s in dc.field.spots]:
                dc._pick_spot(spot.slot, spot.pid)
                assert dc._slot() == spot.slot and (dc.unit, dc.form) == (unit, name)
    dc.field.paintEvent(None)
    # The strip under the field: a click on a card compares him, the arrows turn the page, the whole list opens
    dc._set_formation("off", "11")
    dc._open_slot("WR")
    dc._page(1)
    dc._pick_card(dc.rows_info[1]["p"].id)
    assert dc.order.selected_key() == dc.rows_info[1]["p"].id
    dc.cards.itemAt(0).widget().paintEvent(None)
    dc._toggle_list()
    assert dc.list_open
    dc._toggle_list()
    assert not dc.list_open
    # A man dropped on a spot takes it: the backup swaps with the starter, a receiver joins the tight ends
    dc._set_formation("off", "11")
    spot = next(s[0] for s in dc.field.spots if s[0].label == "RT")
    spot.paintEvent(None)
    third = lg.user_team.depth("OT")[2]
    dc._put_on_field("OT", spot.pid, third.id)
    now = {s[0].label: s[0].pid for s in dc.field.spots}
    assert now["RT"] == third.id and lg.user_team.depth("OT")[2].id == spot.pid, now
    dc._reset()
    spot = next(s[0] for s in dc.field.spots if s[0].label == "TE")
    wr5 = lg.user_team.depth("WR")[4]
    dc._put_on_field("TE", spot.pid, wr5.id)
    assert {s[0].label: s[0].pid for s in dc.field.spots}["TE"] == wr5.id
    dc._reset()
    step("depth chart")
    # Anyone at any slot: the Everyone list, adding a receiver at running back, locks, auto sort
    user = lg.user_team
    dc.slots.setCurrentIndex(DEPTH_SLOTS.index("RB"))
    dc.everyone.setChecked(True)
    n_listed = len(dc._listed_ids)
    assert dc.order.rowCount() > n_listed, "Everyone should list the whole roster"
    wr = max((p for p in user.roster if p.position == "WR" and not p.ps), key=lambda p: p.ca)
    row = next(r for r in range(dc.order.rowCount()) if dc.order.key_at(r) == wr.id)
    dc.order.selectRow(row)
    dc._show_fit()
    dc._add_remove()
    assert wr.id in dc._listed_ids, "receiver should now be on the RB list"
    dc.order.selectRow(dc._listed_ids.index(wr.id))
    dc._show_fit()
    assert "formula" in dc.fit_note.text(), dc.fit_note.text()
    dc._to_top()
    assert user.depth("RB")[0] is wr
    dc._toggle_lock()
    assert wr.id in user.depth_locks["RB"]
    dc.keep_sorted.setChecked(True)
    assert user.depth_auto and user.depth("RB")[0] is wr, "a locked player keeps his place"
    dc.order.selectRow(len(dc._listed_ids) - 1)
    dc._move(-1)
    dc._drop(dc.order.rowCount() - 1, 1)
    dc.keep_sorted.setChecked(False)
    dc._auto()
    dc._auto_all()
    assert user.depth("RB")[0] is wr, "auto sort keeps locked players"
    dc.order.selectRow(dc._listed_ids.index(wr.id))
    dc._toggle_lock()
    dc._lineup()
    assert "Warnings" in dc.lineup_text.text() or wr.position == "RB"
    for i in range(dc.slots.count()):
        dc.slots.setCurrentIndex(i)
    dc.tabs.setCurrentIndex(1)
    assert dc.matrix.rowCount() > 40
    dc._matrix_pick(0, 3 + __import__("ratings").POSITIONS.index("S"))
    dc._matrix_pick(1, 0)
    assert dc.tabs.currentIndex() == 0
    dc.everyone.setChecked(False)
    # Leave the receiver at running back for the season so the engine and learning paths run
    dc.slots.setCurrentIndex(DEPTH_SLOTS.index("RB"))
    ids = [wr.id] + [i for i in user.depth_overrides.get("RB", []) if i != wr.id]
    user.depth_overrides["RB"] = ids
    OOP_PLAYER = (wr, fit.familiarity(wr, "RB"))
    step("depth chart: anyone at any slot")
    # Permanent position change: a corner to safety from the right-click menu, then his profile
    cb = max((p for p in user.roster if p.position == "CB" and not p.ps), key=lambda p: p.ca)
    dc.slots.setCurrentIndex(DEPTH_SLOTS.index("S"))
    dc.everyone.setChecked(True)

    def menu_for(p):
        row = next(r for r in range(dc.order.rowCount()) if dc.order.key_at(r) == p.id)
        return dict(a for a in dc.order.context_actions(row) if a[0])
    acts = menu_for(cb)
    assert "Open profile" in acts and "Train S as his second position" in acts, list(acts)
    acts["Train S as his second position"]()
    assert cb.train_pos == "S"
    acts = menu_for(cb)
    assert "Stop training S" in acts, list(acts)
    MOVE["slot"] = "S"
    acts["Move to S permanently…"]()
    MOVE["slot"] = None
    assert cb.position == "S" and cb.converted_from == "CB" and cb.train_pos is None, cb
    assert cb.position_history and cb.position_history[-1][1:] == ("CB", "S")
    assert fit.familiarity(cb, "S") < 100 and fit.familiarity(cb, "CB") == 100
    assert any(n[2] == "Position Change" and cb.name in n[3] for n in lg.news[-3:]), lg.news[-3:]
    assert cb.id not in user.depth_overrides.get("CB", [])
    assert cb in user.full_depth("S")
    assert "Converted from CB" in fit.conversion_status(cb)
    dc.order.selectRow(next(r for r in range(dc.order.rowCount()) if dc.order.key_at(r) == cb.id))
    dc._show_fit()
    assert "converted from CB" in dc.fit_note.text(), dc.fit_note.text()
    win.goto("depth")
    win.open_player(cb.id)
    pdlg = win.screens["player"]
    pdlg.open_tab("_positions_tab")
    pdlg.train_combo.setCurrentIndex(pdlg.train_combo.findData("LB"))
    assert cb.train_pos == "LB"
    pdlg.train_combo.setCurrentIndex(0)
    assert cb.train_pos is None
    pdlg._change_position("CB")                  # the dialog opens; nothing is moved
    assert cb.position == "S"
    win.go_back()
    assert win.current == "depth", win.current
    dc.everyone.setChecked(False)
    CONVERTED = (cb, fit.familiarity(cb, "S"))
    step(f"position change: CB to S ({cb.ovr} OVR, pot {cb.pot})")
    # Package slots: the auto nickel list skips the starting corners; a backup safety as the
    # nickel back and a backup receiver in the slot
    user.depth_overrides.pop("NCB", None)
    starting_cbs = {p.id for p in user.depth("CB")[:2]}
    assert user.depth("NCB")[0].id not in starting_cbs, "auto NCB list should add the next corner"
    nb = next(p for p in user.depth("S")[2:] if not p.converted_from)      # not the corner just moved there
    slot_wr = user.depth("WR")[3]
    dc.slots.setCurrentIndex(DEPTH_SLOTS.index("NCB"))
    assert dc.slots.currentText() == "Nickel and Dime Backs"
    assert "Package" in dc.fit_note.text() or "nickel" in dc.fit_note.text(), dc.fit_note.text()
    dc.everyone.setChecked(True)
    row = next(r for r in range(dc.order.rowCount()) if dc.order.key_at(r) == nb.id)
    dc.order.selectRow(row)
    dc._add_remove()
    dc._to_top(nb.id)
    assert user.depth("NCB")[0] is nb
    dc.order.selectRow(0)
    dc._show_fit()
    assert "rates" in dc.fit_note.text() and "CB" in dc.fit_note.text(), dc.fit_note.text()
    acts = menu_for(nb)
    assert "Move to CB permanently…" in acts and "Train CB as his second position" in acts, list(acts)
    lo, hi = nb.pot_range_at("NCB", user.scouting)
    assert nb.ovr_at("NCB") <= lo <= hi <= 99, (nb.ovr_at("NCB"), lo, hi)
    from ui_widgets import pot_text
    assert pot_text(nb, user.scouting).isdigit()          # potential is one number, never a range
    dc.everyone.setChecked(False)
    dc.slots.setCurrentIndex(DEPTH_SLOTS.index("SLOT"))
    dc._to_top(slot_wr.id)
    assert user.depth("SLOT")[0] is slot_wr
    dc._lineup()
    assert "Packages" in dc.lineup_text.text() and nb.name in dc.lineup_text.text()
    dc.slots.setCurrentIndex(DEPTH_SLOTS.index("3DRB"))
    dc._auto()
    PACKAGE = (nb, fit.familiarity(nb, "CB"), slot_wr)
    step(f"package slots: S {nb.name} at NCB ({nb.ovr_at('NCB')}), WR {slot_wr.name} in the slot")
    # Game Day: the head coach's inactives, then the user's own list with an emergency quarterback
    dc.show_game_day()
    assert dc.gd_table.rowCount() == len([p for p in user.roster if not p.ps and not p.ir]), dc.gd_table.rowCount()
    assert user.inactive_plan is None and "dressed" in dc.gd_summary.text(), dc.gd_summary.text()
    keep = {nb.id, slot_wr.id, wr.id, CONVERTED[0].id}
    sit = next(p for p in user.depth("LB")[3:] if p.id not in keep and p.position == "LB")
    dc._gd_toggle(sit.id)
    assert user.inactive_plan is not None and sit.id in user.inactive_plan["ids"]
    assert dc.gd_mode.currentData() == "mine"
    dc._gd_toggle(sit.id)
    assert sit.id not in user.inactive_plan["ids"]
    dc._gd_toggle(sit.id)
    qbs = [p for p in user.depth("QB") if p.position == "QB"]
    if len(qbs) >= 3:
        before = user.inactive_plan["eqb"]
        dc._gd_eqb(qbs[2].id)
        assert user.inactive_plan["eqb"] == (None if before == qbs[2].id else qbs[2].id)
        dc._gd_eqb(qbs[2].id)
        assert user.inactive_plan["eqb"] == (qbs[2].id if before == qbs[2].id else None)
        dc._gd_eqb(qbs[2].id) if user.inactive_plan["eqb"] is None else None
        assert dc.gd_summary.text().endswith("emergency QB"), dc.gd_summary.text()
    dc._gd_coach()
    assert user.inactive_plan is None and dc.gd_mode.currentIndex() == 0
    dc._gd_toggle(sit.id)
    dc.gd_mode.setCurrentIndex(0)
    assert user.inactive_plan is None
    dc.gd_mode.setCurrentIndex(1)
    dc._gd_toggle(sit.id)
    GAMEDAY = sit
    step(f"game day: {dc.gd_summary.text()}, sitting LB {sit.name}")
    tac = win.screens["tactics"]
    for key, (s, _) in tac.sliders.items():
        s.setValue(80)
    tac._reset()
    tac.sliders["pass_run"][0].setValue(65)
    tac.refresh()
    tac.pb_table.selectRow(0)
    tac._set_pref(2.0)
    tac.pb_table.selectRow(1)
    tac._set_pref(0.0)
    tac.pb_table.selectRow(1)
    tac._set_pref(1.0)
    for i in range(4):
        tac.pb_kind.setCurrentIndex(i)
        assert tac.pb_table.rowCount() > 3, i
        tac.pb_table.selectRow(2)
        tac._pb_selected()
        tac._set_pref(2.0 if i != 2 else 0.0)
    assert any(k.startswith("run:") for k in tac.user.play_prefs) and any(k.startswith("def:") for k in tac.user.play_prefs)
    assert any(k.startswith("st:") for k in tac.user.play_prefs)
    tac.pb_kind.setCurrentIndex(0)
    step("tactics")
    win.goto("locker")
    room = win.screens["locker"].view
    caps = list(lg.user_team.captains or [])
    room.table.selectRow(room.table.rowCount() - 1)
    room._selected()
    room._toggle_captain()
    assert lg.user_team.user_captains and lg.user_team.captains != caps
    room._coach_choose()
    assert not lg.user_team.user_captains and len(lg.user_team.captains) >= 4
    step("locker room captains")
    staff = win.screens["staff"]
    win.goto("staff")
    staff.pool.selectRow(0)
    staff._hire()
    staff.staff_table.selectRow(2)
    staff._staff_selected()
    if staff.avail_table.rowCount():
        staff.avail_table.selectRow(0)
        staff._hire_staff()
    staff.scout_table.selectRow(0)
    staff.region.setCurrentIndex(3)
    staff._assign_region()
    staff.scout_pool.selectRow(0)
    staff._hire_scout()
    staff.scout_table.selectRow(0)
    staff._fire_scout()
    for i in range(staff.tabs.count()):
        staff.tabs.setCurrentIndex(i)
    staff.conf_bar.paintEvent(None)
    step("staff hire")
    # Draft board during the season: scouting focus
    win.goto("draft")
    drs = win.screens["draft"]
    for r in range(3):
        drs.table.selectRow(r)
        drs._focus()
    for view in ("combine", "homework", "college", "board"):
        drs._set_view(view)
        drs.table.selectRow(0)
    step("scouting focus")
    fin = win.screens["finances"]
    win.goto("finances")
    fin._set_filter("expiring")
    fin._set_filter("all")
    fin.table.selectRow(0)
    fin._extend()
    fin._release()
    assert MOVES and "release:now" in MOVES[-1], MOVES
    step("finances")
    win.goto("money")
    assert win.screens["money"].clubs.rowCount() == 32
    step("league money")
    exercise_cap_planner(win, "preseason")

    # Profiles & team dialogs
    some = [lg.user_team.roster[0], lg.free_agents[0], lg.team_list()[3].roster[2]] + lg.draft_class[:1]
    for p in some:
        win.goto("players")
        win.open_player(p.id)
        page = win.screens["player"]
        for tab, _title in page.TABS:
            page.open_tab(tab)
        page.open_tab("_attributes_tab")
        page.every_attribute = True
        page.refresh()
        for b in buttons_in(page):
            if b.text() in ("Release",) or b.objectName() == "bandtab":
                continue
            b.click()
        step(f"player page {p.position}")
    page = win.screens["player"]
    for pos in ui_profile.POSITIONS:                        # the overview at every position, then without a season
        win.open_player(next(p for p in lg.all_players() if p.position == pos).id)
        page.open_tab("_overview_tab")
    win.open_player(lg.free_agents[0].id)
    step("player overview, every position")
    exercise_graphics(win)
    exercise_customize(win)
    win.goto("teams")
    win.open_team(lg.team_list()[7].abbr)
    assert win.current == "team" and win.here.text().endswith(lg.team_list()[7].full_name), win.here.text()
    for tab, _title in win.screens["team"].TABS:
        win.screens["team"].open_tab(tab)
    guest = lg.team_list()[7].roster[0]
    win.open_player(guest.id)
    assert (win.crumb.text(), win._parent()) == ("Teams", "teams"), win.crumb.text()
    win.go_back()
    assert win.current == "team" and win.screens["team"].key == lg.team_list()[7].abbr
    win.go_forward()
    assert win.current == "player" and win.screens["player"].p is guest
    win._up()
    assert win.current == "teams"
    win.open_team(lg.user_abbr)
    assert win.current == "roster"
    step("club page, path, back and forward between pages")
    exercise_search(win)
    html = ui_profile.front_office_html(lg, next(t for t in lg.team_list() if t.abbr != lg.user_abbr))
    assert "General Manager" in html and "Plan:" in html, html
    step("front office views")
    sdlg = ui_dialogs.SettingsDialog(win)
    on_exec(sdlg)
    assert "kicker" in sdlg.tips["fg_accuracy"], sdlg.tips["fg_accuracy"]
    step("settings dialog")

    # Free agent signing during preseason
    win.goto("fa")
    fa_scr = win.screens["fa"]
    fa_scr.table.selectRow(0)
    fa_scr._offer()
    step("fa offer")

    # Play a few weeks with Continue
    for _ in range(3):
        win.continue_clicked()
        step(f"continue {lg.week_label}")
    visit_all("week3")
    cb, cfam0 = CONVERTED
    if cb.team == lg.user_abbr and cb.converted_from:
        assert fit.familiarity(cb, "S") > cfam0, (cfam0, fit.familiarity(cb, "S"))
        step(f"learning S after the move: {cfam0:.0f} -> {fit.familiarity(cb, 'S'):.0f}")
    nb, nfam0, slot_wr = PACKAGE
    hurt = any(h[0] == lg.year for q in (nb, slot_wr) for h in q.injury_history) or nb.injury or slot_wr.injury
    if nb.team == lg.user_abbr and slot_wr.team == lg.user_abbr and not hurt:
        games = max(1, max(p.season_stats.get("gp", 0) for p in user.roster))

        def share(p, unit):
            # share of the team's snaps in the games he played (an injury can cost him a game or two)
            per_game = max(q.season_stats[unit] for q in user.roster) / games
            return p.season_stats[unit] / max(1, p.season_stats.get("gp", 0)) / max(1.0, per_game)
        nb_share, wr_share = share(nb, "def_snaps"), share(slot_wr, "off_snaps")
        assert fit.familiarity(nb, "CB") > nfam0, (nfam0, fit.familiarity(nb, "CB"))
        assert nb_share > 0.2 and wr_share > 0.2, (nb_share, wr_share, [p.name for p in user.depth("SLOT")[:3]])
        step(f"packages on the field: nickel back {nb_share:.0%} of snaps (CB {nfam0:.0f} -> "
             f"{fit.familiarity(nb, 'CB'):.0f}), slot receiver {wr_share:.0%}")
    sit = GAMEDAY
    mine = [g for g in lg.all_results() if lg.user_abbr in (g.home, g.away) and g.season == lg.year]
    if sit.team == lg.user_abbr and mine:
        for g in mine:
            assert sit.id in [i for i, _n, _p in g.inactives[lg.user_abbr]], "the user's inactive should sit"
            assert sit.id not in g.player_stats and sit.id not in g.starters, "an inactive player took the field"
        assert any("inactives" in n[3].lower() for n in lg.news), "the user's inactives go in the news"
        step(f"game day: {sit.name} inactive for {len(mine)} games, never on the field")
    user.inactive_plan = None
    wr, fam0 = OOP_PLAYER
    if wr.team == lg.user_abbr and lg.week >= 1:
        assert fit.familiarity(wr, "RB") > fam0, (fam0, fit.familiarity(wr, "RB"))
        step(f"learning RB: {fam0:.0f} -> {fit.familiarity(wr, 'RB'):.0f}, "
             f"{wr.season_stats['rush_att']} carries")
    win.goto("game")
    gc = win.screens["game"]
    for i in range(min(3, gc.picker.count())):
        gc.picker.setCurrentIndex(i)
    gc.only_mine.setChecked(False)
    win.watch_game(gc.games[0])
    win.watch_act.setChecked(False)
    win.watch_act.setChecked(True)
    old = gc.games[0].diagrams                 # a CPU game or an old save has no play diagrams
    gc.games[0].diagrams = []
    win.watch_game(gc.games[0])
    gc.games[0].diagrams = old
    step("game center")
    assert len(LIVE) >= 3, len(LIVE)
    gp = win.screens["gameplan"]
    win.goto("gameplan")
    for key, box in gp.plan_controls.items():
        box.setCurrentIndex(box.count() - 1)
    assert lg.user_team.def_gameplan and len(lg.user_team.def_gameplan) == len(gp.plan_controls)
    for i in range(2):
        gp.rep_kind.setCurrentIndex(i)
        assert gp.rep_table.rowCount() > 0, i
    for key, box in gp.plan_controls.items():
        box.setCurrentIndex(0)
    assert not lg.user_team.def_gameplan
    step("game plan")
    # Pre-snap motion and the newer calls show up in the play-calling reports
    mine = lg.team_results(user.abbr)
    mo_n = sum(g.team_stats[user.abbr].get("motion_snaps", 0) for g in mine)
    pl_n = sum(g.team_stats[user.abbr].get("plays", 0) for g in mine)
    calls = {k.split("|")[1] for g in mine for k in g.team_stats[user.abbr] if isinstance(k, str) and "|" in k}
    assert 0.2 < mo_n / max(1, pl_n) < 0.97 and "No motion" in calls and \
        any(c.startswith("Motion: ") for c in calls), (mo_n, pl_n)
    newer = {"Palms", "Cover 7", "Cover 8", "Cover 9", "Cover 2 Invert", "duo", "split zone", "Hoss",
             "Spider 2 Y Banana", "Scissors"}
    seen = {k.split("|")[1] for g in lg.all_results() for ab in (g.home, g.away)
            for k in g.team_stats[ab] if isinstance(k, str) and k.count("|") == 2} & newer
    assert len(seen) >= 6, seen
    step(f"motion on {mo_n / max(1, pl_n):.0%} of our snaps; newer calls seen: {len(seen)}/{len(newer)}")
    st = win.screens["stats"]
    win.goto("stats")
    from ui_screens_league import STAT_TABS
    for g, _ in STAT_TABS:
        st._set_group(g)
        if g in ("AdvPass", "AdvRush", "AdvRec", "PassRush", "TeamAdv", "Grades", "Blocking", "QBDecisions"):
            assert st.table.rowCount() > 0, g
    st._set_group("Passing")
    tips = {st.table.horizontalHeaderItem(c).text(): st.table.horizontalHeaderItem(c).toolTip()
            for c in range(st.table.columnCount())}
    assert "Passer rating" in tips.get("Rate", ""), tips
    st.qualified.setChecked(False)
    st.team.setCurrentIndex(2)
    st.pos.setCurrentIndex(1)
    st.playoffs.setChecked(True)
    st.playoffs.setChecked(False)
    step("stats screen")
    win.goto("standings")
    for m in ("division", "conference", "league"):
        win.screens["standings"]._set_mode(m)
    step("standings")
    win.goto("players")
    pl = win.screens["players"]
    pl.name.setText("a")
    pl.pos.setCurrentIndex(3)
    pl.team.setCurrentIndex(1)
    pl.min_ca.setValue(60)
    from ui_screens_league import PLAYER_VIEWS
    for view in PLAYER_VIEWS:
        pl._set_view(view)
        assert pl.table.rowCount() and pl.table.columnCount() == len(PLAYER_VIEWS[view]), view
    pl.table.selectRow(1)
    man = pl.card.p
    assert man is not None and man.id == pl.table.selected_key(), "the card follows the table"
    pl.refresh()
    assert pl.card.p is man, "the same man stays selected when the table is refilled"
    for _ in range(2):
        pl.card.short_btn.click()
    step("players")
    win.goto("schedule")
    sch = win.screens["schedule"]
    for i in range(sch.week.count()):
        sch.week.setCurrentIndex(i)
    step("schedule")
    win.goto("news")
    for c in ("all", "Injury", "Trade", "mine"):
        win.screens["news"]._set_cat(c)
    step("news")

    # Trades
    win.goto("trades")
    tr = win.screens["trades"]
    tr.partner.setCurrentIndex(4)
    tr.mine.selectRow(5)
    tr._add(tr.mine, tr.give)
    tr.theirs.selectRow(30)
    tr._add(tr.theirs, tr.get)
    tr._evaluate()
    tr._propose()
    tr._remove()
    step("trades")

    # Roster rules: injured reserve, practice squad, picks in trades
    import roster_rules as rr
    settings_mod.settings.set("practice_squad_size", 16)
    win.goto("roster")
    rs = win.screens["roster"]
    for f in ("PS", "IRL", "ALL"):
        rs._set_filter(f)
    team = lg.user_team
    victim = next(p for p in team.roster if not p.ps and not p.ir and p.position == "WR")
    victim.injury = {"name": "Test sprain", "weeks": 6}
    rs.refresh()
    assert select_key(rs.table, victim.id)
    rs._toggle_ir()
    assert victim.ir, "IR placement failed"
    young = next(p for p in team.roster if p.years_pro <= 2 and not p.ps and not p.ir and p.ovr < 72)
    assert select_key(rs.table, young.id)
    rs._toggle_ps()
    assert young.ps, "move to practice squad failed"
    rs.refresh()
    assert select_key(rs.table, young.id)
    rs._toggle_ps()
    assert not young.ps, "promotion failed"
    step("ir and practice squad")
    # Waivers and other clubs' practice squads: a claim, taking it back, a signing, and a rival who wants one of ours
    if lg.phase == "regular":
        import waivers
        import free_agency as fa_mod
        other = next(t for t in lg.teams.values() if t is not team and t.abbr != waivers._next_opponent(lg, team.abbr))
        cut = next(p for p in other.roster if p.years_pro <= 2 and not p.ps and not p.ir and p.contract)
        fa_mod.release(lg, other, cut)
        assert cut.waived
        win.open_player(cut.id)
        win.screens["player"]._wire()
        fs = win.screens["fa"]
        assert fs.kind == "waivers" and fs.table.selected_key() == cut.id
        fs._offer()
        assert waivers.claim_of(lg, cut), "claim not placed"
        fs.refresh()
        assert select_key(fs.table, cut.id)
        fs._offer()
        assert not waivers.claim_of(lg, cut), "claim not withdrawn"
        man = next(p for p in rr.practice_squad(other) if not p.waived)
        fs.show_kind("ps", man.id)
        fs._offer()
        assert not man.ps, "neither signed nor kept"
        mine = next((p for p in rr.practice_squad(team) if not p.waived), None)
        if mine is not None:
            lg.ps_bids = [{"pid": mine.id, "from": other.abbr}]
            win.goto("inbox")
            win.goto("home")
            import inbox
            item = next(i for i in inbox.action_items(lg) if i["kind"] == "raid")
            inbox.act(lg, item, "ps_let")
            assert not lg.ps_bids
        fs.show_kind("free")
        step("waivers and practice squads")
    win.goto("trades")
    tr.partner.setCurrentIndex(6)
    tr._clear()
    pick_keys = [tr.mine.key_at(r) for r in range(tr.mine.rowCount()) if isinstance(tr.mine.key_at(r), str)]
    assert pick_keys, "no tradable picks listed"
    select_key(tr.mine, pick_keys[0])
    tr._add(tr.mine, tr.give)
    their = [tr.theirs.key_at(r) for r in range(tr.theirs.rowCount()) if not isinstance(tr.theirs.key_at(r), str)]
    select_key(tr.theirs, their[-1])
    tr._add(tr.theirs, tr.get)
    tr._evaluate()
    tr._propose()
    tr.mine.on_activate(pick_keys[0])
    step("pick trade")
    import market
    for _ in range(40):
        if market.maybe_offer_user(lg, chance=1.0):
            break
    tr.refresh()
    if getattr(lg, "trade_offers", []):
        tr.offers.setCurrentRow(0)
        tr._accept_offer()
    for _ in range(40):
        if market.maybe_offer_user(lg, chance=1.0):
            break
    tr.refresh()
    tr.offers.setCurrentRow(0)
    tr._decline_offer()
    step("trade offers")

    # Trading block: put a starter on the block, ask every club, haggle, accept
    win.goto("block")
    blk = win.screens["block"]
    star = max((p for p in team.roster if not p.ps and not p.ir and not p.is_injured
                and p.position not in ("QB", "K", "P")), key=lambda p: p.ovr)
    assert select_key(blk.mine, star.id)
    blk._add()
    assert star.id in lg.trade_block, lg.trade_block
    pk = next(blk.mine.key_at(r) for r in range(blk.mine.rowCount()) if isinstance(blk.mine.key_at(r), str))
    assert select_key(blk.mine, pk)
    blk._add()
    blk.block.setCurrentRow(1)
    blk._remove()
    assert len(lg.trade_block) == 1, lg.trade_block
    for kind in ("players", "picks", "any"):
        blk._set_kind(kind)
        blk._ask()
        assert blk.offers_table.rowCount() > 0, kind
    blk.offers_table.selectRow(0)
    blk._open_in_trades()
    assert tr.give.count() == 1 and tr.get.count() >= 1
    tr._make_it_work()
    win.goto("block")
    blk._ask()
    blk.offers_table.selectRow(0)
    blk._accept()
    assert star.team != team.abbr, "block trade failed"
    assert not lg.trade_block
    step("trading block")
    win.goto("trades")
    rich = max(lg.team_list()[12].roster, key=lambda p: p.ovr)
    tr.preload(rich)
    tr._make_it_work()
    if tr.give.count():
        assert tr._evaluate(), "make it work suggestion was not accepted"
    step(f"make it work ({tr.give.count()} added)")
    for _ in range(40):
        if market.maybe_offer_user(lg, chance=1.0):
            break
    offered = {r for o in lg.trade_offers for r in o["get"]}
    hurt = next(p for p in team.roster if not p.ps and not p.ir and p.position == "CB"
                and p.id not in offered)
    hurt.injury = {"name": "Test fracture", "weeks": 8}
    exercise_inbox(win, "in season")
    win.goto("glossary")
    gl = win.screens["glossary"]
    gl.search.setText("cover")
    gl.search.setText("")
    step("glossary")
    other = lg.team_list()[10].roster[0]
    win.trade_for(other)
    step("trade_for")

    # Sim to the deadline (stops on injuries / offers), then the rest with the staff in charge
    win.sim("deadline")
    step(f"sim to deadline: {lg.week_label}")
    assert VACATIONS and not SUMMARIES, "a sim without the staff asks first and has no summary"
    VAC_CHOICE.update(staff=True, trades="accept")
    settings_mod.settings.set("sim_stop_injury", False)
    settings_mod.settings.set("sim_stop_offer", False)
    # Sim rest of the regular season and playoffs
    win.sim("regular")
    step("sim regular")
    sdlg = ui_dialogs.SettingsDialog(win)
    assert sdlg.readings_when == "this season" and "field goals made" in sdlg.tips["fg_accuracy"], \
        sdlg.tips["fg_accuracy"]
    step("settings readings")
    visit_all("end regular")
    win.sim("playoffs")
    step("sim playoffs")
    assert lg.phase == "season_end", lg.phase
    visit_all("season_end")
    win.goto("history")
    hs = win.screens["history"]
    for i in range(hs.metric.count()):
        hs.metric.setCurrentIndex(i)
    hs.metric2.setCurrentIndex(3)
    hs.chart.paintEvent(None)
    for i in range(hs.rec_cat.count()):
        hs.rec_cat.setCurrentIndex(i)
    for kind in range(hs.rec_kind.count()):
        hs.rec_kind.setCurrentIndex(kind)
        for i in range(hs.rec_cat.count()):
            hs.rec_cat.setCurrentIndex(i)
        assert hs.rec_table.rowCount() > 0, kind
    assert lg.weekly_awards and any(getattr(p, "potw", 0) for p in lg.all_players())
    hs.rec_kind.setCurrentIndex(1)
    step("history")

    # Offseason: re-sign window
    win.continue_clicked()
    assert lg.phase == "resign", lg.phase
    exercise_inbox(win, "resign")
    win.goto("finances")
    fin._set_filter("expiring")
    if fin.table.rowCount():
        fin.table.selectRow(0)
        fin._extend()
    fin._set_filter("expiring")
    if fin.table.rowCount():
        fin.table.selectRow(0)
        fin._tag()
        assert KEPT, "the Tag or Tender window never opened"
    step("resign")
    exercise_cap_planner(win, "resign")
    win.continue_clicked()
    assert lg.phase == "free_agency", lg.phase
    assert lg.bids, "no CPU club has an offer in"
    win.goto("fa")
    fa_scr._set_filter("WR")
    fa_scr.table.selectRow(0)
    fa_scr._offer()
    # A contested offer waits for the end of the round, shows on the screens and can be raised or taken back
    p = max((q for q in lg.free_agents if bidding.rivals(lg, q)), key=lambda q: q.ca)
    win.goto("home")
    fa_scr._set_filter("ALL")
    lg.bids[p.id].append(dict(bidding.best_rival(lg, p)[0], club=lg.user_abbr, apy=1_000_000, top=1_000_000, called=0))
    win.goto("fa")
    exercise_inbox(win, "free_agency")
    p = max((q for q in lg.free_agents if bidding.rivals(lg, q) and not bidding.user_offer(lg, q)), key=lambda q: q.ca)
    lg.bids[p.id].append(dict(bidding.best_rival(lg, p)[0], club=lg.user_abbr, apy=1_000_000, top=1_000_000))
    win.goto("fa")
    fa_scr.refresh()
    fa_scr.table.selectRow(next(r for r in range(fa_scr.table.rowCount()) if fa_scr.table.key_at(r) == p.id))
    fa_scr._withdraw()
    assert bidding.user_offer(lg, p) is None, "the offer was not taken back"
    fa_scr._wave()
    assert lg.market_log and fa_scr.signed.rowCount(), "nobody signed in the first round"
    step("free agency")
    win.continue_clicked()
    assert lg.phase == "draft", lg.phase
    exercise_inbox(win, "draft")
    win.goto("draft")
    dr = win.screens["draft"]
    dr._sim()
    assert dr.card.p is None, "nobody is up for drafting until he is clicked"
    dr.table.selectRow(0)
    assert dr.pick_btn.text() == f"Draft {dr.card.p.name}"
    dr._pick()
    dr._sim()
    dr._auto()
    dr._set_filter("QB")
    step("draft")
    win.continue_clicked()
    assert lg.phase == "preseason", lg.phase
    visit_all("preseason2")
    exercise_inbox(win, "preseason")
    win.continue_clicked()
    assert lg.phase == "regular" and lg.week == 0, (lg.phase, lg.week)
    step("new season")
    moves = [n for n in lg.news if n[2] == "Position Change" and n[4] != lg.user_abbr]
    assert moves, "no CPU position changes in the offseason"
    step(f"CPU position changes: {len(moves)}")

    # Getting fired and taking a new job
    import staff as staff_mod
    old_abbr = lg.user_abbr
    lg.gm["fired"] = True
    lg.gm["offers"] = staff_mod.job_offers(lg)
    win._handle_firing()
    assert lg.user_abbr != old_abbr and not lg.gm["fired"], "job change failed"
    visit_all("new job")
    step("fired and rehired")

    # Auto-sim a full season
    n = len(SUMMARIES)
    win.sim("season")
    step("sim season")
    assert len(SUMMARIES) == n + 1 and n >= 2, "each sim with the staff in charge ends with a summary"
    assert lg.vacation is None and not lg.user_team.vacation, "the club is handed back after a sim"
    visit_all("after auto season")

    # Theme + save/load
    win.toggle_theme()
    visit_all("light theme")
    win.toggle_theme()
    # Table sort and filter chips are remembered for the next window / session
    win.goto("roster")
    from PyQt6.QtCore import Qt
    hdr = win.screens["roster"].table.horizontalHeader()
    hdr.setSortIndicator(3, Qt.SortOrder.DescendingOrder)
    hdr.sortIndicatorChanged.emit(3, Qt.SortOrder.DescendingOrder)     # what a header click does
    win.goto("news")
    lay = win.screens["news"].outer
    chips = next(lay.itemAt(i).widget() for i in range(lay.count()) if hasattr(lay.itemAt(i).widget(), "pick"))
    chips.pick("Positions")
    assert win.screens["news"].cat == "Positions"
    chips.pick("Trade")
    assert win.screens["news"].cat == "Trade"
    path = save_manager.save(lg, "ui test")
    lg2 = save_manager.load(path)
    win2 = MainWindow(lg2)
    assert win2.screens["news"].cat == "Trade", win2.screens["news"].cat
    win2.goto("roster")
    rt = win2.screens["roster"].table
    assert rt._user_sorted and rt._pending_sort is None, (rt._user_sorted, rt._pending_sort)
    step("table and filter memory")
    for key in ui_main.SCREENS:
        win2.goto(key)
    # The main menu shows that save, opens it on the page asked for, and forgets it once deleted
    mm = ui_menu.MainMenu()
    assert mm.data["club"]["abbr"] == lg.user_abbr and mm.data["headlines"], mm.data
    os.remove(path + ".json")                                        # a save from before the menu showed news
    mm = ui_menu.MainMenu()
    if mm.data is None:
        mm._read()
    assert mm.data["club"]["name"] == lg.user_team.full_name and os.path.exists(path + ".json")
    for h in (640, 800, 1000):
        mm.resize(1200, h)
        mm._build()
    mm.apply_theme()
    mm._open("news")
    assert (mm.choice, mm.path, mm.screen) == ("continue", path, "news")
    ld = ui_menu.LoadDialog()
    assert ld.table.rowCount() == 1 and ld.load_btn.isEnabled()
    ld._load_key(ld.table.key_at(0))
    assert ld.path == path
    import main as main_mod
    real, main_mod.choose_league = main_mod.choose_league, lambda: (save_manager.load(path), "stats")
    win2.main_menu()                                                 # Game -> Main Menu, then another career
    assert MainWindow._open[-1] is not win2 and MainWindow._open[-1].current == "stats"
    main_mod.choose_league = lambda: (None, None)
    MainWindow._open[-1].main_menu()                                 # ... or quit from there
    main_mod.choose_league = real
    step("main menu, load and back")
    save_manager.delete(path)
    assert not os.path.exists(path + ".json")
    if os.path.exists(ui_state.STATE_FILE):
        os.remove(ui_state.STATE_FILE)
    step("save/load")
    # Dynamic kickoff is a committee rule: kicks land in the landing zone and most are returned
    from engine import simulate_game
    import committee
    from eras import season_averages
    random.seed(5)
    games = []
    for _ in range(6):
        h, a = random.sample(list(lg2.teams.values()), 2)
        games.append(simulate_game(h, a, keep_pbp=True, rules={"dynamic_kickoff": 2}))
    av = season_averages(games)
    assert av["ko_return_pct"] > 50, av["ko_return_pct"]
    assert committee.effects({"dynamic_kickoff": 2})["touchback"] == 35
    assert committee.effects({})["touchback"] == 25
    assert any("landing zone" in ln[4] for g in games for ln in g.plays)
    for t in lg2.teams.values():
        for p in t.roster:
            p.injury = None
    step("dynamic kickoff")
    # Game plans: both staffs scout from film and game-plan, at the one fixed level
    import gameday
    h, a = list(lg2.teams.values())[:2]
    g = simulate_game(h, a, keep_pbp=True, user_abbr=h.abbr,
                      scouting={t.abbr: lg2.team_results(t.abbr) for t in (h, a)})
    assert set(g.off_notes) == {h.abbr, a.abbr} and "read" in g.gameplans[a.abbr]
    import front_office
    assert gameday.NEUTRAL["sharp"] == 0.0 and front_office.fx() is gameday.NEUTRAL
    for t in (h, a):
        for p in t.roster:
            p.injury = None
    step("game plans")
    # Front office: a star costs far more than a handful of depth players; priorities are explained
    import front_office as fo
    import trades
    from ratings import POSITION_DISPLAY_GROUPS
    from ui_profile import front_office_html
    cpu = [t for t in lg2.teams.values() if t.abbr != lg2.user_abbr]
    star_club, star = max(((t, p) for t in cpu for p in t.roster), key=lambda tp: trades.trade_value(tp[1], lg2, None))
    depth = sorted([p for p in lg2.user_team.roster if p.position not in ("QB", "K", "P") and p.ovr <= 79],
                   key=lambda p: -p.ovr)[:3]
    vin, vout = trades.package_values(lg2, star_club, depth, [star])
    assert vin < vout * 1.1, (star.name, vin, vout)
    assert trades.talent_value(90, "EDGE") > 2.5 * trades.talent_value(78, "EDGE")
    assert fo.seen_pa(lg2, star_club, star) == star.pa
    t = next((t for t in cpu if fo.focus_of(t)), None)
    if t is not None:
        assert fo.FOCUS_EFFECTS[fo.focus_of(t)[0]] in front_office_html(lg2, t)
    assert all(fo.training_choice(lg2, star_club, p) in [None] + list(POSITION_DISPLAY_GROUPS[p.position])
               for p in star_club.roster[:12])
    step("front office valuation")
    assert any(DIAG_SEEN), "no play diagrams were drawn"
    assert {"offer", "ir", "expiring", "draft"} <= INBOX_KINDS, INBOX_KINDS
    print("negotiations:", [(n, r) for n, r, _ in NEGOTIATIONS][:8])
    assert any(r for _, r, _ in NEGOTIATIONS), NEGOTIATIONS
    print(f"UI test passed: {len(STEPS)} steps, league now {lg.year} {lg.week_label}, "
          f"{len(lg.history)} seasons in history")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        print("LAST STEP:", STEPS[-1] if STEPS else None)
        sys.exit(1)
