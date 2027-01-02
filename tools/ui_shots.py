"""
Screen preview: renders every screen and the main dialogs to PNG files with the real PyQt6
(no display needed), and reports names that are cut off, how long each screen takes to open and any
stray widget that flashed open as its own little window (fails if there is one).

    python tools/ui_shots.py [out_dir] [--size 1440x900] [--theme dark|light] [--weeks 6] [--seed 3]
                             [--only home,roster] [--save league.pkl] [--font 14]

--save keeps the simulated league in that file (and reuses it next time), so before and after
pictures show the same league. Your own settings, saves and table layouts are never touched.
Needs PyQt6 (on a bare Linux box also: libegl1 libgl1 libxkbcommon0 libfontconfig1 libdbus-1-3).
"""
import argparse
import os
import pickle
import random
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

NAME_COLUMNS = ("Name", "Player", "Team", "Play", "Club", "Home", "Away", "Coach", "Head Coach")


def parse_args():
    ap = argparse.ArgumentParser(description="Render every screen to PNG files.")
    ap.add_argument("out", nargs="?", default=os.path.join(tempfile.gettempdir(), "gridiron_shots"))
    ap.add_argument("--size", default="1440x900")
    ap.add_argument("--theme", default="dark", choices=["dark", "light"])
    ap.add_argument("--weeks", type=int, default=6)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--only", default="")
    ap.add_argument("--save", default="")
    ap.add_argument("--font", type=int, default=0)
    return ap.parse_args()


def make_league(args):
    """A league a few weeks into its first season (or the one kept in --save)."""
    import season
    import ui_menu
    if args.save and os.path.exists(args.save):
        with open(args.save, "rb") as f:
            return pickle.load(f)
    random.seed(args.seed)
    dlg = ui_menu.NewGameDialog()
    dlg.generate()
    dlg.table.setCurrentCell(5, 0)
    dlg._show(dlg.table.selected_key())
    dlg._start()
    lg = dlg.league
    while lg.phase != "regular":
        season.advance(lg)
    for _ in range(args.weeks):
        season.advance(lg)
    if args.save:
        with open(args.save, "wb") as f:
            pickle.dump(lg, f)
    return lg


def cut_names(widget):
    """(cut, total): names in visible tables that do not fit their column."""
    from PyQt6.QtGui import QFont, QFontMetrics
    from PyQt6.QtWidgets import QTableWidget
    cut = total = 0
    for table in widget.findChildren(QTableWidget):
        if not table.isVisible():
            continue
        fonts = {}
        for b in (False, True):
            f = QFont(table.font())
            f.setBold(b)
            fonts[b] = QFontMetrics(f)
        for c in range(table.columnCount()):
            head = table.horizontalHeaderItem(c)
            if head is None or table.isColumnHidden(c) or head.text() not in NAME_COLUMNS:
                continue
            for r in range(table.rowCount()):
                item = table.item(r, c)
                if item is not None and item.text():
                    total += 1
                    fm = fonts[item.font().bold()]
                    cut += fm.horizontalAdvance(item.text()) + 10 > table.columnWidth(c)
    return cut, total


def stray_window_watch(app):
    """Count widgets that open as their own little window for a moment (a parentless widget shown,
    e.g. one taken out of a layout with setParent(None) while Qt still owed it a show). On Windows
    these flash on screen as small boxes whenever a screen fills itself."""
    from PyQt6.QtCore import QEvent, QObject, Qt
    from PyQt6.QtWidgets import QDialog, QMainWindow, QMenu, QWidget

    class Watch(QObject):
        def __init__(self):
            super().__init__()
            self.seen = []

        def eventFilter(self, obj, event):
            if event.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow() \
                    and not isinstance(obj, (QMainWindow, QDialog, QMenu)) \
                    and obj.windowType() not in (Qt.WindowType.Popup, Qt.WindowType.ToolTip) \
                    and type(obj).__name__ != "QTipLabel":
                text = obj.text()[:30] if hasattr(obj, "text") else ""
                self.seen.append(f"{type(obj).__name__} {text!r}".strip())
            return False

    watch = Watch()
    app.installEventFilter(watch)
    return watch


def main():
    args = parse_args()
    width, height = (int(v) for v in args.size.lower().split("x"))
    os.makedirs(args.out, exist_ok=True)
    scratch = tempfile.mkdtemp(prefix="gridiron_shots_")

    import settings as settings_mod
    settings_mod.SETTINGS_FILE = os.path.join(scratch, "settings.json")
    st = settings_mod.settings
    st._data = dict(settings_mod.DEFAULTS)
    st.set("autosave", False)
    st.set("theme", args.theme)
    if args.font:
        st.set("font_size", args.font)
    import ui_state
    ui_state.STATE_FILE = os.path.join(scratch, "ui_state.json")
    ui_state.reset()

    from PyQt6.QtWidgets import QApplication
    import ui_dialogs
    import ui_main
    from ui_live import LiveBoxDialog, LiveGameDialog, has_live_data
    import live_stats
    app = QApplication([])
    app.setStyle("Fusion")
    ui_main.apply_palette(app)
    watch = stray_window_watch(app)
    only = {k for k in args.only.split(",") if k}

    def shoot(widget, name):
        app.processEvents()
        app.processEvents()
        widget.grab().save(os.path.join(args.out, f"{name}.png"))

    def wanted(name):
        return not only or name in only

    lg = make_league(args)
    import save_manager
    import ui_menu
    save_manager.SAVE_DIR = os.path.join(scratch, "saves")
    save_manager.AUTO_DIR = os.path.join(scratch, "saves", "autosaves")
    save_manager.EXPORT_DIR = os.path.join(scratch, "saves", "exports")
    for name in ("welcome", "start", "load"):
        if name == "start":                       # the menu before and after there is a save
            save_manager.save(lg, "My career")
        if wanted(name):
            dlg = ui_menu.LoadDialog() if name == "load" else ui_menu.MainMenu()
            if name != "load":
                dlg.resize(width, height)
            dlg.show()
            shoot(dlg, name)
            dlg.close()
    if wanted("newcareer"):
        state = random.getstate()
        random.seed(args.seed)
        dlg = ui_menu.NewGameDialog(club="NOL")
        dlg.show()
        shoot(dlg, "newcareer")
        dlg.close()
        random.setstate(state)
    win = ui_main.MainWindow(lg)
    win.resize(width, height)
    win.show()
    app.processEvents()
    all_cut = all_names = 0
    overlaps = []
    for key in ui_main.SCREENS:
        if not wanted(key):
            continue
        t0 = time.perf_counter()
        win.goto(key)
        app.processEvents()
        ms = (time.perf_counter() - t0) * 1000
        shoot(win, key)
        cut, total = cut_names(win.screens[key])
        all_cut += cut
        all_names += total
        print(f"{key:10} {ms:5.0f} ms   names cut off {cut}/{total}")
    if wanted("hover"):
        # The card over a name on the Roster and on the draft board, opened by a real tooltip event
        for key in ("roster", "draft"):
            win.goto(key)
            app.processEvents()
            shoot_hover(app, win, win.screens[key].table, 4, os.path.join(args.out, f"hover_{key}.png"))
    if wanted("columns"):
        import ui_columns
        scr = win.screens["roster"]
        win.goto("roster")
        dlg = ui_columns.ColumnChooser(win, scr.colset, scr.view, scr.table.columns)
        dlg.show()
        shoot(dlg, "columns")
        dlg.close()
    if wanted("wire") and lg.phase in ("preseason", "regular"):
        # The waiver wire and the other clubs' practice squads
        win.goto("fa")
        for kind in ("waivers", "ps"):
            win.screens["fa"].show_kind(kind)
            win.screens["fa"].table.selectRow(0)
            shoot(win, f"wire_{kind}")
    if wanted("keep"):
        # Tags and tenders, in a league saved in the re-signing window (--save)
        import tenders
        held = {tenders.status(lg, p): p for p in lg.user_team.roster if p.id in lg.expiring}
        for p in list(held.values()) + [p for p in lg.user_team.roster if tenders.option_open(lg, p)][:1]:
            dlg = ui_dialogs.KeepDialog(win, p)
            dlg.show()
            shoot(dlg, "keep_" + ("option" if tenders.option_open(lg, p) else tenders.status(lg, p)))
            dlg.close()
    if wanted("moves"):
        # Restructure or release, for the biggest deal with years left
        dlg = ui_dialogs.CapMoveDialog(win, max((p for p in lg.user_team.roster if p.contract and p.contract["years"] > 1),
                                                key=lambda p: p.salary))
        dlg.show()
        shoot(dlg, "moves")
        dlg.close()
    if wanted("player"):
        win.goto("roster")
        win.open_player(max(lg.user_team.roster, key=lambda p: p.ovr).id)
        shoot(win, "player")
        win.open_player(max((p for p in lg.user_team.roster if p.position == "QB"), key=lambda p: p.ovr).id)
        shoot(win, "player_qb")
        win.screens["player"].open_tab("_attributes_tab")
        shoot(win, "player_qb_attributes")
    if wanted("college") and lg.draft_class:
        # College careers: the draft board's production view, a prospect's College tab and a veteran's
        win.goto("draft")
        drs = win.screens["draft"]
        drs._set_view("college")
        drs.table.selectRow(0)
        shoot(win, "college_board")
        drs._set_view("board")
        top = min(lg.draft_class, key=lambda p: p.proj_rank)
        for name, p in (("college_prospect", top), ("college_veteran", max(lg.user_team.roster, key=lambda p: p.ovr))):
            win.open_player(p.id)
            t0 = time.perf_counter()
            win.screens["player"].open_tab("_college_tab")
            app.processEvents()
            print(f"{name:16} {(time.perf_counter() - t0) * 1000:5.0f} ms")
            shoot(win, name)
    if wanted("homework") and lg.draft_class:
        # Interviews and medicals (--save a league between the season and the draft), a visit, the College tab, the scouts
        import homework
        win.goto("draft")
        drs = win.screens["draft"]
        drs._set_view("homework")
        homework.staff_visits(lg, lg.user_team)
        lg.visits[lg.user_abbr] = lg.visits[lg.user_abbr][:18]
        drs.refresh()
        row = next((i for i, p in enumerate(lg.draft_class) if homework.visited(lg, lg.user_team, p) and
                    (p.college_trouble or homework.old_scare(p))), 0)
        drs.table.selectRow(row)
        shoot(win, "homework")
        win.open_player(lg.draft_class[row].id)
        win.screens["player"].open_tab("_college_tab")
        shoot(win, "homework_player")
        drs._set_view("board")
    if wanted("depth"):
        # The depth chart's other units and a two-back set
        win.goto("depth")
        dc = win.screens["depth"]
        for unit, name, pic in (("def", None, "depth_defense"), ("def", "Nickel", "depth_nickel"),
                                ("def", "Goal line", "depth_goalline"),
                                ("off", "21", "depth_21"), ("st", None, "depth_st")):
            dc._set_formation(unit, name)
            shoot(win, pic)
        # No two men on the field may cover each other, in any formation
        import formation
        for unit, forms in formation.FORMATIONS.items():
            for name, _what, _men in forms:
                dc._set_formation(unit, name)
                app.processEvents()
                boxes = [s[0].geometry() for s in dc.field.spots]
                if any(a.intersects(b) for i, a in enumerate(boxes) for b in boxes[:i]):
                    overlaps.append(f"{unit} {name}")
        print(f"depth chart formations with overlapping men: {len(overlaps)} {', '.join(overlaps)}")
        dc._set_formation("off")
        dc._show_list(True)
        shoot(win, "depth_list")
        dc._show_list(False)
    if wanted("usage"):
        # The Usage tab for a receiver, a back, a passer and a cover man (the busiest at your club)
        for pos, stat in (("WR", "targets"), ("RB", "rush_att"), ("QB", "pass_att"), ("CB", "tgt_allowed")):
            win.goto("roster")
            men = [p for p in lg.user_team.roster if p.position == pos]
            win.open_player(max(men, key=lambda p: p.season_stats[stat]).id)
            t0 = time.perf_counter()
            win.screens["player"].open_tab("_usage_tab")
            app.processEvents()
            print(f"usage {pos:4} {(time.perf_counter() - t0) * 1000:5.0f} ms")
            shoot(win, f"usage_{pos.lower()}")
    if wanted("staff"):
        win.goto("staff")
        page = win.screens["staff"]
        page.tabs.setCurrentIndex(1)
        app.processEvents()
        page.staff_table.selectRow(0)
        app.processEvents()
        shoot(win, "staff_coaches")
        page.tabs.setCurrentIndex(2)
        shoot(win, "staff_scouting")
        page.tabs.setCurrentIndex(0)
    if wanted("team"):
        win.goto("teams")
        win.open_team(next(a for a in lg.teams if a != lg.user_abbr))
        shoot(win, "team")
        page = win.screens["team"]
        if any(tab == "_room_tab" for tab, _t in page.TABS):
            page.open_tab("_room_tab")
            shoot(win, "team_room")
        page.open_tab("_identity_tab")
        shoot(win, "team_identity")
        page.open_tab("_coach_tab")
        shoot(win, "team_coach")
        win.goto("teams")
        win.screens["teams"].tabs.setCurrentIndex(1)
        shoot(win, "teams_offices")
        win.screens["teams"].tabs.setCurrentIndex(0)
    if wanted("crews"):
        win.goto("teams")
        win.screens["teams"].tabs.setCurrentIndex(2)
        shoot(win, "crews")
        win.screens["teams"].tabs.setCurrentIndex(0)
    if wanted("rivals"):
        # The user's fiercest rival: its history with everyone, and what its GM asks of the user in a trade
        import rivalry
        foe = rivalry.rivals_of(lg, lg.user_abbr)[0][0]
        win.goto("teams")
        win.open_team(foe)
        win.screens["team"].open_tab("_rivals_tab")
        shoot(win, "rivals")
        win.trade_with(foe)
        shoot(win, "rivals_trade")
    if wanted("deal"):
        # A star with plenty of signing bonus left on his deal for one of theirs: the dead money and room it leaves
        import negotiation
        mine = max((p for p in lg.user_team.roster if p.contract), key=lambda p: p.salary)
        mine.contract = negotiation.make(mine.salary, 4, lg.year, bonus=mine.salary, guaranteed=mine.salary * 2)
        foe = next(t for t in lg.teams.values() if t is not lg.user_team)
        theirs = max((p for p in foe.roster if p.contract), key=lambda p: negotiation.bonus_left(p.contract))
        win.trade_with(foe.abbr)
        win.screens["trades"].load_deal(foe.abbr, [mine], [theirs])
        shoot(win, "deal")
    if wanted("history"):
        win.goto("history")
        tabs = win.screens["history"].tabs
        tabs.setCurrentIndex(next((i for i in range(tabs.count()) if tabs.tabText(i) == "Draft Classes"), 0))
        shoot(win, "history_classes")
        tabs.setCurrentIndex(0)
    if wanted("search"):
        win.goto("roster")
        win.search.setText("cha")
        win.sidebar.set_collapsed(True)
        shoot(win, "search")
        win.search.leave()
        win.sidebar.set_collapsed(False)
    if wanted("settings"):
        dlg = ui_dialogs.SettingsDialog(win)
        dlg.show()
        shoot(dlg, "settings")
        dlg.close()
    if wanted("vacation"):
        import season
        import vacation
        dlg = ui_dialogs.VacationDialog(win, "Sim to the end of the regular season")
        dlg.show()
        shoot(dlg, "vacation")
        dlg.close()
        if lg.phase == "regular":
            vacation.begin(lg, staff=True, trades="accept")
            for _ in range(6):
                season.advance(lg)
                vacation.after_step(lg)
            dlg = ui_dialogs.VacationSummaryDialog(win, vacation.end(lg))
            dlg.show()
            shoot(dlg, "vacation_summary")
            dlg.close()
    if wanted("live"):
        res = user_result(lg, has_live_data)
        if res is not None:
            dlg = LiveGameDialog(win, res)
            dlg.show()
            dlg.timer.stop()
            for _ in range(60):
                dlg.step()
            dlg.playview.anim.stop()
            dlg.playview.t = 1.0
            shoot(dlg, "live")
            if live_stats.has_tape(res):
                box = LiveBoxDialog(dlg)
                box.show()
                shoot(box, "live_box")
                box.tabs.setCurrentIndex(1)
                shoot(box, "live_box_team")
                box.close()
            dlg.close()
    print(f"{len(os.listdir(args.out))} pictures in {args.out}; names cut off {all_cut}/{all_names}")
    print(f"stray windows that flashed open: {len(watch.seen)}")
    for name in sorted(set(watch.seen))[:20]:
        print("   ", name)
    return 1 if watch.seen or overlaps else 0


def shoot_hover(app, win, table, row, path):
    from PyQt6.QtCore import QEvent
    from PyQt6.QtGui import QHelpEvent, QPainter
    col = next(c for c, name in enumerate(table.columns) if name in ("Name", "Player"))
    at = table.visualRect(table.model().index(row, col)).center()
    app.sendEvent(table.viewport(), QHelpEvent(QEvent.Type.ToolTip, at, table.viewport().mapToGlobal(at)))
    app.processEvents()
    card = win._hover_card
    pic = win.grab()
    paint = QPainter(pic)
    paint.drawPixmap(win.mapFromGlobal(card.pos()), card.grab())
    paint.end()
    pic.save(path)
    table._end_hover()


def user_result(lg, has_live_data):
    """The user's latest result that can be replayed."""
    found = None
    for v in vars(lg).values():
        rows = list(v.values()) if isinstance(v, dict) else v if isinstance(v, list) else []
        for x in rows:
            for g in (x if isinstance(x, list) else [x]):
                if hasattr(g, "plays") and lg.user_abbr in (getattr(g, "home", ""), getattr(g, "away", "")) \
                        and has_live_data(g):
                    found = g
    return found


if __name__ == "__main__":
    sys.exit(main())
