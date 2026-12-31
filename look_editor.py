"""
look_editor.py — the Look Editor: a program of its own, beside the game, for changing how the game looks.

    python look_editor.py            (Windows app: "Look Editor.exe" in the game's folder; from source: Look Editor.bat)
    python look_editor.py --check FOLDER     opens, draws its preview to FOLDER/look-editor.png and closes (tests)

It changes text styles (size, bold, italic, font, color), the panel and text colors of each theme, the two fonts,
the spacing between and inside panels, and takes extra stylesheet rules for anything else. Everything goes in
look.json beside settings.json; the game reads it when it starts and follows it while it runs. Nothing here is
part of the game window, and the game never opens this program.
"""
import copy
import json
import os
import sys

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QApplication, QCheckBox, QColorDialog, QComboBox, QFileDialog, QFontComboBox,
                             QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QMainWindow, QMessageBox,
                             QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QSplitter, QTableWidget,
                             QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

import look
import ui_theme
from settings import settings

GAME_OWN = "The game's own"
GAME_FILES = ("settings.json", "ui_state.json", "look_find.json")      # never written over by "Save a copy"


def _is_look_file(path):
    """Only a file the editor wrote may be replaced: JSON holding look parts and nothing else."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return False
    return isinstance(data, dict) and "version" in data and set(data) <= set(look.empty())


def _load_fonts():
    for name in ui_theme.FONT_FILES:
        path = os.path.join(ui_theme.FONT_DIR, name)
        if os.path.exists(path):
            QFontDatabase.addApplicationFont(path)


def _own_look(theme):
    """The editor's own controls: always the game's own look, in the theme being previewed (so the two agree)."""
    app = QApplication.instance()
    old = settings._data.get("theme")
    settings._data["theme"] = theme
    look.use(look.empty())
    try:
        app.setStyleSheet(ui_theme.stylesheet())
    finally:
        settings._data["theme"] = old


def _lbl(text, name="", wrap=False):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


class Preview(QWidget):
    """Pieces of the game's screens, drawn with the look being edited."""

    def __init__(self):
        super().__init__()
        self.setObjectName("screen")
        self.setMinimumWidth(820)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)

        band = QFrame()
        band.setObjectName("panel")
        bl = QHBoxLayout(band)
        bl.setContentsMargins(12, 8, 12, 8)
        left = QVBoxLayout()
        left.setSpacing(1)
        left.addWidget(_lbl("Marcus Bell", "bandname"))
        left.addWidget(_lbl("QB · 27 years · 6'3\", 221 lb", "bandrole"))
        left.addWidget(_lbl("Buffalo · Round 1, pick 9 · Oregon · Tulsa, OK", "bandnote"))
        bl.addLayout(left, 1)
        for cap, value, note in (("OVERALL", "88", "Pro Bowl"), ("CONTRACT", "$31.5M", "2 years left")):
            col = QVBoxLayout()
            col.setSpacing(0)
            for text, name in ((cap, "bandcap"), (value, "bandvalue"), (note, "bandnote")):
                col.addWidget(_lbl(text, name), 0, Qt.AlignmentFlag.AlignRight)
            bl.addLayout(col)
        lay.addWidget(band)

        tabs = QTabWidget()
        for name in ("Overview", "Ratings", "Stats", "Contract"):
            tabs.addTab(QWidget(), name)
        tabs.setFixedHeight(34)
        lay.addWidget(tabs)

        row = QHBoxLayout()
        row.setSpacing(3)
        side = QFrame()
        side.setObjectName("sidebar")
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 4, 0, 4)
        sl.setSpacing(0)
        head = QPushButton("Club")
        head.setObjectName("navhead")
        sl.addWidget(head)
        for i, name in enumerate(("Home", "Roster", "Depth Chart", "Inbox")):
            b = QPushButton(name)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setChecked(i == 1)
            sl.addWidget(b)
        sl.addStretch(1)
        side.setFixedWidth(140)
        row.addWidget(side)

        mid = QVBoxLayout()
        mid.setSpacing(3)
        panel = QFrame()
        panel.setObjectName("panel")
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(9, 9, 9, 9)
        pl.setSpacing(4)
        pl.addWidget(_lbl("Roster", "h1"))
        pl.addWidget(_lbl("Season 2027 · Week 6 · 4-1, first in the AFC East", "sub"))
        pl.addWidget(_lbl("Starters", "h2"))
        table = QTableWidget(4, 5)
        table.setHorizontalHeaderLabels(["NAME", "POS", "AGE", "OVR", "POT"])
        for r, rowdata in enumerate((("Marcus Bell", "QB", "27", "88", "90"), ("Dante Moore", "RB", "24", "79", "84"),
                                     ("Tyler Vance", "WR", "29", "84", "84"), ("Ken Okafor", "LT", "31", "81", "81"))):
            for c, v in enumerate(rowdata):
                table.setItem(r, c, QTableWidgetItem(v))
        table.verticalHeader().setVisible(False)
        table.setAlternatingRowColors(True)
        table.setFixedHeight(162)
        pl.addWidget(table)
        pl.addWidget(_lbl("Overall ratings are the coaches' read on how good a player is now.", "muted"))
        pl.addStretch(1)
        mid.addWidget(panel)

        tiles = QHBoxLayout()
        tiles.setSpacing(3)
        for cap, value in (("PASS YARDS", "1,612"), ("TOUCHDOWNS", "13"), ("RATING", "104.2")):
            tile = QFrame()
            tile.setObjectName("tile")
            tl = QVBoxLayout(tile)
            tl.setContentsMargins(9, 6, 9, 6)
            tl.addWidget(_lbl(cap, "caps"))
            tl.addWidget(_lbl(value, "bigvalue"))
            tiles.addWidget(tile)
        mid.addLayout(tiles)
        row.addLayout(mid, 3)

        right = QVBoxLayout()
        right.setSpacing(3)
        news = QFrame()
        news.setObjectName("panel")
        nl = QVBoxLayout(news)
        nl.setContentsMargins(9, 9, 9, 9)
        nl.setSpacing(3)
        nl.addWidget(_lbl("Latest news", "h3"))
        nl.addWidget(_lbl("Trade · Week 5", "kind"))
        nl.addWidget(_lbl("Bills land a veteran pass rusher", "story", wrap=True))
        nl.addWidget(_lbl("Tyler Vance", "strong"))
        chips = QHBoxLayout()
        for text in ("Team captain", "Fan favourite"):
            chips.addWidget(_lbl(text, "chip"))
        chips.addStretch(1)
        nl.addLayout(chips)
        right.addWidget(news)

        spot = QPushButton()
        spot.setObjectName("spot")
        sp = QVBoxLayout(spot)
        sp.setContentsMargins(6, 4, 6, 4)
        sp.setSpacing(0)
        sp.addWidget(_lbl("LT", "spotpos"))
        sp.addWidget(_lbl("Ken Okafor", "spotname"))
        sp.addWidget(_lbl("2. Sam Ruiz  71", "spotbkname"))
        spot.setFixedHeight(66)
        right.addWidget(spot)

        game = QFrame()
        game.setObjectName("panel")
        gl = QVBoxLayout(game)
        gl.setContentsMargins(9, 6, 9, 6)
        gl.addWidget(_lbl("24 – 17", "matchscore"), 0, Qt.AlignmentFlag.AlignHCenter)
        gl.addWidget(_lbl("Final: Bills win", "matchresult"), 0, Qt.AlignmentFlag.AlignHCenter)
        right.addWidget(game)

        buttons = QHBoxLayout()
        for text, name in (("Release", ""), ("Offer contract", "primary"), ("Continue", "go")):
            b = QPushButton(text)
            if name:
                b.setObjectName(name)
            buttons.addWidget(b)
        right.addLayout(buttons)
        right.addStretch(1)
        right.setContentsMargins(0, 0, 0, 0)
        row.addLayout(right, 2)
        lay.addLayout(row, 1)


class ColorButton(QPushButton):
    def __init__(self, on_pick):
        super().__init__()
        self.setFixedSize(46, 22)
        self.color = ""
        self.clicked.connect(lambda: self._pick(on_pick))

    def show_color(self, color):
        self.color = color
        self.setStyleSheet(f"background: {color}; border: 1px solid #888; border-radius: 3px;")

    def _pick(self, on_pick):
        c = QColorDialog.getColor(QColor(self.color or "#ffffff"), self, "Pick a color")
        if c.isValid():
            on_pick(c.name())


class Editor(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Gridiron GM — Look Editor")
        icon = os.path.join(ui_theme.ICON_DIR, "gridiron.ico")
        if os.path.exists(icon):
            self.setWindowIcon(QIcon(icon))
        self.resize(1560, 900)
        self.saved = look.read()
        self.data = copy.deepcopy(self.saved)
        self.undo = []
        self.theme = "light" if settings["theme"] == "light" else "dark"
        self._quiet = False

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(6)

        bar = QHBoxLayout()
        self.save_btn = QPushButton("Save  (the game shows it at once)")
        self.save_btn.setObjectName("primary")
        self.save_btn.clicked.connect(self.save)
        bar.addWidget(self.save_btn)
        for text, fn in (("Undo", self.do_undo), ("Forget unsaved changes", self.revert),
                         ("Back to the game's own look", self.reset_all), ("Open a look file...", self.open_file),
                         ("Save a copy as...", self.save_copy)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            bar.addWidget(b)
        bar.addStretch(1)
        bar.addWidget(_lbl("Preview in", "sub"))
        self.theme_box = QComboBox()
        self.theme_box.addItems(["dark", "light"])
        self.theme_box.setCurrentText(self.theme)
        self.theme_box.currentTextChanged.connect(self.set_theme)
        bar.addWidget(self.theme_box)
        root.addLayout(bar)
        self.status = _lbl("", "sub")
        root.addWidget(self.status)

        split = QSplitter()
        self.tabs = QTabWidget()
        self.tabs.addTab(self._styles_tab(), "Text styles")
        self.tabs.addTab(self._colors_tab(), "Colors")
        self.tabs.addTab(self._fonts_tab(), "Fonts")
        self.tabs.addTab(self._spacing_tab(), "Spacing")
        self.tabs.addTab(self._extra_tab(), "Extra rules")
        self.tabs.currentChanged.connect(lambda _i: self.fill())
        split.addWidget(self.tabs)
        self.preview = Preview()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.preview)
        split.addWidget(scroll)
        self.tabs.setMaximumWidth(600)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([560, 1000])
        root.addWidget(split, 1)

        self.find_timer = QTimer(self)
        self.find_timer.timeout.connect(self._ask_find)
        self._quiet = True
        self.role_list.setCurrentRow(0)
        self._quiet = False
        QShortcut(QKeySequence("Ctrl+S"), self, self.save)
        QShortcut(QKeySequence("Ctrl+Z"), self, self.do_undo)
        self.fill()
        self.restyle()

    # ── Tabs ────────────────────────────────────────────────────────────────

    def _styles_tab(self):
        w = QWidget()
        lay = QHBoxLayout(w)
        self.role_list = QListWidget()
        self.role_keys = list(look.ROLES)
        self.role_list.addItems([look.ROLES[k][1] for k in self.role_keys])
        self.role_list.setFixedWidth(180)
        self.role_list.currentRowChanged.connect(lambda _r: self.fill())
        lay.addWidget(self.role_list)
        form = QGridLayout()
        form.setVerticalSpacing(8)
        self.role_title = _lbl("", "h2")
        self.role_where = _lbl("", "sub", wrap=True)
        form.addWidget(self.role_title, 0, 0, 1, 3)
        form.addWidget(self.role_where, 1, 0, 1, 3)
        self.size_box = QSpinBox()
        self.size_box.setRange(-6, 30)
        self.size_box.valueChanged.connect(lambda v: self.set_style("size", v))
        self.size_note = _lbl("", "muted")
        form.addWidget(_lbl("Size"), 2, 0)
        form.addWidget(self.size_box, 2, 1)
        form.addWidget(self.size_note, 2, 2)
        self.weight_box = QComboBox()
        self.weight_box.addItems(list(look.WEIGHTS.values()))
        self.weight_box.currentIndexChanged.connect(
            lambda i: self.set_style("weight", list(look.WEIGHTS)[i]) if i >= 0 else None)
        form.addWidget(_lbl("Weight"), 3, 0)
        form.addWidget(self.weight_box, 3, 1)
        self.italic_box = QCheckBox("Italic")
        self.italic_box.toggled.connect(lambda v: self.set_style("italic", v))
        form.addWidget(self.italic_box, 4, 1)
        self.font_box = QComboBox()
        self.font_box.addItems(["Body text font", "Title font"])
        self.font_box.currentIndexChanged.connect(
            lambda i: self.set_style("font", ("text", "display")[i]) if i >= 0 else None)
        form.addWidget(_lbl("Font"), 5, 0)
        form.addWidget(self.font_box, 5, 1)
        self.color_box = QComboBox()
        self.color_choices = [""] + list(look.COLORS)
        self.color_box.addItems(["Same as main text"] + list(look.COLORS.values()) + ["My own color..."])
        self.color_box.activated.connect(self._color_chosen)
        form.addWidget(_lbl("Color"), 6, 0)
        form.addWidget(self.color_box, 6, 1)
        self.color_note = _lbl("", "muted", wrap=True)
        form.addWidget(self.color_note, 6, 2)
        reset = QPushButton("Back to the game's own for this style")
        reset.clicked.connect(self.reset_style)
        form.addWidget(reset, 7, 1, 1, 2)
        self.find_box = QCheckBox("Show me in the game")
        self.find_box.toggled.connect(self._find_toggled)
        form.addWidget(self.find_box, 8, 0, 1, 3)
        form.addWidget(_lbl("While this is ticked, every text in this style turns pink in a running game, so you can "
                            "see where it is used. Untick it, or close the editor, and they go back.\n\nSizes count "
                            "up or down from the Font size setting in the game, so that setting still makes "
                            "everything larger or smaller together.", "muted", wrap=True), 9, 0, 1, 3)
        form.setRowStretch(10, 1)
        form.setColumnStretch(2, 1)
        lay.addLayout(form, 1)
        return w

    def _colors_tab(self):
        w = QWidget()
        w.setObjectName("screen")
        lay = QVBoxLayout(w)
        self.color_theme = _lbl("", "h2")
        lay.addWidget(self.color_theme)
        lay.addWidget(_lbl("Each theme keeps its own colors: switch \"Preview in\" at the top for the other one. Text "
                           "colors are checked against the panels: the game aims for 4.5 to 1 or more.", "sub", True))
        grid = QGridLayout()
        grid.setVerticalSpacing(3)
        self.color_rows = {}
        for r, (key, words) in enumerate(look.COLORS.items()):
            btn = ColorButton(lambda c, k=key: self.set_color(k, c))
            hexl = _lbl("", "muted")
            warn = _lbl("", "muted")
            back = QPushButton("Game's own")
            back.clicked.connect(lambda _c=False, k=key: self.set_color(k, None))
            grid.addWidget(_lbl(words), r, 0)
            grid.addWidget(btn, r, 1)
            grid.addWidget(hexl, r, 2)
            grid.addWidget(back, r, 3)
            grid.addWidget(warn, r, 4)
            self.color_rows[key] = (btn, hexl, warn, back)
        grid.setColumnStretch(4, 1)
        lay.addLayout(grid)
        lay.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(w)
        return scroll

    def _fonts_tab(self):
        w = QWidget()
        lay = QGridLayout(w)
        self.font_pick = {}
        for r, (kind, words) in enumerate((("text", "Body text: tables, lines and buttons"),
                                           ("display", "Titles: page and panel titles, big numbers"))):
            own = QCheckBox(GAME_OWN)
            box = QFontComboBox()
            own.toggled.connect(lambda v, k=kind: self.set_font(k, None if v else self.font_pick[k][1].currentFont()))
            box.currentFontChanged.connect(lambda f, k=kind: self.set_font(k, f))
            lay.addWidget(_lbl(words, "h3"), r * 2, 0, 1, 2)
            lay.addWidget(own, r * 2 + 1, 0)
            lay.addWidget(box, r * 2 + 1, 1)
            self.font_pick[kind] = (own, box)
        lay.addWidget(_lbl("Pick fonts installed on this computer. The game's own are Inter (body) and Plus Jakarta "
                           "Sans (titles), which come with it.", "muted", True), 4, 0, 1, 2)
        lay.setRowStretch(5, 1)
        lay.setColumnStretch(1, 1)
        return w

    def _spacing_tab(self):
        w = QWidget()
        lay = QGridLayout(w)
        self.space_boxes = {}
        for r, (key, (default, low, high, words)) in enumerate(look.SPACING.items()):
            box = QSpinBox()
            box.setRange(low, high)
            box.setSuffix(" px")
            box.valueChanged.connect(lambda v, k=key: self.set_spacing(k, v))
            lay.addWidget(_lbl(words), r, 0)
            lay.addWidget(box, r, 1)
            lay.addWidget(_lbl(f"game's own: {default}", "muted"), r, 2)
            self.space_boxes[key] = box
        n = len(look.SPACING)
        lay.addWidget(_lbl("Spacing shows the next time the game starts (the preview shows panels only roughly). Table "
                           "row height is the Table density setting in the game.", "muted", True), n, 0, 1, 3)
        lay.setRowStretch(n + 1, 1)
        lay.setColumnStretch(2, 1)
        return w

    def _extra_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(_lbl("For anything the other tabs don't cover, in Qt stylesheet form (like CSS). They come last, "
                           "so they win. Example, a thin line under every section title:", "sub", True))
        lay.addWidget(_lbl("QLabel#h2 { border-bottom: 1px solid #3a4452; padding-bottom: 2px; }", "muted"))
        self.extra_box = QPlainTextEdit()
        self.extra_box.textChanged.connect(lambda: self.set_extra(self.extra_box.toPlainText()))
        lay.addWidget(self.extra_box, 1)
        self.extra_note = _lbl("", "sub", True)
        lay.addWidget(self.extra_note)
        return w

    # ── Changes ─────────────────────────────────────────────────────────────

    def _remember(self):
        self.undo.append(copy.deepcopy(self.data))
        del self.undo[:-200]

    def _changed(self):
        self.restyle()
        self.fill()

    def role(self):
        return self.role_keys[max(0, self.role_list.currentRow())]

    def set_style(self, field, value):
        if self._quiet:
            return
        self._remember()
        key = self.role()
        st = self.data["styles"].setdefault(key, {})
        if value is None or look.ROLES[key][3].get(field, {"italic": False, "font": "text", "color": ""}.get(field)) \
                == value:
            st.pop(field, None)
        else:
            st[field] = value
        if not st:
            self.data["styles"].pop(key)
        self._changed()

    def _color_chosen(self, i):
        if i == len(self.color_choices):
            c = QColorDialog.getColor(QColor(ui_theme.palette().get(look.style(self.role())["color"], "#ffffff")),
                                      self, "Pick a color")
            if c.isValid():
                self.set_style("color", c.name())
            else:
                self.fill()
        else:
            self.set_style("color", self.color_choices[i])

    def reset_style(self):
        if self.role() in self.data["styles"]:
            self._remember()
            self.data["styles"].pop(self.role())
            self._changed()

    def set_color(self, key, color):
        self._remember()
        own = self.data["colors"].setdefault(self.theme, {})
        if color is None:
            own.pop(key, None)
        else:
            own[key] = color
        self._changed()

    def set_font(self, kind, qfont):
        if self._quiet:
            return
        self._remember()
        self.data["fonts"][kind] = qfont.family() if qfont is not None else ""
        self._changed()

    def set_spacing(self, key, v):
        if self._quiet:
            return
        self._remember()
        if v == look.SPACING[key][0]:
            self.data["spacing"].pop(key, None)
        else:
            self.data["spacing"][key] = v
        self._changed()

    def set_extra(self, text):
        if self._quiet or text == self.data["extra"]:
            return
        self._remember()
        self.data["extra"] = text
        self.restyle()
        self._show_extra_note()
        self._show_status()

    def _show_extra_note(self):
        text = self.data["extra"]
        if not text.strip():
            self.extra_note.setText("")
        elif look.rules_ok(text):
            self.extra_note.setText("These rules are written correctly and the game uses them.")
        else:
            self.extra_note.setText("NOT USED: something here isn't written the expected way (each rule is "
                                    "selector { name: value; }). The game ignores all of these rules until it is "
                                    "fixed, so one mistake can never undo the rest of the look.")

    def set_theme(self, theme):
        self.theme = theme
        _own_look(theme)
        self._changed()

    def do_undo(self):
        if self.undo:
            self.data = self.undo.pop()
            self._changed()

    def revert(self):
        self._remember()
        self.data = copy.deepcopy(self.saved)
        self._changed()

    def reset_all(self):
        self._remember()
        self.data = look.empty()
        self._changed()
        self.status.setText("Back to the game's own look. Save to use it in the game; Undo brings yours back.")

    def save(self):
        try:
            look.write(self.data)
        except OSError as e:
            QMessageBox.warning(self, "Look Editor", f"The look could not be saved:\n{e}")
            return
        self.saved = look.read()
        self.data = copy.deepcopy(self.saved)
        self._changed()

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open a look", look.HOME, "Look files (*.json)")
        if path:
            self._remember()
            self.data = look.read(path)
            self._changed()

    def save_copy(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save a copy of this look", os.path.join(look.HOME, "my look.json"),
                                              "Look files (*.json)")
        if not path:
            return
        if not path.lower().endswith(".json") or os.path.basename(path).lower() in GAME_FILES \
                or (os.path.exists(path) and not _is_look_file(path)):
            QMessageBox.warning(self, "Look Editor", "That file belongs to the game or isn't a look file, so it was "
                                "left alone. Pick a new name ending in .json.")
            return
        look.write(self.data, path)
        self.status.setText(f"Copy saved: {path}")

    # ── "Show me in the game" ───────────────────────────────────────────────

    def _find_toggled(self, on):
        if on:
            self._ask_find()
            self.find_timer.start(5000)
        else:
            self.find_timer.stop()
            self._stop_find()

    def _ask_find(self):
        try:
            with open(look.FIND_FILE, "w", encoding="utf-8") as f:
                json.dump({"style": self.role()}, f)
        except OSError:
            pass

    def _stop_find(self):
        try:
            os.remove(look.FIND_FILE)
        except OSError:
            pass

    def closeEvent(self, event):
        if self.data != self.saved:
            answer = QMessageBox.question(self, "Look Editor", "Save your changes before closing?",
                                          QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                                          | QMessageBox.StandardButton.Cancel)
            if answer == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if answer == QMessageBox.StandardButton.Save:
                self.save()
        self._stop_find()
        event.accept()

    # ── Showing it ──────────────────────────────────────────────────────────

    def restyle(self):
        """The preview, drawn with the edited look in the chosen theme (the editor's own controls keep the game's)."""
        old = settings._data.get("theme")
        settings._data["theme"] = self.theme
        look.use(self.data)
        try:
            sheet = ui_theme.stylesheet()
        finally:
            settings._data["theme"] = old
        self.preview.setStyleSheet(sheet)

    def _show_status(self):
        n = (len(self.data["styles"]) + sum(len(v) for v in self.data["colors"].values())
             + sum(1 for v in self.data["fonts"].values() if v) + len(self.data["spacing"])
             + (1 if self.data["extra"].strip() else 0))
        own = f"{n} change{'s' if n != 1 else ''} from the game's own look" if n else "The game's own look"
        unsaved = "  ·  NOT SAVED YET" if self.data != self.saved else "  ·  saved"
        self.status.setText(own + unsaved + f"  ·  {look.LOOK_FILE}")

    def fill(self):
        """Put the edited look into every control, without counting that as a change."""
        if self._quiet:
            return
        self._quiet = True
        try:
            look.use(self.data)
            key = self.role()
            st = look.style(key)
            _sel, name, where, _d = look.ROLES[key]
            self.role_title.setText(name + ("  (changed)" if key in self.data["styles"] else ""))
            self.role_where.setText(where + ".")
            self.size_box.setValue(st["size"])
            self.size_note.setText(f"= {settings['font_size'] + st['size']} px now")
            self.weight_box.setCurrentIndex(list(look.WEIGHTS).index(st["weight"]))
            self.italic_box.setChecked(st["italic"])
            self.font_box.setCurrentIndex(1 if st["font"] == "display" else 0)
            c = st["color"]
            if c in self.color_choices:
                self.color_box.setCurrentIndex(self.color_choices.index(c))
                self.color_box.setItemText(len(self.color_choices), "My own color...")
            else:
                self.color_box.setItemText(len(self.color_choices), f"My own color ({c})")
                self.color_box.setCurrentIndex(len(self.color_choices))
            if self.find_box.isChecked():
                self._ask_find()

            old = settings._data.get("theme")
            settings._data["theme"] = self.theme
            try:
                p = ui_theme.palette()
                color = p.get(c, c) or p["text"]
                ratio = ui_theme.contrast(color, p["card"])
                self.color_note.setText("" if ratio >= 4.5 else f"Hard to read on a panel ({ratio:.1f} to 1).")
                self.color_theme.setText(f"Colors of the {self.theme} theme")
                own = self.data["colors"].get(self.theme, {})
                for k, (btn, hexl, warn, back) in self.color_rows.items():
                    btn.show_color(p[k])
                    hexl.setText(p[k] + ("  (yours)" if k in own else ""))
                    back.setEnabled(k in own)
                    msg = ""
                    if k in ("text", "text2", "muted", "good", "warn", "bad", "info"):
                        worst = min(ui_theme.contrast(p[k], p[panel]) for panel in ("card", "card_alt", "bg0", "bg1"))
                        msg = "" if worst >= 4.5 else f"Hard to read ({worst:.1f} to 1)"
                    elif k in ("card", "card_alt", "bg0", "bg1"):
                        worst = min(ui_theme.contrast(p[t], p[k]) for t in ("text", "text2", "muted"))
                        msg = "" if worst >= 4.5 else f"Text hard to read on it ({worst:.1f} to 1)"
                    warn.setText(msg)
            finally:
                settings._data["theme"] = old
            for kind, (own_box, box) in self.font_pick.items():
                family = self.data["fonts"].get(kind, "")
                own_box.setChecked(not family)
                box.setEnabled(bool(family))
                box.setCurrentFont(QFont(family or ("Gridiron Display" if kind == "display" else "Gridiron Text")))
            for k, box in self.space_boxes.items():
                box.setValue(self.data["spacing"].get(k, look.SPACING[k][0]))
            if self.extra_box.toPlainText() != self.data["extra"]:
                self.extra_box.setPlainText(self.data["extra"])
            self._show_extra_note()
        finally:
            self._quiet = False
        self._show_status()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Gridiron GM Look Editor")
    app.setStyle("Fusion")
    _load_fonts()
    _own_look(settings["theme"])
    win = Editor()
    if "--check" in sys.argv:
        folder = sys.argv[-1] if sys.argv[-1] != "--check" else os.path.join(look.HOME, "check")
        os.makedirs(folder, exist_ok=True)
        win.role_list.setCurrentRow(list(look.ROLES).index("bandrole"))
        win.set_style("weight", 400)
        win.set_style("italic", True)
        win.show()
        app.processEvents()
        ok = win.grab().save(os.path.join(folder, "look-editor.png"))
        with open(os.path.join(folder, "look-editor.txt"), "w", encoding="utf-8") as f:
            f.write(f"look editor: picture {'saved' if ok else 'NOT saved'}, {len(win.data['styles'])} styles changed\n")
        win.data = copy.deepcopy(win.saved)            # a check never saves
        return 0 if ok else 1
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
