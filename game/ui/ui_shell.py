"""
ui_shell.py — the frame around every page: the sidebar, the band in the club's colors with its tabs,
and the search box. The window that holds them is in ui_main.py.
"""
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy,
                             QToolButton, QVBoxLayout, QWidget)

import inbox
import search
import ui_state
from menu_summary import _ordinal
from season import PHASE_TITLES, playoff_pairs, playoff_round_name
from settings import settings
from ui_menu import ShortLabel, icon, label
from ui_theme import RAINBOW, T, club_tint
from ui_widgets import ALIGN_RIGHT, TeamBadge, clear_layout, h_label, money

# group key, title, icon, [(screen key, title)]
NAV = [
    ("home", "Home", "home", [("home", "Overview"), ("inbox", "Inbox"), ("news", "News")]),
    ("team", "Team", "users", [("roster", "Roster"), ("depth", "Depth Chart"), ("tactics", "Tactics"),
                               ("gameplan", "Game Plan"), ("locker", "Locker Room"),
                               ("staff", "Staff")]),
    ("recruit", "Recruitment", "swap", [("players", "Players"), ("fa", "Free Agency"), ("trades", "Trades"),
                                        ("block", "Trading Block"), ("draft", "Draft")]),
    ("finance", "Finance", "cash", [("finances", "Finances"), ("capplan", "Cap Planner"), ("money", "League Money")]),
    ("league", "League", "trophy", [("standings", "Standings"), ("schedule", "Schedule"), ("game", "Game Center"),
                                    ("stats", "Stats"), ("teams", "Teams"), ("playoffs", "Playoffs"),
                                    ("history", "History")]),
]
GLOSSARY = ("help", "Help", "book", [("glossary", "Glossary")])
SHORT = {"recruit": "Recruit"}          # titles that fit under an icon
GROUPS = {g[0]: g for g in NAV + [GLOSSARY]}
GROUP_OF = {key: g[0] for g in GROUPS.values() for key, _ in g[3]}
TITLES = {key: title for g in GROUPS.values() for key, title in g[3]}


# ── Sidebar ───────────────────────────────────────────────────────────────────

class CountBadge(QLabel):
    """A small red count at the right end of a button. Hidden at zero."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("count")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.set(0)

    def set(self, n):
        self.n = n
        self.setText(str(n) if n < 100 else "99+")
        self.setVisible(n > 0)


class Sidebar(QFrame):
    """Every screen under five headings, or a slim strip of icons (Ctrl+B)."""

    WIDE, SLIM = 176, 62

    def __init__(self, on_open):
        super().__init__()
        self.setObjectName("sidebar")
        self.on_open = on_open
        self.last = {g: items[0][0] for g, _t, _i, items in GROUPS.values()}   # the page each heading reopens
        self.buttons, self.heads, self.badges = {}, {}, {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.full, self.slim = self._full(), self._slim()
        lay.addWidget(self.full, 1)
        lay.addWidget(self.slim, 1)
        self.set_collapsed(bool(ui_state.get("sidebar.slim", False)))

    def _full(self):
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        inner = QFrame()
        inner.setObjectName("sidebar")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 3, 0, 4)
        lay.setSpacing(0)
        for group, title, pic, items in NAV:
            head = QPushButton(title)
            head.setObjectName("navhead")
            head.setIcon(icon(pic))
            head.setIconSize(QSize(17, 17))
            head.clicked.connect(lambda _c=False, g=group: self.on_open(self.last[g]))
            lay.addWidget(head)
            for key, name in items:
                lay.addWidget(self._button(key, name))
        lay.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(inner)
        self.scroll = scroll
        outer.addWidget(scroll, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(0, 0, 0, 0)
        foot.setSpacing(0)
        fold = QPushButton("«")
        fold.setObjectName("ghost")
        fold.setToolTip("Shrink the sidebar to icons (Ctrl+B)")
        fold.clicked.connect(lambda: self.set_collapsed(True))
        foot.addWidget(fold)
        foot.addWidget(self._button("glossary", "Glossary", "navfoot"), 1)
        outer.addLayout(foot)
        return w

    def _button(self, key, name, kind="nav"):
        b = QPushButton(name)
        b.setObjectName(kind)
        b.setCheckable(True)
        b.clicked.connect(lambda _c=False, k=key: self.on_open(k))
        row = QHBoxLayout(b)
        row.setContentsMargins(0, 0, 10, 0)
        row.addStretch(1)
        self.badges[key] = CountBadge(b)
        row.addWidget(self.badges[key])
        self.buttons[key] = b
        return b

    def _slim(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(3, 5, 3, 4)
        lay.setSpacing(3)
        for group, title, pic, _items in NAV + [GLOSSARY]:
            if group == "help":
                lay.addStretch(1)
            b = QToolButton()
            b.setObjectName("rail")
            b.setText("Glossary" if group == "help" else SHORT.get(group, title))
            b.setIcon(icon(pic))
            b.setIconSize(QSize(20, 20))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setFixedSize(self.SLIM - 6, 50)
            b.clicked.connect(lambda _c=False, g=group: self.on_open(self.last[g]))
            badge = CountBadge(b)
            badge.move(self.SLIM - 27, 2)
            self.heads[group] = (b, badge)
            lay.addWidget(b)
        fold = QPushButton("»")
        fold.setObjectName("ghost")
        fold.setToolTip("Show the full sidebar (Ctrl+B)")
        fold.clicked.connect(lambda: self.set_collapsed(False))
        lay.addWidget(fold)
        return w

    def set_collapsed(self, on):
        self.collapsed = on
        self.full.setVisible(not on)
        self.slim.setVisible(on)
        self.setFixedWidth(self.SLIM if on else self.WIDE)
        ui_state.set("sidebar.slim", on)

    def toggle(self):
        self.set_collapsed(not self.collapsed)

    def mark(self, key):
        """Highlight the page being shown."""
        group = GROUP_OF.get(key)
        if group:
            self.last[group] = key
        for k, b in self.buttons.items():
            b.setChecked(k == key)
        for g, (b, _badge) in self.heads.items():
            b.setChecked(g == group)
        if key in self.buttons and group != "help":
            self.scroll.ensureWidgetVisible(self.buttons[key], 0, 30)

    def set_counts(self, counts):
        """How many things need a decision, by screen key."""
        for key, badge in self.badges.items():
            badge.set(counts.get(key, 0))
        for g, (_b, badge) in self.heads.items():
            badge.set(sum(counts.get(k, 0) for k, _ in GROUPS[g][3]))
            badge.adjustSize()


# ── Bands ─────────────────────────────────────────────────────────────────────

class TabStrip(QWidget):
    """Tabs along the bottom of a band."""

    def __init__(self, on_pick):
        super().__init__()
        self.on_pick = on_pick
        self.buttons = {}
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(1)

    def set_tabs(self, tabs):
        """tabs: [(key, title)]"""
        if list(self.buttons) == [k for k, _ in tabs]:
            return
        clear_layout(self.lay)
        self.buttons = {}
        for key, title in tabs:
            b = QPushButton(title.replace("&", "&&"))
            b.setObjectName("bandtab")
            b.setCheckable(True)
            b.clicked.connect(lambda _c=False, k=key: self.on_pick(k))
            self.lay.addWidget(b)
            self.buttons[key] = b

    def mark(self, key):
        for k, b in self.buttons.items():
            b.setChecked(k == key)


class Band(QFrame):
    """The strip at the top of every page: a badge, names, a few facts and the page's tabs."""

    def __init__(self, on_tab):
        super().__init__()
        self.setObjectName("band")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.top = QHBoxLayout()
        self.top.setContentsMargins(12, 8, 14, 5)
        self.top.setSpacing(12)
        lay.addLayout(self.top)
        row = QHBoxLayout()
        row.setContentsMargins(6, 0, 14, 0)
        row.setSpacing(16)
        self.tabs = TabStrip(on_tab)
        row.addWidget(self.tabs)
        self.note = ShortLabel("", "bandnote")
        self.note.setAlignment(ALIGN_RIGHT)
        row.addWidget(self.note, 1)
        lay.addLayout(row)

    def set_colors(self, colors):
        base = T("bg2")
        tint, line = (club_tint(colors[0]), colors[1]) if colors else (base, T("border"))
        self.setStyleSheet(
            f"QFrame#band {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0.3, stop:0 {tint}, "
            f"stop:0.7 {base}, stop:1 {base}); border: none; border-bottom: 2px solid {line}; }}")

    def fact(self, title, value, color=None, tip="", small="", under="", into=None):
        """One number on the right: its name above, the value (and a few words) below."""
        w = QWidget()
        col = QVBoxLayout(w)
        col.setContentsMargins(6, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(label(title, "bandcap", align=ALIGN_RIGHT))
        val = label(str(value) + (f" <span style='font-size:{settings['font_size'] - 1}px; color:{T('text2')}'>"
                                  f"{small}</span>" if small else ""), "bandvalue", color, ALIGN_RIGHT)
        val.setTextFormat(Qt.TextFormat.RichText)
        if color == RAINBOW:                       # a badge hugs its number; plain numbers line up on the right
            col.addWidget(val, 0, ALIGN_RIGHT)
        else:
            col.addWidget(val)
        if under:
            col.addWidget(label(under, "bandnote", align=ALIGN_RIGHT))
        if tip:
            w.setToolTip(tip)
        (self.top if into is None else into).addWidget(w)
        return val


def next_game(lg, abbr):
    """(name of the round, home, away) of the club's next match, or None."""
    if lg.phase == "playoffs":
        return next(((playoff_round_name(lg), h, a) for h, a in playoff_pairs(lg) if abbr in (h, a)), None)
    if lg.phase == "regular":
        for w in range(lg.week, len(lg.schedule)):
            for h, a in lg.schedule[w]:
                if abbr in (h, a):
                    return f"Week {w + 1}", h, a
    return None


class ClubBand(Band):
    """Your club, on every screen."""

    def refresh(self, lg):
        team = lg.user_team
        clear_layout(self.top)
        self.set_colors(team.colors)
        self.top.addWidget(TeamBadge(team, 46))
        names = QVBoxLayout()
        names.setSpacing(0)
        self.name = h_label(team.full_name, "bandname")
        names.addWidget(self.name)
        names.addWidget(ShortLabel(f"Head coach {team.coach.name} · {team.coach.off_scheme} offense · "
                                   f"{team.coach.def_scheme} defense", "bandrole"))
        self.top.addLayout(names, 1)
        rec = lg.standings.get(team.abbr)
        if rec:
            self.fact("Record", rec.wlt())
            conf, div = lg.division_of(team.abbr)
            place = [r.abbr for r in lg.division_standings(conf, div)].index(team.abbr) + 1
            self.fact(f"{conf} {div}", _ordinal(place), tip="Your place in the division.")
        nxt = next_game(lg, team.abbr)
        if nxt:
            _round, h, a = nxt
            opp = lg.teams[a if h == team.abbr else h]
            self.fact("Next game", f"{'vs' if h == team.abbr else '@'} {opp.abbr}",
                      small=lg.standings[opp.abbr].wlt(), tip=f"{'Home to' if h == team.abbr else 'Away at'} "
                                                             f"the {opp.full_name}.")
        ovr = team.overall
        rank = sum(1 for t in lg.teams.values() if t.overall > ovr) + 1
        self.fact("Team overall", lg.team_rating(team), small=f"#{rank}",
                  tip=f"{_ordinal(rank)} best roster in the league.")
        space = team.cap_space(lg.salary_cap)
        self.fact("Cap space", money(space), T("good") if space > 0 else T("bad"),
                  tip=f"Payroll {money(team.payroll)} against a limit of {money(team.cap_limit(lg.salary_cap))}.")
        gm = getattr(lg, "gm", None)
        if gm:
            conf = int(gm["confidence"])
            goal = (gm.get("expectation") or {}).get("label", "")
            self.fact("Owner", f"{conf}%", None if conf >= 60 else T("warn") if conf >= 35 else T("bad"),
                      tip="How happy the owner is with you." + (f" This season's goal: {goal}." if goal else ""))


# ── Decisions by screen ───────────────────────────────────────────────────────

def pending(lg):
    """{screen key: number of things to act on now}: the inbox, and offers waiting on the Trades screen."""
    now = [it for it in inbox.action_items(lg) if it["priority"] == 1]
    return {"inbox": len(now), "trades": sum(it["kind"] == "offer" for it in now)}


def when_text(lg):
    """What the season is up to, in a few words, under the week."""
    out = PHASE_TITLES.get(lg.phase, "")
    if lg.phase == "regular":
        left = settings["trade_deadline_week"] - lg.week
        if left == 1:
            out += " · Last week for trades"
        elif 1 < left <= 6:
            out += f" · Trade deadline in {left} weeks"
    return out


# ── Search ────────────────────────────────────────────────────────────────────

class SearchBox(QLineEdit):
    """
    Finds players, clubs, coaches, screens and glossary terms while you type (Ctrl+K).
    `make_index()` returns a search.Index, `on_pick(kind, key)` opens the choice. The list of results
    is a child of `host`, so the keyboard stays in the box.
    """

    ROWS = 9

    def __init__(self, host, make_index, on_pick):
        super().__init__()
        self.setObjectName("search")
        self.setPlaceholderText("Search players, clubs, screens…  (Ctrl+K)")
        self.setMinimumWidth(170)
        self.setMaximumWidth(430)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setClearButtonEnabled(True)
        self.addAction(icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        self.host, self.make_index, self.on_pick = host, make_index, on_pick
        self.index, self.hits, self.row = None, [], 0
        self.drop = QFrame(host)
        self.drop.setObjectName("results")
        self.drop.hide()
        self.list = QVBoxLayout(self.drop)
        self.list.setContentsMargins(4, 4, 4, 4)
        self.list.setSpacing(0)
        self.rows = []
        self.textChanged.connect(self._typed)

    def start(self):
        """Ctrl+K: put the cursor here."""
        self.setFocus()
        self.selectAll()

    def close_list(self):
        self.drop.hide()
        self.index = None                    # built again next time, so results are never stale

    def _typed(self, text):
        if not text.strip():
            self.close_list()
            return
        if self.index is None:
            self.index = self.make_index()
        self.hits = self.index.find(text, self.ROWS)
        self.row = 0
        clear_layout(self.list)
        self.rows = []
        for i, h in enumerate(self.hits):
            b = QPushButton()
            b.setObjectName("result")
            b.setCheckable(True)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setFixedHeight(40)
            lay = QHBoxLayout(b)
            lay.setContentsMargins(9, 2, 9, 2)
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(ShortLabel(h["title"], "strong"))
            if h["note"]:
                col.addWidget(ShortLabel(h["note"], "muted"))
            lay.addLayout(col, 1)
            lay.addWidget(label(search.LABELS[h["kind"]], "muted"))
            for lab in b.findChildren(QLabel):
                lab.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            b.clicked.connect(lambda _c=False, n=i: self.pick(n))
            self.list.addWidget(b)
            self.rows.append(b)
        if not self.hits:
            self.list.addWidget(label("Nothing matches. Try a last name, a club or a position with a club, "
                                      "such as WR BUF.", "muted"))
        self._mark()
        self._place()

    def _place(self):
        at = self.mapTo(self.host, self.rect().bottomLeft())
        height = 8 + (40 * len(self.hits) if self.hits else 28)
        self.drop.setGeometry(at.x(), at.y() + 3, max(self.width(), 470), height)
        self.drop.show()
        self.drop.raise_()

    def _mark(self):
        for i, b in enumerate(self.rows):
            b.setChecked(i == self.row)

    def step(self, by):
        if self.hits:
            self.row = (self.row + by) % len(self.hits)
            self._mark()

    def pick(self, n=None):
        n = self.row if n is None else n
        if not 0 <= n < len(self.hits):
            return
        h = self.hits[n]
        self.leave()
        self.on_pick(h["kind"], h["key"])

    def leave(self):
        self.hits = []
        self.clear()
        self.close_list()
        self.clearFocus()

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            self.step(1 if key == Qt.Key.Key_Down else -1)
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.pick()
        elif key == Qt.Key.Key_Escape:
            self.leave()
        else:
            super().keyPressEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.close_list()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        if self.text().strip() and not self.drop.isVisible():
            self._typed(self.text())
