"""
ui_customize.py — the Customize window: a club's city, nickname, two colors and logo, the game's own logo
and the main menu's picture. It changes how things look, never how they play.

Names and colors belong to the career (they are saved on each Team). Pictures are copied into the graphics
folder beside the game, so every career uses them. A club's three letters never change: the whole game
knows clubs by them.
"""
import re
from types import SimpleNamespace

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPen
from PyQt6.QtWidgets import (QApplication, QColorDialog, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
                             QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)

import ui_art
from league import TEAM_DATA
from ui_menu import LogoStrip, ShortLabel, label, panel
from ui_theme import GAP, PAGE, ROW, T, accent, club_tint, contrast, display_name
from ui_widgets import ALIGN_CENTER, DataTable, TeamBadge, cell, h_label, info

FILES = "Pictures (*.png *.jpg *.jpeg *.webp *.svg)"
QUICK = [("#0b2a5b", "#c8102e"), ("#14532d", "#fbc02d"), ("#1b1f27", "#f97316"), ("#7a1f2b", "#e5e7eb"),
         ("#0b7ea8", "#fff7d6"), ("#4b2a6b", "#e0c060"), ("#0f5e5a", "#f28c38"), ("#2b2b2b", "#c0c8d0")]
LONGEST = {"city": 20, "name": 18}
ORIGINAL = {abbr: (city, name, tuple(colors)) for divs in TEAM_DATA.values() for clubs in divs.values()
            for abbr, city, name, colors in clubs}


# ── The rules (no Qt) ─────────────────────────────────────────────────────────

def clean(text):
    """A name as it will be stored: single spaces, and none of the signs that would break formatted text."""
    return " ".join(re.sub(r"[<>&\x00-\x1f]", " ", text).split())


def problem(lg, drafts):
    """Why these changes can't be saved, or ""."""
    nicknames = {}
    for abbr, t in lg.teams.items():
        d = drafts.get(abbr) or {"city": t.city, "name": t.name}
        for key, word in (("city", "city"), ("name", "nickname")):
            if not d[key]:
                return f"{abbr} needs a {word}."
            if len(d[key]) > LONGEST[key]:
                return f"{d[key]} is too long: a {word} can have {LONGEST[key]} letters."
        other = nicknames.setdefault(d["name"].lower(), abbr)
        if other != abbr:
            return f"{other} and {abbr} are both called {d['name']}. Give one of them another nickname."
    return ""


def apply_look(lg, drafts):
    """Put the new names and colors on the clubs. Nothing else in the league is touched."""
    for abbr, d in drafts.items():
        t = lg.teams[abbr]
        t.city, t.name, t.colors = d["city"], d["name"], tuple(d["colors"])


def color_note(colors):
    """(does it work, what to say) about a club's two colors."""
    if contrast(*colors) < 1.35:
        return False, "The two colors look nearly the same. Pick a second color that stands out."
    if contrast("#ffffff", colors[0]) < 3:
        return False, "White letters are hard to read on this color. A darker main color works better."
    return True, "White letters are easy to read on this color."


# ── Pieces ────────────────────────────────────────────────────────────────────

class DropPicture(QLabel):
    """Shows a picture, and takes a new one dropped on it."""

    def __init__(self, size, on_file):
        super().__init__()
        self.on_file = on_file
        self.setFixedSize(size, size)
        self.setAlignment(ALIGN_CENTER)
        self.setAcceptDrops(True)
        self.setStyleSheet(f"border: 1px dashed {T('muted')}; border-radius: 6px; background: {T('bg2')};")

    @staticmethod
    def _file(event):
        urls = event.mimeData().urls()
        return urls[0].toLocalFile() if urls and urls[0].isLocalFile() else ""

    def dragEnterEvent(self, event):
        if self._file(event):
            event.acceptProposedAction()

    def dropEvent(self, event):
        path = self._file(event)
        if path:
            event.acceptProposedAction()
            self.on_file(path)


class FieldPreview(QWidget):
    """An end zone and a few players in the club's colors."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(112)
        self.club, self.name = ("#333333", "#cccccc"), ""

    def show_club(self, colors, name):
        self.club, self.name = tuple(colors), name
        self.update()

    def paintEvent(self, event):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        q.fillRect(QRectF(0, 0, w, h), QBrush(QColor(T("turf"))))
        zone = 46
        q.fillRect(QRectF(0, 0, zone, h), QBrush(QColor(self.club[0])))
        q.setPen(QPen(QColor(255, 255, 255, 150), 1.5))
        for x in range(zone, w, 58):
            q.drawLine(x, 0, x, h)
        f = QFont(display_name())
        f.setBold(True)
        f.setPixelSize(17 if len(self.name) < 10 else 12)
        q.setFont(f)
        q.setPen(QColor(self.club[1]))
        q.save()
        q.translate(0, h)
        q.rotate(-90)
        q.drawText(QRectF(0, 0, h, zone), int(ALIGN_CENTER.value), self.name.upper())
        q.restore()
        q.setBrush(QBrush(QColor(self.club[0])))
        q.setPen(QPen(QColor(self.club[1]), 2.2))
        for x, y in ((92, 0.2), (92, 0.4), (92, 0.6), (92, 0.8), (138, 0.5), (170, 0.32)):
            q.drawEllipse(QPointF(x, h * y), 8.5, 8.5)
        q.end()


class CustomizeDialog(QDialog):
    """From the main menu there is no league (lg None), and only the game's own pictures can change."""

    def __init__(self, main, lg=None):
        super().__init__(main if isinstance(main, QWidget) else None)
        self.setWindowTitle("Customize")
        self.setWindowIcon(ui_art.game_icon())
        self.resize(*((1220, 760) if lg else (760, 330)))
        self.lg = lg
        self.abbr = None
        self.drafts = {}                       # {club: {"city", "name", "colors"}}: names and colors to save
        self.pictures = {}                     # {(kind, name): path, or "" for the built-in one}
        root = QVBoxLayout(self)
        root.setContentsMargins(*PAGE)
        root.setSpacing(ROW)
        top = QHBoxLayout()
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addWidget(h_label("Customize", "h1"))
        words.addWidget(label("Changes only how things look. Your league and results stay the same." if lg else
                              "The game's own pictures. Open a career to change its clubs.", "sub"))
        top.addLayout(words, 1)
        if lg:
            self.reset_btn = QPushButton("Reset this team")
            self.reset_btn.setToolTip("Back to the name, colors and badge this club came with")
            self.reset_btn.clicked.connect(self._reset)
            top.addWidget(self.reset_btn)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        top.addWidget(cancel)
        save = QPushButton("Save changes")
        save.setObjectName("primary")
        save.clicked.connect(self._save)
        top.addWidget(save)
        root.addLayout(top)
        body = QHBoxLayout()
        body.setSpacing(GAP)
        game, menu = self._game_panel(), self._menu_panel()
        if lg:
            self.table = DataTable(["Team"], stretch=0, sortable=False)
            self.table.setFixedWidth(270)
            self.table.itemSelectionChanged.connect(self._picked)
            body.addWidget(self.table)
            middle = QVBoxLayout()
            middle.setSpacing(GAP)
            for box in (self._logo_panel(), self._color_panel(), self._name_panel()):
                middle.addWidget(box)
            middle.addWidget(menu, 1)
            body.addLayout(middle, 1)
            right = QVBoxLayout()
            right.setSpacing(GAP)
            right.addWidget(self._preview_panel())
            right.addWidget(game, 1)
            body.addLayout(right)
            self._fill_teams()
            self._select(lg.user_abbr if lg.user_abbr in lg.teams else next(iter(lg.teams)))
            self._picked()
        else:
            body.addWidget(menu, 1)
            body.addWidget(game)
        root.addLayout(body, 1)
        self._show_game()

    # ── Building ─────────────────────────────────────────────────────────────

    def _logo_panel(self):
        box, lay = panel("Team logo")
        row = QHBoxLayout()
        row.setSpacing(16)
        self.logo_pic = DropPicture(108, lambda path: self._use("logos", self.abbr, path))
        row.addWidget(self.logo_pic)
        col = QVBoxLayout()
        col.addStretch(1)
        col.addWidget(label("Drop a picture here", "strong"))
        note = label("PNG, JPG, WEBP or SVG. Square pictures with a clear background look best. "
                     "Every career uses the same logos.", "sub")
        note.setWordWrap(True)
        col.addWidget(note)
        col.addLayout(self._buttons("Use built-in badge", lambda: self._ask("logos", self.abbr),
                                    lambda: self._use("logos", self.abbr, "")))
        col.addStretch(1)
        row.addLayout(col, 1)
        lay.addLayout(row)
        return box

    def _buttons(self, back, choose_fn, back_fn):
        row = QHBoxLayout()
        choose = QPushButton("Choose picture…")
        choose.clicked.connect(lambda _c=False: choose_fn())
        row.addWidget(choose)
        other = QPushButton(back)
        other.setObjectName("ghost")
        other.clicked.connect(lambda _c=False: back_fn())
        row.addWidget(other)
        row.addStretch(1)
        return row

    def _color_panel(self):
        box, lay = panel("Team colors")
        grid = QGridLayout()
        grid.setHorizontalSpacing(GAP * 4)
        self.swatches, self.hexes = [], []
        for i, title in enumerate(("Main color", "Second color")):
            grid.addWidget(label(title, "muted"), 0, i)
            row = QHBoxLayout()
            swatch = QPushButton()
            swatch.setFixedSize(46, 30)
            swatch.setToolTip("Pick a color")
            swatch.setAccessibleName(f"Pick the {title.lower()}")
            swatch.clicked.connect(lambda _c=False, k=i: self._pick_color(k))
            row.addWidget(swatch)
            edit = QLineEdit()
            edit.setMaxLength(7)
            edit.setToolTip("A color code such as #4B2A6B")
            edit.textEdited.connect(lambda text, k=i: self._typed(k, text))
            row.addWidget(edit, 1)
            grid.addLayout(row, 1, i)
            self.swatches.append(swatch)
            self.hexes.append(edit)
        lay.addLayout(grid)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(label("Quick picks", "muted"))
        for a, b in QUICK:
            q = QPushButton()
            q.setFixedSize(38, 24)
            q.setStyleSheet(f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {a}, stop:0.5 {a}, "
                            f"stop:0.51 {b}, stop:1 {b}); border: 1px solid {T('border')}; border-radius: 4px;")
            q.setAccessibleName(f"Colors {a} and {b}")
            q.clicked.connect(lambda _c=False, c=(a, b): self._set_colors(c))
            row.addWidget(q)
        row.addStretch(1)
        lay.addLayout(row)
        self.color_lbl = label("")
        lay.addWidget(self.color_lbl)
        return box

    def _name_panel(self):
        box, lay = panel("Team name")
        grid = QGridLayout()
        grid.setHorizontalSpacing(GAP * 4)
        self.names = {}
        for i, (key, title) in enumerate((("city", "City"), ("name", "Nickname"))):
            grid.addWidget(label(title, "muted"), 0, i)
            edit = QLineEdit()
            edit.setMaxLength(LONGEST[key])
            edit.textEdited.connect(lambda text, k=key: self._named(k, text))
            grid.addWidget(edit, 1, i)
            self.names[key] = edit
        lay.addLayout(grid)
        self.code_lbl = label("", "muted")
        lay.addWidget(self.code_lbl)
        return box

    def _menu_panel(self):
        box, lay = panel("Main menu picture")
        self.menu_pic = LogoStrip(92, self.pictures.get(("game", "menu")))
        self.menu_pic.setMaximumWidth(420)
        lay.addWidget(self.menu_pic)
        note = label("The strip behind the game's name on the main menu. A wide picture works best.", "sub")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addLayout(self._buttons("Use default", lambda: self._ask("game", "menu"),
                                    lambda: self._use("game", "menu", "")))
        lay.addStretch(1)
        return box

    def _preview_panel(self):
        box, lay = panel("Preview")
        box.setFixedWidth(340)
        lay.setSpacing(ROW)
        self.band = QFrame()
        self.band.setObjectName("resultstrip")
        row = QHBoxLayout(self.band)
        row.setContentsMargins(12, 9, 12, 9)
        row.setSpacing(12)
        self.band_pic = QLabel()
        self.band_pic.setFixedSize(46, 46)
        row.addWidget(self.band_pic)
        words = QVBoxLayout()
        words.setSpacing(0)
        self.band_name, self.band_city = ShortLabel("", "h2"), ShortLabel("", "sub")
        words.addWidget(self.band_name)
        words.addWidget(self.band_city)
        row.addLayout(words, 1)
        lay.addWidget(self.band)
        row = QHBoxLayout()
        self.score_pic = QLabel()
        self.score_pic.setFixedSize(26, 26)
        self.score_name = label("", "strong")
        self.vs_name, self.vs_pic = label("", "strong"), TeamBadge(size=26)
        row.addWidget(self.score_pic)
        row.addWidget(self.score_name)
        row.addStretch(1)
        row.addWidget(label("27 – 20", "h2"))
        row.addStretch(1)
        row.addWidget(self.vs_name)
        row.addWidget(self.vs_pic)
        lay.addLayout(row)
        self.field = FieldPreview()
        lay.addWidget(self.field)
        return box

    def _game_panel(self):
        box, lay = panel("Game logo")
        box.setFixedWidth(340)
        row = QHBoxLayout()
        row.setSpacing(12)
        self.game_pic = DropPicture(84, lambda path: self._use("game", "logo", path))
        row.addWidget(self.game_pic)
        note = label("Drop a picture here. It shows on the main menu, the window and the taskbar.", "sub")
        note.setWordWrap(True)
        row.addWidget(note, 1)
        lay.addLayout(row)
        lay.addLayout(self._buttons("Use default", lambda: self._ask("game", "logo"),
                                    lambda: self._use("game", "logo", "")))
        row = QHBoxLayout()
        row.setSpacing(14)
        self.sizes = []
        for size in (72, 48, 32, 18):
            pic = QLabel()
            pic.setFixedSize(size, size)
            pic.setToolTip(f"{size} pixels wide")
            row.addWidget(pic, 0, Qt.AlignmentFlag.AlignBottom)
            self.sizes.append((pic, size))
        row.addStretch(1)
        lay.addLayout(row)
        lay.addStretch(1)
        return box

    # ── What is on the screen ────────────────────────────────────────────────

    def _look(self, abbr):
        """The club's names and colors with the changes made here so far."""
        t = self.lg.teams[abbr]
        return self.drafts.get(abbr) or {"city": t.city, "name": t.name, "colors": tuple(t.colors)}

    def _badge(self, abbr, size):
        colors, ratio = self._look(abbr)["colors"], max(1.0, self.devicePixelRatioF())
        path = self.pictures.get(("logos", abbr))
        if path is None:
            return ui_art.badge(abbr, colors, size, ratio)
        return (path and ui_art.picture(path, size, ratio)) or ui_art.disc(abbr, colors, size, ratio)

    def _edited(self, abbr):
        look = self._look(abbr)
        logo = self.pictures.get(("logos", abbr), ui_art.own("logos", abbr))
        return bool(logo) or (look["city"], look["name"], tuple(look["colors"])) != ORIGINAL.get(abbr)

    def _fill_teams(self):
        rows, keys = [], []
        for abbr in sorted(self.lg.teams, key=lambda a: (self._look(a)["city"], self._look(a)["name"])):
            look, edited = self._look(abbr), self._edited(abbr)
            rows.append([cell(f"{look['city']} {look['name']}" + ("  ·  edited" if edited else ""),
                              color=accent() if edited else None, icon=QIcon(self._badge(abbr, 20)))])
            keys.append(abbr)
        self.table.set_rows(rows, keys)

    def _select(self, abbr):
        row = next((r for r in range(self.table.rowCount()) if self.table.key_at(r) == abbr), 0)
        self.table.selectRow(row)

    def _picked(self):
        abbr = self.table.selected_key()
        if abbr is None or abbr == self.abbr:
            return
        self.abbr = abbr
        look = self._look(abbr)
        for key, edit in self.names.items():
            edit.setText(look[key])
        for edit, color in zip(self.hexes, look["colors"]):
            edit.setText(color.upper())
        self.code_lbl.setText(f"The letters {abbr} stay: schedules and tables know the club by them.")
        self._show_team()

    def _show_team(self):
        abbr, look = self.abbr, self._look(self.abbr)
        a, b = look["colors"]
        self.logo_pic.setPixmap(self._badge(abbr, 88))
        for swatch, color in zip(self.swatches, (a, b)):
            swatch.setStyleSheet(f"background: {color}; border: 1px solid {T('border')}; border-radius: 4px;")
        ok, text = color_note((a, b))
        self.color_lbl.setText(text)
        self.color_lbl.setStyleSheet(f"color: {T('good' if ok else 'warn')};")
        self.band.setStyleSheet(f"QFrame#resultstrip {{ background: {club_tint(a)}; border: none; "
                                f"border-bottom: 3px solid {b}; }}")
        self.band_pic.setPixmap(self._badge(abbr, 46))
        self.band_name.set_text(look["name"] or "Nickname")
        self.band_city.set_text(look["city"] or "City")
        self.score_pic.setPixmap(self._badge(abbr, 26))
        self.score_name.setText(abbr)
        t = self.lg.teams[abbr]
        rival = next(a for a in self.lg.structure[t.conference][t.division] if a != abbr)
        self.vs_name.setText(rival)
        self.vs_pic.set_team(SimpleNamespace(abbr=rival, colors=self._look(rival)["colors"]))
        self.field.show_club(look["colors"], look["name"])

    def _show_game(self):
        path, ratio = self.pictures.get(("game", "logo")), max(1.0, self.devicePixelRatioF())
        self.game_pic.setPixmap(ui_art.game_logo(66, ratio, path))
        for pic, size in self.sizes:
            pic.setPixmap(ui_art.game_logo(size, ratio, path))
        self.menu_pic.show_pictures(self.pictures.get(("game", "menu")), path)

    # ── Changes ──────────────────────────────────────────────────────────────

    def _change(self, **new):
        self.drafts[self.abbr] = {**self._look(self.abbr), **new}
        self._show_team()
        self._refresh_list()

    def _refresh_list(self):
        self.table.blockSignals(True)
        self._fill_teams()
        self._select(self.abbr)
        self.table.blockSignals(False)

    def _named(self, key, text):
        self._change(**{key: clean(text)})

    def _typed(self, k, text):
        text = text.strip().lower()
        text = text if text.startswith("#") else "#" + text
        if re.fullmatch(r"#[0-9a-f]{6}", text):
            colors = list(self._look(self.abbr)["colors"])
            colors[k] = text
            self._change(colors=tuple(colors))

    def _pick_color(self, k):
        colors = list(self._look(self.abbr)["colors"])
        picked = QColorDialog.getColor(QColor(colors[k]), self, "Pick a color")
        if picked.isValid():
            colors[k] = picked.name()
            self._set_colors(tuple(colors))

    def _set_colors(self, colors):
        for edit, color in zip(self.hexes, colors):
            edit.setText(color.upper())
        self._change(colors=tuple(colors))

    def _ask(self, kind, name):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a picture", "", FILES)
        if path:
            self._use(kind, name, path)

    def _use(self, kind, name, path):
        """Try out a picture ("" for the built-in one). It is copied when the changes are saved."""
        if path and not ui_art.is_picture(path):
            info(self, "Picture", "That file can't be read as a picture. PNG, JPG, WEBP and SVG files work.")
            return
        self.pictures[(kind, name)] = path
        if kind == "logos":
            self._show_team()
            self._refresh_list()
        else:
            self._show_game()

    def _reset(self):
        if self.abbr not in ORIGINAL:
            return
        city, name, colors = ORIGINAL[self.abbr]
        self.names["city"].setText(city)
        self.names["name"].setText(name)
        self.pictures[("logos", self.abbr)] = ""
        self._change(city=city, name=name)
        self._set_colors(colors)

    def _save(self):
        wrong = problem(self.lg, self.drafts) if self.lg else ""
        if wrong:
            info(self, "Customize", wrong)
            return
        try:
            for (kind, name), path in self.pictures.items():
                ui_art.set_own(kind, name, path)
        except OSError as e:
            info(self, "Customize", f"A picture could not be copied into the graphics folder:\n{e}")
            return
        if self.lg:
            apply_look(self.lg, self.drafts)
        icon, app = ui_art.game_icon(), QApplication.instance()
        if app is not None:
            app.setWindowIcon(icon)
        if self.parent() is not None:
            self.parent().window().setWindowIcon(icon)
        self.accept()
