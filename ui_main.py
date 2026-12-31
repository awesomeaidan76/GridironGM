"""
ui_main.py — the main window: top bar, moving between pages (with history),
background simulation and autosave.
"""
import os
import traceback

from PyQt6.QtCore import Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFontDatabase, QKeySequence, QPalette, QShortcut
from PyQt6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QInputDialog, QLabel,
                             QMainWindow, QMenu, QMessageBox, QPushButton, QStackedWidget,
                             QToolButton, QVBoxLayout, QWidget)

import free_agency as fa
import look
import save_manager
import search
import season as season_mod
import ui_art
from app_paths import HOME
from settings import settings
from ui_dialogs import SettingsDialog
from ui_home import HomeScreen
from ui_live import LiveGameDialog, has_live_data
from ui_menu import LoadDialog, icon
from ui_profile import PlayerPage, TeamPage
from ui_depth import DepthChartScreen
from ui_screens_club import (CapPlannerScreen, FinancesScreen, InboxScreen, LeagueMoneyScreen,
                             RosterScreen, StaffScreen)
from ui_tactics import GamePlanScreen, TacticsScreen
from ui_locker import LockerRoomScreen
from ui_screens_league import (GameCenterScreen, HistoryScreen, NewsScreen, PlayersScreen,
                               PlayoffsScreen, ScheduleScreen, StandingsScreen, StatsScreen,
                               TeamsScreen, GlossaryScreen)
from ui_screens_moves import DraftScreen, FreeAgencyScreen, TradeScreen, TradingBlockScreen
from ui_shell import GROUP_OF, GROUPS, TITLES, ClubBand, SearchBox, Sidebar, pending, when_text
from ui_theme import FONT_DIR, FONT_FILES, accent_fill, palette, stylesheet
from ui_widgets import DataTable, confirm, info, set_window_mode

SCREENS = {
    "home": HomeScreen, "inbox": InboxScreen, "roster": RosterScreen, "depth": DepthChartScreen,
    "tactics": TacticsScreen, "gameplan": GamePlanScreen, "staff": StaffScreen, "locker": LockerRoomScreen,
    "finances": FinancesScreen,
    "capplan": CapPlannerScreen,
    "money": LeagueMoneyScreen,
    "schedule": ScheduleScreen, "game": GameCenterScreen, "standings": StandingsScreen,
    "stats": StatsScreen, "players": PlayersScreen, "teams": TeamsScreen,
    "playoffs": PlayoffsScreen, "history": HistoryScreen, "news": NewsScreen,
    "draft": DraftScreen, "fa": FreeAgencyScreen, "trades": TradeScreen, "block": TradingBlockScreen,
    "glossary": GlossaryScreen,
}
PAGES = {"player": PlayerPage, "team": TeamPage}        # opened for one player or club, never from the sidebar

WINDOWS = []          # keep references so windows aren't garbage collected
ERROR_LOG = os.path.join(HOME, "gridiron_errors.log")


_fonts_loaded = []


def load_fonts():
    """Make the bundled fonts available to the application (once)."""
    if _fonts_loaded:
        return
    for name in FONT_FILES:
        path = os.path.join(FONT_DIR, name)
        if os.path.exists(path):
            _fonts_loaded.append(QFontDatabase.addApplicationFont(path))


def apply_palette(app):
    load_fonts()
    p = palette()
    pal = QPalette()
    for role, key in ((QPalette.ColorRole.Window, "bg0"), (QPalette.ColorRole.WindowText, "text"),
                      (QPalette.ColorRole.Base, "card"), (QPalette.ColorRole.AlternateBase, "card_alt"),
                      (QPalette.ColorRole.Text, "text"), (QPalette.ColorRole.Button, "bg2"),
                      (QPalette.ColorRole.ButtonText, "text"), (QPalette.ColorRole.ToolTipBase, "card"),
                      (QPalette.ColorRole.ToolTipText, "text"), (QPalette.ColorRole.PlaceholderText, "muted")):
        pal.setColor(role, QColor(p[key]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(accent_fill()))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    app.setPalette(pal)
    app.setStyleSheet(stylesheet())


_look_watch = {}


def check_look(app):
    """Follow look.json, which the Look Editor (a separate program) saves: a saved change shows at once. The
    editor's "Show me in the game" outlines one text style while the editor keeps asking. True when restyled.
    Nothing here may ever stop the game: a problem is written to the error log and the look is left as it was."""
    try:
        return _check_look(app)
    except Exception:
        log_error("Look check:\n" + traceback.format_exc())
        return False


def _check_look(app):
    found = look.find_target()
    if look.changed():
        _look_watch["find"] = found
        apply_palette(app)
        for win in WINDOWS:
            if not win.busy:
                win.refresh_all()
        return True
    if found != _look_watch.get("find"):
        _look_watch["find"] = found
        app.setStyleSheet(stylesheet())
        return True
    return False


def watch_look(app):
    """Check for a new look every second."""
    timer = QTimer(app)
    timer.timeout.connect(lambda: check_look(app))
    timer.start(1000)
    _look_watch["timer"] = timer
    return timer


def log_error(text):
    try:
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(text + "\n" + "-" * 70 + "\n")
    except OSError:
        pass


class SimWorker(QThread):
    progress = pyqtSignal(str)
    done = pyqtSignal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.error = None

    def run(self):
        msg = ""
        try:
            msg = self.fn(self.progress.emit) or ""
        except Exception:
            self.error = traceback.format_exc()
        self.done.emit(msg)


class MainWindow(QMainWindow):
    # Keep Python references to every open main window (a top-level widget
    # whose wrapper is garbage-collected would vanish).
    _open = []

    def __init__(self, lg):
        super().__init__()
        MainWindow._open.append(self)
        self.lg = lg
        settings.use_league(lg)          # this league's own sim settings
        self.busy = False
        self.worker = None
        self.current = "home"
        self.setWindowTitle(f"Gridiron GM — {lg.user_team.full_name}")
        self.setWindowIcon(ui_art.game_icon())
        self.resize(1440, 900)
        if settings["window_mode"] != "window":
            set_window_mode(self)
        self.setMinimumSize(1180, 720)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._topbar())
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.sidebar = Sidebar(self.goto)
        body.addWidget(self.sidebar)
        page = QVBoxLayout()
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        self.band = ClubBand(self.goto)
        page.addWidget(self.band)
        self.stack = QStackedWidget()
        self.screens = {}
        for key, cls in SCREENS.items():
            scr = cls(self)
            self.screens[key] = scr
            self.stack.addWidget(scr)
            for attr, val in vars(scr).items():
                if isinstance(val, DataTable):
                    val.remember(f"{key}.{attr}")      # sort order kept between sessions
        for key, cls in PAGES.items():
            self.screens[key] = cls(self)
            self.stack.addWidget(self.screens[key])
        self._history = []                   # [(screen key, player id or club for a page about one)]
        self._hist_pos = -1
        page.addWidget(self.stack, 1)
        body.addLayout(page, 1)
        root.addLayout(body, 1)
        self.status_label = QLabel("")
        self.statusBar().addWidget(self.status_label, 1)

        self._sc_continue = QShortcut(QKeySequence("Ctrl+Space"), self)
        self._sc_continue.activated.connect(self.continue_clicked)
        self._sc_save = QShortcut(QKeySequence("Ctrl+S"), self)
        self._sc_save.activated.connect(self.quick_save)
        self._sc_back = QShortcut(QKeySequence("Alt+Left"), self)
        self._sc_back.activated.connect(self.go_back)
        self._sc_fwd = QShortcut(QKeySequence("Alt+Right"), self)
        self._sc_fwd.activated.connect(self.go_forward)
        self._sc_find = QShortcut(QKeySequence("Ctrl+K"), self)
        self._sc_find.activated.connect(self.search.start)
        self._sc_side = QShortcut(QKeySequence("Ctrl+B"), self)
        self._sc_side.activated.connect(self.sidebar.toggle)
        self._sc_full = QShortcut(QKeySequence("F11"), self)
        self._sc_full.activated.connect(self.toggle_full_screen)
        self.goto({"depth chart": "depth"}.get(settings["start_screen"], settings["start_screen"]))
        self.refresh_topbar()
        WINDOWS.append(self)

    # ── Chrome ───────────────────────────────────────────────────────────────

    def _topbar(self):
        bar = QFrame()
        bar.setObjectName("topbar")
        bar.setFixedHeight(48)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(6)
        self.back_btn, self.fwd_btn = QToolButton(), QToolButton()
        for b, pic, tip, fn in ((self.back_btn, "back", "Back (Alt+Left)", self.go_back),
                                (self.fwd_btn, "forward", "Forward (Alt+Right)", self.go_forward)):
            b.setIcon(icon(pic))
            b.setToolTip(tip)
            b.clicked.connect(fn)
            lay.addWidget(b)
        self.crumb = QPushButton()                       # the page above this one
        self.crumb.setObjectName("crumb")
        self.crumb.clicked.connect(self._up)
        lay.addSpacing(4)
        lay.addWidget(self.crumb)
        self.here = QLabel()
        self.here.setObjectName("strong")
        lay.addWidget(self.here)
        lay.addSpacing(8)
        self.search = SearchBox(self, self._search_index, self._open_found)
        lay.addWidget(self.search, 20)
        lay.addStretch(1)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.week_label = QLabel()
        self.week_label.setObjectName("strong")
        self.week_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        col.addWidget(self.week_label)
        self.phase_label = QLabel()
        self.phase_label.setObjectName("muted")
        self.phase_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        col.addWidget(self.phase_label)
        lay.addLayout(col)
        lay.addSpacing(4)
        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self.quick_save)
        lay.addWidget(self.save_btn)
        file_btn = QToolButton()
        file_btn.setText("Game ▾")
        file_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        fm = QMenu(file_btn)
        fm.addAction("Save As…").triggered.connect(self.save_as)
        fm.addAction("Load Game…").triggered.connect(self.load_game)
        fm.addAction("Export League to JSON…").triggered.connect(self.export_json)
        fm.addSeparator()
        fm.addAction("Settings…").triggered.connect(self.open_settings)
        fm.addAction("Toggle Light / Dark").triggered.connect(self.toggle_theme)
        fm.addAction("Customize…").triggered.connect(self.open_customize)
        fm.addAction("Open Graphics Folder").triggered.connect(self.open_graphics)
        fm.addAction("Reload Graphics").triggered.connect(self.reload_graphics)
        fm.addAction("Keyboard Shortcuts…").triggered.connect(self.show_shortcuts)
        fm.addSeparator()
        fm.addAction("Main Menu").triggered.connect(self.main_menu)
        fm.addAction("Quit").triggered.connect(self.close)
        file_btn.setMenu(fm)
        lay.addWidget(file_btn)
        self.sim_btn = QToolButton()
        self.sim_btn.setText("Sim ▾")
        self.sim_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        sm = QMenu(self.sim_btn)
        sm.addAction("Sim to end of regular season").triggered.connect(lambda: self.sim("regular"))
        sm.addAction("Sim through the playoffs").triggered.connect(lambda: self.sim("playoffs"))
        sm.addAction("Sim 4 weeks").triggered.connect(lambda: self.sim("weeks4"))
        sm.addAction("Sim to the trade deadline").triggered.connect(lambda: self.sim("deadline"))
        sm.addSeparator()
        sm.addAction("Sim to next season (auto offseason)").triggered.connect(lambda: self.sim("season"))
        sm.addAction("Sim 5 full seasons (auto)").triggered.connect(lambda: self.sim("season5"))
        sm.addSeparator()
        self.watch_act = sm.addAction("Watch my games live")
        self.watch_act.setCheckable(True)
        self.watch_act.setChecked(bool(settings["watch_games"]))
        self.watch_act.toggled.connect(self._set_watch)
        self.sim_btn.setMenu(sm)
        lay.addWidget(self.sim_btn)
        self.cont_btn = QPushButton("Continue ▸")
        self.cont_btn.setObjectName("go")
        self.cont_btn.setToolTip("Advance the league (Ctrl+Space)")
        self.cont_btn.setMinimumWidth(160)
        self.cont_btn.clicked.connect(self.continue_clicked)
        lay.addWidget(self.cont_btn)
        return bar

    def refresh_topbar(self):
        lg = self.lg
        self.week_label.setText(f"{lg.week_label} · {lg.year}")
        self.phase_label.setText(when_text(lg))
        self.cont_btn.setText(season_mod.continue_label(lg) + "  ▸")
        for w in (self.cont_btn, self.sim_btn, self.save_btn, self.search):
            w.setEnabled(not self.busy)
        if not self.busy:                    # the league is changing in the background while it simulates
            self.band.refresh(lg)
            self.sidebar.set_counts(pending(lg))

    def show_shortcuts(self):
        info(self, "Keyboard shortcuts",
             "Ctrl+Space\tContinue\nCtrl+K\tSearch\nAlt+Left\tBack\nAlt+Right\tForward\n"
             "Ctrl+B\tShrink or widen the sidebar\nF11\tFull screen on or off\nCtrl+S\tSave\nEscape\tLeave a player or club page")

    # ── Navigation ───────────────────────────────────────────────────────────

    def goto(self, key, about=None, _from_history=False):
        """Show a screen, or the page `about` one player (id) or club (abbreviation)."""
        if self.busy:
            self._mark()
            return
        entry = (key, about)
        if not _from_history and (not self._history or self._history[self._hist_pos] != entry):
            del self._history[self._hist_pos + 1:]
            self._history.append(entry)
            self._history = self._history[-50:]
            self._hist_pos = len(self._history) - 1
        self.current = key
        self.back_btn.setEnabled(self._hist_pos > 0)
        self.fwd_btn.setEnabled(self._hist_pos < len(self._history) - 1)
        scr = self.screens[key]
        self.band.setVisible(key not in PAGES)
        if key in PAGES:
            scr.key = about
        else:
            self.band.tabs.set_tabs(GROUPS[GROUP_OF[key]][3])
            self.band.note.set_text(scr.subline)
        self.stack.setCurrentWidget(scr)
        self._safe_refresh(scr)
        self._mark()

    def _parent(self):
        """The screen this page was opened from (a player opened from the Roster belongs to the Roster)."""
        for key, _about in reversed(self._history[:self._hist_pos + 1]):
            if key not in PAGES:
                return key
        return "home"

    def _mark(self):
        """Highlight where we are: sidebar, tabs, and the path in the top bar."""
        screen = self._parent()
        self.sidebar.mark(screen)
        self.band.tabs.mark(screen)
        if self.current in PAGES:
            self.crumb.setText(TITLES[screen])
            self.here.setText(f"›  {self.screens[self.current].title}")
        else:
            self.crumb.setText(GROUPS[GROUP_OF[screen]][1])
            self.here.setText(f"›  {TITLES[screen]}")

    def _up(self):
        self.goto(self._parent() if self.current in PAGES else GROUPS[GROUP_OF[self.current]][3][0][0])

    def show_note(self, scr):
        """A screen changed the line of text shown beside its tabs."""
        if self.screens.get(self.current) is scr:
            self.band.note.set_text(scr.subline)

    def _step(self, by):
        pos = self._hist_pos + by
        if 0 <= pos < len(self._history) and not self.busy:
            self._hist_pos = pos
            key, about = self._history[pos]
            self.goto(key, about, _from_history=True)

    def go_back(self):
        self._step(-1)

    def go_forward(self):
        self._step(1)

    # ── Search ───────────────────────────────────────────────────────────────

    def _actions(self):
        return {"save": ("Save", "Ctrl+S", self.quick_save), "saveas": ("Save As", "", self.save_as),
                "load": ("Load Game", "", self.load_game), "settings": ("Settings", "", self.open_settings),
                "customize": ("Customize clubs, colors and logos", "", self.open_customize),
                "theme": ("Light or dark theme", "", self.toggle_theme),
                "keys": ("Keyboard shortcuts", "", self.show_shortcuts), "menu": ("Main Menu", "", self.main_menu)}

    def _search_index(self):
        screens = [(key, title, "" if title == GROUPS[GROUP_OF[key]][1] else GROUPS[GROUP_OF[key]][1])
                   for key, title in TITLES.items()]
        terms = {}
        for _section, rows in self.screens["glossary"].sections:
            for name, desc, _used in rows:
                terms.setdefault(name, desc)
        return search.Index(self.lg, screens, [(k, a[0], a[1]) for k, a in self._actions().items()],
                            [(name, name, desc) for name, desc in terms.items()])

    def _open_found(self, kind, key):
        if self.busy:
            return
        if kind == "screen":
            self.goto(key)
        elif kind == "player":
            self.open_player(key)
        elif kind in ("club", "coach"):
            if kind == "coach" and key == self.lg.user_abbr:
                self.goto("staff")
            else:
                self.open_team(key)
        elif kind == "glossary":
            self.goto("glossary")
            self.screens["glossary"].search.setText(key)
        else:
            self._actions()[key][2]()

    def _safe_refresh(self, scr):
        try:
            scr.refresh()
        except Exception:
            err = traceback.format_exc()
            log_error(err)
            self.status(f"Display error on this screen (details saved to {os.path.basename(ERROR_LOG)})")

    def refresh_all(self):
        self.refresh_topbar()
        self._safe_refresh(self.screens[self.current])

    def open_graphics(self):
        """Show the folder for your own logos and photos (made the first time)."""
        try:
            folder = ui_art.make_folder()
        except OSError as e:
            QMessageBox.warning(self, "Graphics", f"The graphics folder could not be created:\n{e}")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        self.status("Add your pictures to the graphics folder, then choose Game > Reload Graphics.")

    def reload_graphics(self):
        n = ui_art.reload()
        self.refresh_all()
        self.status(f"{n} of your own pictures in use." if n else "No pictures of your own found in the graphics folder.")

    def status(self, msg):
        self.status_label.setText(msg)

    def open_player(self, pid):
        if self.lg.find_player(pid) is not None:
            self.goto("player", pid)

    def open_team(self, abbr):
        if abbr == self.lg.user_abbr:
            self.goto("roster")
        elif abbr in self.lg.teams:
            self.goto("team", abbr)

    def open_game(self, g):
        self.screens["game"].show_game(g)
        self.goto("game")

    def trade_with(self, abbr):
        self.goto("trades")
        self.screens["trades"].set_partner(abbr)

    def trade_for(self, player):
        self.goto("trades")
        self.screens["trades"].preload(player)

    # ── Settings / theme ─────────────────────────────────────────────────────

    def apply_theme(self):
        app = QApplication.instance()
        if app is not None:
            apply_palette(app)
        self.refresh_all()

    def toggle_full_screen(self):
        settings.set("window_mode", "window" if self.isFullScreen() else "full screen")
        settings.save()
        set_window_mode(self)

    def toggle_theme(self):
        settings.set("theme", "light" if settings["theme"] == "dark" else "dark")
        settings.save()
        self.apply_theme()

    def open_settings(self):
        if self.busy:
            return
        SettingsDialog(self).exec()

    def open_customize(self):
        """Club names, colors and logos, and the game's own logo."""
        if self.busy:
            return
        from ui_customize import CustomizeDialog
        if CustomizeDialog(self, self.lg).exec():
            self.apply_theme()
            self.status("Your changes are in place. Club names and colors are kept with this career: save it to keep them.")

    # ── Saving ───────────────────────────────────────────────────────────────

    def _default_name(self):
        lg = self.lg
        return f"{lg.user_abbr} {lg.year} {lg.week_label}"

    def quick_save(self):
        """Save under this career's name. True if it worked."""
        if self.busy:
            return False
        name = getattr(self.lg, "save_name", None) or f"{self.lg.user_abbr} career"
        try:
            path = save_manager.save(self.lg, name)
            self.lg.save_name = name
            self.status(f"Saved to {os.path.basename(path)}")
            return True
        except Exception as e:
            log_error(traceback.format_exc())
            info(self, "Save failed", str(e))
            return False

    def save_as(self):
        if self.busy:
            return
        name, ok = QInputDialog.getText(self, "Save As", "Save name:", text=self._default_name())
        if ok and name.strip():
            self.lg.save_name = name.strip()
            self.quick_save()

    def export_json(self):
        if self.busy:
            return
        try:
            path = save_manager.export_json(self.lg, self._default_name())
            info(self, "Exported", f"League exported to:\n{path}")
        except Exception as e:
            log_error(traceback.format_exc())
            info(self, "Export failed", str(e))

    def load_game(self):
        if self.busy:
            return
        dlg = LoadDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.path:
            try:
                lg = save_manager.load(dlg.path)
            except Exception as e:
                log_error(traceback.format_exc())
                info(self, "Load failed", f"Could not load that save:\n{e}")
                return
            self._replace_with(lg)

    def _replace_with(self, lg):
        win = MainWindow(lg)
        win.show()
        self._skip_close_prompt = True
        self.close()
        if self in MainWindow._open:
            MainWindow._open.remove(self)
        return win

    def _handle_firing(self):
        g = getattr(self.lg, "gm", None)
        if not g or not g.get("fired"):
            return
        from ui_dialogs import JobOffersDialog
        dlg = JobOffersDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.choice:
            self.setWindowTitle(f"Gridiron GM — {self.lg.user_team.full_name}")
            self.refresh_topbar()
            for scr in self.screens.values():
                if hasattr(scr, "_partners_loaded"):
                    scr._partners_loaded = False
                    scr.partner.clear()
            self.goto("home")
            return
        # Walked away: back to the main menu
        self._to_menu()

    def main_menu(self):
        """Game -> Main Menu: leave this career (saving it first if you like)."""
        if self.busy or not self._ask_to_save("Main menu", "Save your career before going to the main menu?"):
            return
        self._to_menu()

    def _to_menu(self):
        from main import choose_league
        self._skip_close_prompt = True
        # Hiding the only window would end the program before the menu opens
        app = QApplication.instance()
        app.setQuitOnLastWindowClosed(False)
        self.hide()
        try:
            lg, screen = choose_league()
        finally:
            app.setQuitOnLastWindowClosed(True)
        if lg is not None:
            win = self._replace_with(lg)
            if screen:
                win.goto(screen)
        else:
            self.close()
            app.quit()

    def _ask_to_save(self, title, question):
        """Offer to save. False if the user changed their mind, or the save failed. Always asked: unsaved
        weeks can't be brought back."""
        btn = QMessageBox.question(self, title, question,
                                   QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                                   | QMessageBox.StandardButton.Cancel)
        if btn == QMessageBox.StandardButton.Save:
            return self.quick_save()
        return btn != QMessageBox.StandardButton.Cancel

    def closeEvent(self, event):
        if getattr(self, "_skip_close_prompt", False) \
                or self._ask_to_save("Quit", "Save your career before quitting?"):
            event.accept()
        else:
            event.ignore()

    # ── Simulation ───────────────────────────────────────────────────────────

    def _precheck(self):
        """Warn about decisions that will be made automatically."""
        lg, team = self.lg, self.lg.user_team
        if lg.phase == "resign":
            n = [p for p in team.roster if p.id in lg.expiring]
            if n and not confirm(self, "Expiring contracts",
                                 f"{len(n)} of your players have expiring contracts and will become "
                                 f"free agents ({', '.join(p.name for p in n[:6])}"
                                 f"{'…' if len(n) > 6 else ''}). Continue?"):
                return False
        if lg.phase == "draft":
            left = [o for o in lg.draft_order[lg.draft_index:] if o[2] == lg.user_abbr]
            if left and not confirm(self, "Finish draft", f"You still have {len(left)} picks. "
                                                         f"They will be made automatically "
                                                         f"(best available). Continue?"):
                return False
        if lg.phase == "preseason":
            over = fa.active_count(team) - settings["roster_size"]
            if over > 0 and not confirm(self, "Roster cuts",
                                        f"You are {over} players over the limit. The lowest-value "
                                        f"players will be released automatically. Continue?"):
                return False
        return True

    def _user_games(self):
        lg = self.lg
        return [g for g in lg.all_results(include_playoffs=True) if lg.user_abbr in (g.home, g.away)]

    def continue_clicked(self):
        if self.busy or not self._precheck():
            return
        lg = self.lg
        self._watch_from = len(self._user_games()) if settings["watch_games"] else None

        def work(emit):
            emit(f"Simulating: {season_mod.continue_label(lg)}…")
            return season_mod.advance(lg)
        self._run(work)

    def sim(self, target):
        if self.busy:
            return
        lg = self.lg
        import vacation
        from ui_dialogs import VacationDialog
        season = target in ("season", "season5")
        plays = season or lg.phase == "regular" or (target == "playoffs" and lg.phase == "playoffs")
        if season:
            n = 5 if target == "season5" else 1
            label = (f"Simulate {'5 seasons' if n == 5 else 'to the next season'}? Re-signings, draft picks "
                     f"and roster cuts will be handled automatically for your team.")
        else:
            label = {"regular": "Sim to the end of the regular season", "playoffs": "Sim through the playoffs",
                     "weeks4": "Sim 4 weeks", "deadline": "Sim to the trade deadline"}.get(target, "Sim")
        if plays and lg.user_team is not None:
            dlg = VacationDialog(self, label, season=season)
            if not dlg.exec():
                return
            pick = dlg.choice()
            vacation.begin(lg, staff=pick["staff"], trades=pick["trades"])
        self._vac_summary = None

        def step():
            """One week; returns a stop message if something needs the user."""
            snap = season_mod.sim_snapshot(lg)
            season_mod.advance(lg)
            return season_mod.sim_stop_reason(lg, snap)

        def work(emit):
            try:
                return _work(emit)
            finally:
                self._vac_summary = vacation.end(lg) if vacation.active(lg) else None

        def _work(emit):
            if target == "regular":
                while lg.phase == "regular":
                    emit(f"Simulating week {lg.week + 1}…")
                    why = step()
                    if why and lg.phase == "regular":
                        return why
                return "Regular season complete."
            if target == "deadline":
                deadline = settings["trade_deadline_week"]
                while lg.phase == "regular" and lg.week + 1 < deadline:
                    emit(f"Simulating week {lg.week + 1}…")
                    why = step()
                    if why:
                        return why
                return f"Trade deadline week: {lg.week_label}."
            if target == "weeks4":
                for _ in range(4):
                    if lg.phase != "regular":
                        break
                    emit(f"Simulating week {lg.week + 1}…")
                    why = step()
                    if why:
                        return why
                return f"Simulated to {lg.week_label}."
            if target == "playoffs":
                while lg.phase in ("regular", "playoffs"):
                    emit(f"Simulating {lg.week_label}…")
                    why = step()
                    if why and lg.phase in ("regular", "playoffs"):
                        return why
                return f"{lg.year} season complete. Champion: {lg.teams[lg.champion].full_name}."
            seasons = 5 if target == "season5" else 1
            for i in range(seasons):
                start = lg.year
                guard = 0
                while guard < 80:
                    guard += 1
                    if lg.phase == "resign":
                        self._auto_resign()
                    emit(f"Season {i + 1}/{seasons}: {lg.year} {lg.week_label}…")
                    season_mod.advance(lg)
                    vacation.after_step(lg)          # trade offers: turned down or judged by the staff
                    if getattr(lg, "gm", {}).get("fired"):
                        return "You have been fired."
                    if lg.phase == "regular" and lg.week == 0 and lg.year > start:
                        break
            return f"Now in the {lg.year} season."
        self._run(work)

    def _auto_resign(self):
        """When auto-simming, keep the most valuable expiring players if affordable."""
        lg, team = self.lg, self.lg.user_team
        import tenders
        tenders.ai_tenders(lg, team)
        tenders.ai_options(lg, team)
        exp = [p for p in team.roster if p.id in lg.expiring]
        exp.sort(key=lambda p: -fa.player_value(p))
        for p in exp:
            from contracts import asking_salary, contract_length
            ask = asking_salary(p, lg.salary_cap, 1.0)
            if fa.player_value(p) >= 115 and p.age <= 31 and \
                    ask <= team.cap_space(lg.salary_cap) + p.salary:
                fa.resign(lg, team, p, ask, contract_length(p))

    def _set_watch(self, on):
        settings.set("watch_games", bool(on))
        settings.save()

    def watch_game(self, res):
        if self.busy:
            return
        if not has_live_data(res):
            info(self, "Watch game", "This game was played before live data was recorded, so it "
                                     "can only be viewed in the box score.")
            return
        dlg = LiveGameDialog(self, res)
        dlg.exec()
        if dlg.show_box:
            self.open_game(res)

    def _run(self, fn):
        self.busy = True
        self.stack.setEnabled(False)
        self.refresh_topbar()
        self.worker = SimWorker(fn)
        self.worker.progress.connect(self.status)
        self.worker.done.connect(self._done)
        self.worker.start()

    def _done(self, msg):
        worker = self.worker
        self.busy = False
        self.stack.setEnabled(True)
        if worker is not None and worker.error:
            log_error(worker.error)
            info(self, "Simulation error", "Something went wrong during the simulation. Details "
                                           f"were saved to {ERROR_LOG}.\n\n{worker.error[-600:]}")
        watch_from = getattr(self, "_watch_from", None)
        self._watch_from = None
        box = None                           # the game just watched, when it was played to the end
        if watch_from is not None and (worker is None or not worker.error):
            mine = self._user_games()
            if len(mine) == watch_from + 1 and has_live_data(mine[-1]):
                try:
                    dlg = LiveGameDialog(self, mine[-1])
                    dlg.exec()
                    box = mine[-1] if dlg.show_box else None
                except Exception:
                    log_error(traceback.format_exc())
        summary = self._user_result_line()
        self.status(" · ".join(x for x in (msg, summary) if x))
        if settings["autosave"]:
            try:
                save_manager.autosave(self.lg, keep=settings["autosave_slots"])
            except Exception:
                log_error(traceback.format_exc())
        vac = getattr(self, "_vac_summary", None)
        self._vac_summary = None
        if vac is not None and (vac["staff"] or vac["offers"]) and (worker is None or not worker.error):
            from ui_dialogs import VacationSummaryDialog
            try:
                VacationSummaryDialog(self, vac).exec()
            except Exception:
                log_error(traceback.format_exc())
        if box is not None:
            self.refresh_topbar()
            self.open_game(box)              # straight to its box score
        else:
            self.refresh_all()
        self._handle_firing()

    def _user_result_line(self):
        lg = self.lg
        games = lg.team_results(lg.user_abbr)
        if not games:
            return ""
        g = games[-1]
        me = lg.user_abbr
        ms, ts = g.score_of(me), g.score_of(g.opponent(me))
        r = "W" if ms > ts else "L" if ms < ts else "T"
        return f"Last game: {r} {ms}-{ts} vs {g.opponent(me)}"
