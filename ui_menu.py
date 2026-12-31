"""
ui_menu.py — everything before a career is open: the main menu, New Career and Load Game.

The menu shows the newest save from its summary file (menu_summary.py), so it opens at once however
big the league is.
"""
import os
from types import SimpleNamespace

from PyQt6.QtCore import QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

import save_manager
import shortcut
import ui_art
from league import TEAM_DATA
from settings import settings
from ui_theme import GAP, ICON_DIR, PAGE, RAINBOW, ROW, T, accent, badge_css, club_tint, display_name, team_color
from ui_widgets import (ALIGN_CENTER, Card, DataTable, StatTile, TeamBadge, cell, clear_layout, confirm,
                        divider, h_label, info, money, ovr_cell, set_window_mode, team_cell)

ALIGN_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
LINE = 1                        # panels touch, with one line between them
SHORT, TALL = 760, 860          # window heights where the menu drops or adds rows


def icon(name):
    return QIcon(os.path.join(ICON_DIR, f"{name}.png"))


class ShortLabel(QLabel):
    """One line of text that ends in an ellipsis when it does not fit, with the full text on hover."""

    def __init__(self, text, name=""):
        super().__init__(text)
        self._full = text
        if name:
            self.setObjectName(name)
        self.setMinimumWidth(1)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def set_text(self, text):
        self._full = text
        self._fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        short = self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight, self.width())
        if short != self.text():
            self.setText(short)
            self.setToolTip(self._full if short != self._full else "")


def label(text, name="", color=None, align=None):
    lab = QLabel(text)
    if name:
        lab.setObjectName(name)
    if color:
        lab.setStyleSheet(badge_css(color) if color == RAINBOW else f"color: {color};")
    if align is not None:
        lab.setAlignment(align)
    return lab


def panel(title="", link="", on_link=None, margins=(12, 9, 12, 9)):
    """A flat box with a title and, on the right, a link. Returns (frame, layout)."""
    f = QFrame()
    f.setObjectName("panel")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(*margins)
    lay.setSpacing(4)
    if title:
        row = QHBoxLayout()
        row.addWidget(h_label(title, "h3"))
        row.addStretch(1)
        if link and on_link:
            b = QPushButton(link)
            b.setObjectName("link")
            b.clicked.connect(lambda _c=False: on_link())
            row.addWidget(b)
        elif link:
            row.addWidget(label(link, "muted"))
        lay.addLayout(row)
    return f, lay


class LogoStrip(QWidget):
    """The game's name on a strip of field, or on your own picture."""

    def __init__(self, height=92, menu=None, logo=None):
        """`menu` and `logo` are pictures to try out: "" for the built-in one, None for what is in use."""
        super().__init__()
        self.setFixedHeight(height)
        self.menu, self.logo = menu, logo
        self.show_pictures(menu, logo)

    def show_pictures(self, menu=None, logo=None):
        path = ui_art.own("game", "menu") if menu is None else menu
        self._back = QPixmap(path) if path else QPixmap()
        self._icon = ui_art.game_logo(112, 1.0, logo)
        self.update()

    def paintEvent(self, event):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        if not self._back.isNull() and self._back.width() and self._back.height():
            pw, ph = self._back.width(), self._back.height()
            k = max(w / pw, h / ph)                 # fill the strip, cutting off what does not fit
            q.drawPixmap(QRectF(0, 0, w, h), self._back,
                         QRectF((pw - w / k) / 2, (ph - h / k) / 2, w / k, h / k))
            shade = QLinearGradient(0, 0, w, 0)     # darker behind the name, so it stays readable
            shade.setColorAt(0, QColor(12, 16, 22, 190))
            shade.setColorAt(1, QColor(12, 16, 22, 120))
            q.fillRect(QRectF(0, 0, w, h), QBrush(shade))
        else:
            g = QLinearGradient(0, 0, 0, h)
            g.setColorAt(0, QColor(T("turf")))
            g.setColorAt(1, QColor(T("turf_dark")))
            q.fillRect(QRectF(0, 0, w, h), QBrush(g))
            q.setPen(QPen(QColor(255, 255, 255, 38), 1))
            for x in range(8, w, 12):
                if (x - 8) % 60:
                    q.drawLine(x, 0, x, 5)
                    q.drawLine(x, h - 5, x, h)
                else:
                    q.drawLine(x, 0, x, h)
        top = (h - 56) / 2
        q.drawPixmap(QRectF(14, top, 56, 56), self._icon, QRectF(self._icon.rect()))
        f = QFont(display_name())
        f.setPixelSize(29)
        f.setBold(True)
        q.setFont(f)
        q.setPen(QColor(0, 0, 0, 90))
        q.drawText(QRectF(83, 2, w - 84, h), int((Qt.AlignmentFlag.AlignVCenter).value), "Gridiron GM")
        q.setPen(QColor("#ffffff"))
        q.drawText(QRectF(82, 0, w - 84, h), int((Qt.AlignmentFlag.AlignVCenter).value), "Gridiron GM")
        q.end()


class ClubHero(QFrame):
    """The club you run in this save, on its own color."""

    def __init__(self, d, tall=True):
        super().__init__()
        club = d["club"]
        colors = d["teams"][club["abbr"]]["colors"]
        tint, base = club_tint(colors[0]), T("bg2")
        self.setObjectName("clubhero")
        self.setStyleSheet(
            f"QFrame#clubhero {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0.4, stop:0 {tint}, "
            f"stop:0.75 {base}, stop:1 {base}); border: none; border-bottom: 2px solid {colors[1]}; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 11, 14, 11)
        lay.setSpacing(9)
        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(badge(d, club["abbr"], 58))
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addStretch(1)
        names.addWidget(h_label(club["name"], "h1"))
        names.addWidget(label(f"{club['place']} in {club['division']}, {ordinal(club['roster_rank'])} best "
                              f"roster in the league", "sub"))
        names.addStretch(1)
        top.addLayout(names, 1)
        lay.addLayout(top)
        facts = QHBoxLayout()
        cap = club["cap_space"]
        for name, value, color in (
                ("Record", club["record"] or "0-0", None),
                ("Team overall", club["ovr"], team_color(club["ovr"])),
                ("Cap space", money(cap), None if cap >= 0 else T("bad")),
                ("Owner", "" if club["owner"] is None else f"{club['owner']}%", None)):
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(label(name, "caps", T("text2")))
            col.addWidget(label(str(value), "bigvalue", color))
            facts.addLayout(col, 1)
        col = QVBoxLayout()
        col.setSpacing(3)
        if club["last_five"]:
            col.addWidget(label("Last five" if len(club["last_five"]) > 1 else "Last game", "caps", T("text2")))
            marks = QHBoxLayout()
            marks.setSpacing(3)
            for r in club["last_five"]:
                m = label(r, align=ALIGN_CENTER)
                m.setFixedSize(24, 24)
                fill = {"W": T("go"), "L": "#b3423d"}.get(r, "#5b6675")
                m.setStyleSheet(f"background: {fill}; color: #ffffff; border-radius: 4px; font-weight: 700;")
                marks.addWidget(m)
            marks.addStretch(1)
            col.addLayout(marks)
        else:
            col.addWidget(label("Titles", "caps", T("text2")))
            col.addWidget(label(str(club["titles"]), "bigvalue"))
        facts.addLayout(col, 1)
        lay.addLayout(facts)


def ordinal(n):
    from menu_summary import _ordinal
    return _ordinal(n)


def badge(d, abbr, size):
    colors = d["teams"].get(abbr, {}).get("colors") or [T("bg2"), T("border")]
    return TeamBadge(SimpleNamespace(abbr=abbr, colors=colors), size)


def portrait(d, who, abbr, size):
    """The drawn face of a man in a save's summary, in his club's colors."""
    club = d["teams"].get(abbr)
    look = {"id": "", "jersey": "", "height": 0, "weight": 0, **who}
    if who.get("coach"):
        del look["id"]
    return ui_art.Face(SimpleNamespace(**look), SimpleNamespace(abbr=abbr, **club) if club else None, size,
                       coach=bool(who.get("coach")))


def color_of(name):
    return accent() if name == "accent" else T(name)


def headline_rows(d, count):
    """Headlines as widgets: what kind of story, the title, one line of detail and the club's badge."""
    out = []
    for h in d["headlines"][:count]:
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(11)
        who, club = h.get("who"), h["team"] in d["teams"]
        if who:
            lay.addWidget(portrait(d, who, h["team"], 38))
        elif club:
            lay.addWidget(badge(d, h["team"], 34))
        else:
            pic = QLabel()
            pic.setFixedSize(34, 34)
            pic.setPixmap(ui_art.game_logo(34, max(1.0, pic.devicePixelRatioF())))
            lay.addWidget(pic)
        text = QVBoxLayout()
        text.setSpacing(0)
        text.addStretch(1)
        text.addWidget(label(f"{h['label']} <span style='color:{T('muted')}'>· {h['week']}</span>", "kind",
                             color_of(h["color"])))
        text.addWidget(ShortLabel(h["title"], "story"))
        if h["detail"]:
            text.addWidget(ShortLabel(h["detail"], "muted"))
        text.addStretch(1)
        lay.addLayout(text, 1)
        if who and club:
            lay.addWidget(badge(d, h["team"], 24))
        out.append(row)
    return out


def person_rows(d, rows, show_team=True):
    out = []
    for r in rows:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(9)
        if r.get("who"):
            lay.addWidget(portrait(d, r["who"], r["team"], 32))
        text = QVBoxLayout()
        text.setSpacing(0)
        text.addStretch(1)
        name = r["name"] + (f"  <span style='color:{T('muted')}; font-weight:400'>{r['team']}</span>"
                            if show_team else "")
        text.addWidget(label(name, "strong"))
        text.addWidget(label(r["label"], "muted"))
        text.addStretch(1)
        lay.addLayout(text, 1)
        lay.addWidget(label(r["value"], "strong", align=ALIGN_RIGHT))
        out.append(w)
    return out


class MainMenu(QDialog):
    """
    First screen. `choice` is what was picked ("new", "load", "continue", "quit"), `path` the save to
    open, `club` the franchise to start with (from the welcome page) and `screen` the page to open.
    """
    lg = None                   # the Settings window asks its owner for a league; here there is none

    def __init__(self, parent=None):
        super().__init__(parent)
        settings.release_league()
        self.setWindowTitle("Gridiron GM")
        self.setWindowIcon(ui_art.game_icon())
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint
                            | Qt.WindowType.WindowCloseButtonHint)
        self.setObjectName("menu")
        self.resize(1440, 900)
        self.setMinimumSize(1080, 660)
        if settings["window_mode"] != "window":
            set_window_mode(self)
        self.choice = self.path = self.club = self.screen = None
        self.careers = save_manager.careers()
        self.saves = len(save_manager.list_saves())
        self.shown = 0
        self._reading = False
        self._size_class = None
        self.root = QHBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.root.setSpacing(LINE)
        self._build()

    # ── What to show ─────────────────────────────────────────────────────────

    @property
    def data(self):
        return self.careers[self.shown][1] if self.careers else None

    def show_career(self, i):
        self.shown = i
        self._build()

    def _read(self):
        """Read a save that has no summary file yet (made before the menu showed them)."""
        self._reading = False
        i = self.shown
        save = self.careers[i][0]
        data = save_manager.summary(save["path"], build=True)
        if data is None:
            self.careers.pop(i)
            self.shown = 0
        else:
            self.careers[i] = (save, data)
        self._build()

    def _height_class(self):
        h = self.height()
        return 0 if h < SHORT else 1 if h < TALL else 2

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._size_class is not None and self._height_class() != self._size_class:
            self._build()

    def _build(self):
        self._size_class = self._height_class()
        clear_layout(self.root)
        self.root.addWidget(self._side())
        if not self.careers:
            self.root.addWidget(self._welcome(), 1)
            return
        if self.data is None:
            box, lay = panel()
            lay.addStretch(1)
            lay.addWidget(label("Reading your latest save…", "h2", align=ALIGN_CENTER))
            lay.addWidget(label("Only the first time. After this the menu opens at once.", "muted",
                                align=ALIGN_CENTER))
            lay.addStretch(1)
            self.root.addWidget(box, 1)
            if not self._reading:
                self._reading = True
                QTimer.singleShot(80, self._read)
            return
        self.root.addWidget(self._league(), 1)

    # ── Left side ────────────────────────────────────────────────────────────

    def _side(self):
        side = QFrame()
        side.setObjectName("panel")
        side.setFixedWidth(302)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(LogoStrip())
        d = self.data
        if self.careers:
            go = self._row("Continue", "play", lambda: self._pick("continue"), "menugo",
                           f"{d['club']['nickname']}, {d['year']} {d['week']}" if d else "Latest save")
            go.setDefault(True)
            lay.addWidget(go)
        n = self.saves
        lay.addWidget(self._row("New career", "plus", lambda: self._pick("new")))
        load = self._row("Load game", "folder", lambda: self._pick("load"), note=str(n) if n else "")
        load.setEnabled(bool(n))
        lay.addWidget(load)
        if not self.careers and not save_manager.older_game():     # else the button is on the page
            lay.addWidget(self._row("Bring my careers over", "swap", self._bring_over))
        lay.addWidget(self._row("Settings", "sliders", self.open_settings))
        lay.addWidget(self._row("Customize", "brush", self.open_customize))
        if shortcut.available() and not shortcut.exists():
            lay.addWidget(self._row("Add desktop icon", "desktop", self._shortcut))
        lay.addWidget(self._row("Quit", "exit", lambda: self._pick("quit")))
        if d:
            self._side_info(lay, d)
        else:
            if not self.careers:
                lay.addWidget(self._first_steps())
            lay.addStretch(1)
        return side

    def _first_steps(self):
        box, col = panel("A week in the job")
        for text in ("Check your inbox for contracts, injuries and trade offers.",
                     "Set the depth chart and the game plan for Sunday.",
                     "Play the week, then see who earned his place.",
                     "In spring, re-sign, draft and rebuild for next year."):
            lab = label(text, "sub")
            lab.setWordWrap(True)
            col.addWidget(lab)
        return box

    def _row(self, text, icon_name, fn, name="menurow", note=""):
        b = QPushButton()
        b.setObjectName(name)
        b.setAccessibleName(text)
        inner = QHBoxLayout(b)
        inner.setContentsMargins(18, 0, 14, 0)
        inner.setSpacing(14)
        pic = QLabel()
        pic.setPixmap(icon(icon_name).pixmap(QSize(20, 20)))
        inner.addWidget(pic)
        if name == "menugo":
            b.setFixedHeight(58)
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addStretch(1)
            col.addWidget(label(text, "h2", "#ffffff"))
            col.addWidget(ShortLabel(note, "menunote"))
            col.addStretch(1)
            inner.addLayout(col, 1)
        else:
            b.setFixedHeight(42)
            inner.addWidget(label(text, "h3"), 1)
            if note:
                inner.addWidget(label(note, "muted"))
        for w in b.findChildren(QLabel):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        b.clicked.connect(lambda _c=False: fn())
        return b

    def _side_info(self, lay, d):
        size = self._size_class
        box, col = panel("Waiting for you", str(d["waiting"]["count"]) if d["waiting"]["count"] else "")
        items = d["waiting"]["items"][:(2, 4, 5)[size]]
        for it in items:
            row = QHBoxLayout()
            row.setSpacing(8)
            color = T("bad") if it["priority"] <= 1 else T("warn") if it["priority"] == 2 else accent()
            dot = QLabel()
            dot.setFixedSize(8, 8)
            dot.setStyleSheet(f"background: {color}; border-radius: 4px;")
            row.addWidget(dot)
            row.addWidget(ShortLabel(it["title"]), 1)
            col.addLayout(row)
        if not items:
            col.addWidget(label("Nothing. You are ready to play.", "sub"))
        lay.addWidget(box)
        lay.addWidget(divider())
        star = d["star"]
        if star:
            box, col = panel(star["title"])
            row = QHBoxLayout()
            row.setSpacing(10)
            if star.get("who"):
                row.addWidget(portrait(d, star["who"], d["club"]["abbr"], 46 if size else 28))
            row.addWidget(ShortLabel(star["name"], "h3"), 1)
            row.addWidget(label(star["pos"], "muted"))
            col.addLayout(row)
            tiles = QHBoxLayout()
            tiles.setSpacing(GAP)
            for value, name in star["stats"]:
                t = QFrame()
                t.setObjectName("fact")
                tl = QVBoxLayout(t)
                tl.setContentsMargins(4, 4, 4, 4)
                tl.setSpacing(0)
                tl.addWidget(label(value, "h2", align=ALIGN_CENTER))
                tl.addWidget(label(name, "muted", align=ALIGN_CENTER))
                tiles.addWidget(t, 1)
            col.addLayout(tiles)
            lay.addWidget(box)
            lay.addWidget(divider())
        rows = d["club_leaders"]["rows"][:(2, 4, 6)[size]]
        if rows:
            box, col = panel(f"Your team {d['club_leaders']['title']}")
            for w in person_rows(d, rows, show_team=False):
                col.addWidget(w, 1)
            lay.addWidget(box, 1)

    # ── The league in this save ──────────────────────────────────────────────

    def _league(self):
        d = self.data
        page = QWidget()
        page.setObjectName("lines")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(LINE)
        lay.addWidget(self._tabs())
        if d["scores"]["games"]:
            lay.addWidget(self._ticker(d))
        cols = QHBoxLayout()
        cols.setSpacing(LINE)
        left = QVBoxLayout()
        left.setSpacing(LINE)
        left.addWidget(ClubHero(d))
        news, col = panel("Headlines", "All news", lambda: self._open("news"))
        rows = headline_rows(d, (6, 8, 9)[self._size_class])
        for i, w in enumerate(rows):
            if i:
                col.addWidget(divider())
            col.addWidget(w, 1)
        if len(rows) < 6:
            col.addStretch(6 - len(rows))
        left.addWidget(news, 1)
        cols.addLayout(left, 3)
        right = QVBoxLayout()
        right.setSpacing(LINE)
        right.addWidget(self._next(d))
        leaders, col = panel(f"League {d['leaders']['title']}", "Stats", lambda: self._open("stats"))
        for w in person_rows(d, d["leaders"]["rows"][:(4, 6, 8)[self._size_class]]):
            col.addWidget(w, 1)
        right.addWidget(leaders, 1)
        right.addWidget(self._table(d))
        cols.addLayout(right, 2)
        lay.addLayout(cols, 1)
        return page

    def _tabs(self):
        bar = QFrame()
        bar.setObjectName("panel")
        bar.setFixedHeight(40)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(12, 0, 8, 0)
        lay.setSpacing(4)
        d = self.data
        lay.addWidget(h_label(f"{d['league']}, {d['year']} {d['week']}", "h3"))
        lay.addStretch(1)
        if len(self.careers) > 1:
            for i, (save, data) in enumerate(self.careers):
                b = QPushButton(data["club"]["nickname"] if data else save["file"].replace(".gsav", ""))
                b.setObjectName("chipbtn")
                b.setCheckable(True)
                b.setChecked(i == self.shown)
                b.setToolTip(f"Show this career ({save['file']})")
                b.clicked.connect(lambda _c=False, n=i: self.show_career(n))
                lay.addWidget(b)
        else:
            lay.addWidget(label(f"Saved {d['meta'].get('saved', '')}", "muted"))
        return bar

    def _ticker(self, d):
        strip = QWidget()
        lay = QHBoxLayout(strip)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(LINE)
        for g in d["scores"]["games"][:6]:
            box = QFrame()
            box.setObjectName("panel")
            box.setToolTip(d["scores"]["title"])
            grid = QGridLayout(box)
            grid.setContentsMargins(10, 5, 10, 5)
            grid.setSpacing(3)
            for r, side in enumerate(("away", "home")):
                other = "home" if side == "away" else "away"
                score, theirs = g[f"{side}_score"], g[f"{other}_score"]
                won = score is not None and score > theirs
                grid.addWidget(badge(d, g[side], 20), r, 0)
                grid.addWidget(label(g[side], "strong" if won or score is None else "sub"), r, 1)
                grid.addWidget(label("" if score is None else str(score), "strong" if won else "sub",
                                     align=ALIGN_RIGHT), r, 2)
            grid.setColumnStretch(1, 1)
            lay.addWidget(box, 1)
        return strip

    def _next(self, d):
        nxt = d["next"]
        if not nxt:
            box, col = panel("Next step")
            col.addWidget(label(d["next_step"], "h2"))
            col.addWidget(label(f"{d['year']} season, {d['week']}", "sub"))
            return box
        box, col = panel("Next match", f"Week {nxt['week']}, {'home' if nxt['home'] else 'away'}")
        me = d["club"]
        row = QHBoxLayout()
        sides = [(me["abbr"], me["nickname"], me["record"], nxt["my_ovr"]),
                 (nxt["opponent"], d["teams"][nxt["opponent"]]["name"], nxt["record"], nxt["ovr"])]
        if nxt["home"]:
            sides.reverse()                         # visitors first, as on every scoreboard
        for i, (abbr, name, record, ovr) in enumerate(sides):
            if i:
                row.addWidget(label("at", "h2", T("muted"), ALIGN_CENTER))
            side = QVBoxLayout()
            side.setSpacing(1)
            mid = QHBoxLayout()
            mid.addStretch(1)
            mid.addWidget(badge(d, abbr, 50))
            mid.addStretch(1)
            side.addLayout(mid)
            side.addWidget(label(name, "strong", align=ALIGN_CENTER))
            side.addWidget(label(f"{record}, {ovr} OVR", "muted", align=ALIGN_CENTER))
            row.addLayout(side, 1)
        col.addLayout(row)
        return box

    def _table(self, d):
        box, col = panel(d["club"]["division"], "Standings", lambda: self._open("standings"))
        t = DataTable(["Team", "Record", "Diff", "Strk"], stretch=0, sortable=False)
        t.optional = (("Strk",), ("Diff",))
        rows = []
        for r in d["table"]:
            mine = r["abbr"] == d["club"]["abbr"]
            rows.append([cell(d["teams"][r["abbr"]]["city"], bold=mine, color=accent() if mine else None),
                         cell(r["record"], align=ALIGN_CENTER),
                         cell(f"{r['diff']:+d}" if r["diff"] else "0", r["diff"],
                              color=T("good") if r["diff"] > 0 else T("bad") if r["diff"] < 0 else None),
                         cell(r["streak"], align=ALIGN_CENTER)])
        t.set_rows(rows)
        t.fit_height()
        col.addWidget(t)
        return box

    # ── No careers yet ───────────────────────────────────────────────────────

    def _welcome(self):
        page = QWidget()
        page.setObjectName("lines")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(LINE)
        head, col = panel(margins=(16, 14, 16, 14))
        col.addWidget(h_label("Pick a franchise to run", "h1"))
        text = label("You are the general manager: build the roster, hire the staff, set the plan, then live "
                     "with the results. Choose a club to see its new league, or press New career.", "sub")
        text.setWordWrap(True)
        col.addWidget(text)
        older = save_manager.older_game()
        if older:
            row = QHBoxLayout()
            b = QPushButton("Bring my careers over")
            b.setObjectName("primary")
            b.clicked.connect(lambda _c=False: self._bring_over(older))
            row.addWidget(b)
            row.addWidget(label("There are careers in the game folder this app was made in.", "sub"), 1)
            col.addLayout(row)
        lay.addWidget(head)
        grid = QGridLayout()
        grid.setSpacing(LINE)
        for r, (conf, divs) in enumerate(TEAM_DATA.items()):
            for c, (div, clubs) in enumerate(divs.items()):
                box, col = panel(f"{conf} {div}")
                for abbr, city, name, colors in clubs:
                    b = QPushButton()
                    b.setObjectName("clubpick")
                    b.setAccessibleName(f"{city} {name}")
                    row = QHBoxLayout(b)
                    row.setContentsMargins(6, 4, 6, 4)
                    row.setSpacing(10)
                    row.addWidget(TeamBadge(SimpleNamespace(abbr=abbr, colors=colors), 40))
                    names = QVBoxLayout()
                    names.setSpacing(0)
                    names.addStretch(1)
                    names.addWidget(label(name, "h3"))
                    names.addWidget(label(city, "muted"))
                    names.addStretch(1)
                    row.addLayout(names, 1)
                    for w in b.findChildren(QLabel):
                        w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                    b.setMinimumHeight(52)
                    b.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
                    b.clicked.connect(lambda _c=False, a=abbr: self._start_with(a))
                    col.addWidget(b, 1)
                grid.addWidget(box, r, c)
        lay.addLayout(grid, 1)
        return page

    # ── Actions ──────────────────────────────────────────────────────────────

    def _pick(self, key):
        self.choice = key
        if key == "continue":
            self.path = self.careers[self.shown][0]["path"]
        self.accept()

    def _open(self, screen):
        """Continue this save, straight to one of its screens."""
        self.screen = screen
        self._pick("continue")

    def _start_with(self, abbr):
        self.club = abbr
        self._pick("new")

    def _bring_over(self, folder=None):
        """Copy the careers of another copy of the game (the Play.bat version, an earlier app) into this one."""
        folder = folder or QFileDialog.getExistingDirectory(self, "Choose your other Gridiron GM folder")
        if not folder:
            return
        try:
            n = save_manager.bring_over(folder)
        except OSError as problem:
            info(self, "Bring my careers over", f"Some files could not be copied:\n{problem}\n\n"
                                                "The other folder was not changed.")
        else:
            if n is None:
                info(self, "Bring my careers over", "There are no careers in that folder. Choose the folder that has "
                                                    "Play.bat, or an earlier app folder.")
                return
        self.careers, self.saves, self.shown = save_manager.careers(), len(save_manager.list_saves()), 0
        self._build()

    def _shortcut(self):
        problem = shortcut.create()
        if problem:
            info(self, "Desktop icon", f"The icon could not be made:\n{problem}\n\nPlay.bat still starts the game.")
        else:
            info(self, "Desktop icon", "Done. Double-click Gridiron GM on your desktop to play.")
        self._build()

    def open_settings(self):
        from ui_dialogs import SettingsDialog
        SettingsDialog(self).exec()

    def open_customize(self):
        from ui_customize import CustomizeDialog
        if CustomizeDialog(self).exec():
            self.apply_theme()

    def apply_theme(self):
        from ui_main import apply_palette
        app = QApplication.instance()
        if app is not None:
            apply_palette(app)
        self._build()


# ── New career ────────────────────────────────────────────────────────────────

class NewGameDialog(QDialog):
    def __init__(self, parent=None, club=None):
        super().__init__(parent)
        self.setWindowTitle("Gridiron GM — New Career")
        self.setWindowIcon(ui_art.game_icon())
        self.resize(1240, 800)
        self.league = None
        self.selected = None
        self.wanted = club
        root = QVBoxLayout(self)
        root.setContentsMargins(*PAGE)
        root.setSpacing(ROW)
        top = QHBoxLayout()
        top.setSpacing(ROW)
        top.addWidget(h_label("New career", "h1"))
        top.addStretch(1)
        top.addWidget(QLabel("League name:"))
        self.name_edit = QLineEdit("Gridiron Football League")
        self.name_edit.setMinimumWidth(280)
        top.addWidget(self.name_edit)
        regen = QPushButton("New set of players")
        regen.setToolTip("Every league is made from scratch: new players, coaches and owners in the same 32 clubs.")
        regen.clicked.connect(self.generate)
        top.addWidget(regen)
        root.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(GAP)
        self.table = DataTable(["Team", "Conf", "Div", "OVR", "OFF", "DEF", "Coach Scheme",
                                "Cap Space"], stretch=0)
        self.table.itemSelectionChanged.connect(self._selected)
        self.table.on_activate = lambda abbr: self._choose(abbr)
        body.addWidget(self.table, 3)
        self.preview = QVBoxLayout()
        self.preview.setSpacing(GAP)
        side = QWidget()
        side.setMinimumWidth(400)
        side.setLayout(self.preview)
        self.preview.setContentsMargins(0, 0, 0, 0)
        body.addWidget(side, 2)
        root.addLayout(body, 1)

        row = QHBoxLayout()
        note = QLabel("Styles of play change on their own over the seasons, with the draft classes, coaches and "
                      "rule changes of your league.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        row.addWidget(note, 1)
        cancel = QPushButton("Back")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        self.start_btn = QPushButton("Start career")
        self.start_btn.setObjectName("go")
        self.start_btn.setMinimumWidth(180)
        self.start_btn.setEnabled(False)
        self.start_btn.clicked.connect(self._start)
        row.addWidget(self.start_btn)
        root.addLayout(row)
        self.generate()

    def generate(self, *_):
        from worldgen import new_league
        keep = self.selected or self.wanted
        self.league = new_league(self.name_edit.text().strip() or "Gridiron Football League")
        lg = self.league
        rows, keys = [], []
        sc = lg.unit_scale()
        for t in lg.team_list():
            u = t.unit_ratings()
            rows.append([t.full_name, t.conference, t.division, team_cell(u["OVR"], "OVR", sc),
                         team_cell(u["OFF"], "OFF", sc), team_cell(u["DEF"], "DEF", sc),
                         t.coach.off_scheme, cell(money(t.cap_space(lg.salary_cap)),
                                                  t.cap_space(lg.salary_cap))])
            keys.append(t.abbr)
        self.selected = None
        self.start_btn.setEnabled(False)
        self.table.set_rows(rows, keys)
        for r in range(len(keys)):
            if self.table.key_at(r) == (keep or keys[0]):
                self.table.selectRow(r)
                self.table.scrollToItem(self.table.item(r, 0))
        self._show(keep or keys[0])

    def _selected(self):
        abbr = self.table.selected_key()
        if abbr and abbr != self.selected:
            self._show(abbr)

    def _show(self, abbr):
        lg = self.league
        t = lg.teams[abbr]
        self.selected = abbr
        self.start_btn.setEnabled(True)
        self.start_btn.setText(f"Start with the {t.name}")
        ranks = sorted(lg.teams.values(), key=lambda x: -x.unit_ratings()["OVR"])
        rank = ranks.index(t) + 1
        if rank <= 6:
            outlook = "Title contender. The owner expects a deep playoff run."
        elif rank <= 14:
            outlook = "Playoff hopeful. A wild card is the least they expect."
        elif rank <= 24:
            outlook = "Middle of the pack. Build towards contention."
        else:
            outlook = "Rebuilding. Develop youth and stockpile talent."
        clear_layout(self.preview)
        hero = QFrame()
        hero.setObjectName("clubhero")
        hero.setStyleSheet(
            f"QFrame#clubhero {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 "
            f"{club_tint(t.colors[0])}, stop:0.8 {T('bg2')}); border: none; "
            f"border-bottom: 2px solid {t.colors[1]}; }}")
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(12, 10, 12, 10)
        hl.setSpacing(12)
        hl.addWidget(TeamBadge(t, 56))
        names = QVBoxLayout()
        names.setSpacing(1)
        names.addWidget(h_label(t.full_name, "h1"))
        line = QLabel(f"{ordinal(rank)} best roster. {outlook}")
        line.setObjectName("sub")
        line.setWordWrap(True)
        names.addWidget(line)
        hl.addLayout(names, 1)
        self.preview.addWidget(hero)
        tiles = QHBoxLayout()
        tiles.setSpacing(GAP)
        for name, unit in (("Offense", "OFF"), ("Defense", "DEF"), ("Special teams", "ST")):
            v = lg.team_rating(t, unit)
            tile = StatTile(name, v)
            tile.set(v, color=team_color(v))
            tiles.addWidget(tile)
        tiles.addWidget(StatTile("Cap space", money(t.cap_space(lg.salary_cap))))
        self.preview.addLayout(tiles)
        c = t.coach
        people = Card("Who you work with")
        lines = [("Head coach", f"{c.name}, {c.off_scheme} offense and {c.def_scheme} defense")]
        owner = getattr(t, "owner", None)
        if owner is not None:
            lines.append(("Owner", owner.name))
        for who, text in lines:
            lab = QLabel(f"<span style='color:{T('muted')}'>{who}</span>&nbsp; {text}")
            lab.setTextFormat(Qt.TextFormat.RichText)
            lab.setWordWrap(True)
            people.add(lab)
        self.preview.addWidget(people)
        stars = Card("Best players")
        tab = DataTable(["Player", "Pos", "Age", "OVR"], stretch=0, sortable=False)
        best = sorted(t.roster, key=lambda p: -p.ovr)[:14]
        tab.set_rows([[p.name, cell(p.position, align=ALIGN_CENTER), p.age, ovr_cell(p.ovr)] for p in best])
        stars.add(tab, 1)
        self.preview.addWidget(stars, 1)

    def _choose(self, abbr):
        self._show(abbr)
        self._start()

    def _start(self):
        if not self.selected:
            return
        lg = self.league
        lg.name = self.name_edit.text().strip() or lg.name
        lg.user_abbr = self.selected
        from season import default_tactics
        lg.user_team.tactics = default_tactics()
        lg.add_news("League", f"You have taken charge of the {lg.user_team.full_name}. "
                              f"Good luck, Coach.", lg.user_abbr)
        self.accept()


# ── Load game ─────────────────────────────────────────────────────────────────

class LoadDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Gridiron GM — Load Game")
        self.setWindowIcon(ui_art.game_icon())
        self.resize(1240, 720)
        self.path = None
        root = QVBoxLayout(self)
        root.setContentsMargins(*PAGE)
        root.setSpacing(ROW)
        root.addWidget(h_label("Load game", "h1"))
        body = QHBoxLayout()
        body.setSpacing(GAP)
        self.table = DataTable(["Save", "Team", "Season", "Phase", "Record", "Saved", "Type"], stretch=0)
        self.table.on_activate = self._load_key
        self.table.itemSelectionChanged.connect(self._selected)
        body.addWidget(self.table, 3)
        side = QWidget()
        side.setMinimumWidth(400)
        self.preview = QVBoxLayout(side)
        self.preview.setContentsMargins(0, 0, 0, 0)
        self.preview.setSpacing(GAP)
        body.addWidget(side, 2)
        root.addLayout(body, 1)
        row = QHBoxLayout()
        self.del_btn = QPushButton("Delete")
        self.del_btn.setObjectName("danger")
        self.del_btn.clicked.connect(self._delete)
        row.addWidget(self.del_btn)
        row.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        self.load_btn = QPushButton("Load")
        self.load_btn.setObjectName("go")
        self.load_btn.setMinimumWidth(140)
        self.load_btn.clicked.connect(lambda: self._load_key(self.table.selected_key()))
        row.addWidget(self.load_btn)
        root.addLayout(row)
        self.refresh()

    def refresh(self):
        rows, keys = [], []
        for s in save_manager.list_saves():
            m = save_manager.read_meta(s["path"])
            rows.append(["Autosave" if s["auto"] else s["file"].replace(".gsav", ""), m.get("team", "?"), m.get("year", ""),
                         m.get("phase", ""), m.get("record", ""),
                         cell(m.get("saved", ""), s["modified"]), "Auto" if s["auto"] else "Manual"])
            keys.append(s["path"])
        self.table.set_rows(rows, keys)
        if keys:
            self.table.selectRow(0)
        self._selected()

    def _selected(self):
        path = self.table.selected_key()
        self.load_btn.setEnabled(bool(path))
        self.del_btn.setEnabled(bool(path))
        clear_layout(self.preview)
        d = save_manager.summary(path) if path else None
        box, col = panel()
        if d is None:
            text = label("This save is from an older version of the game. It loads as usual, and shows its news "
                         "here after you save it again." if path else "No saved careers yet.", "sub")
            text.setWordWrap(True)
            col.addWidget(text)
            col.addStretch(1)
            self.preview.addWidget(box, 1)
            return
        self.preview.addWidget(ClubHero(d))
        col.addWidget(h_label("Headlines", "h3"))
        for i, w in enumerate(headline_rows(d, 7)):
            if i:
                col.addWidget(divider())
            col.addWidget(w)
        col.addStretch(1)
        self.preview.addWidget(box, 1)

    def _load_key(self, path):
        if path:
            self.path = path
            self.accept()

    def _delete(self):
        path = self.table.selected_key()
        if path and confirm(self, "Delete save", "Delete this save file permanently?", always=True):
            save_manager.delete(path)
            self.refresh()
