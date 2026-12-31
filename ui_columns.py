"""
ui_columns.py — every column a player table can show, for the column chooser.

The Roster, Players and Free Agency tables each start from a preset view (Overview, Growth...) and the user can
add any column listed here, take columns away and put them in any order. A column is (label, group, maker):
maker(p, ctx) returns a table cell. ctx (see Context) carries the league, the user's club and the scouting
level, so another club's player is shown as the user's scouts see him. UI only; the sim never reads this.
"""
from collections import Counter

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTreeWidget, QTreeWidgetItem,
                             QVBoxLayout, QWidget)

import grades
import homework
import injuries as inj_mod
import tenders
import ui_state
from contracts import market_value
from ratings import ATTRIBUTES, POSITIONS
from settings import settings
from stats import (comp_pct, passer_rating, scrimmage_yards, summary_line, total_tackles, total_td, ypc, ypr)
from ui_art import badge_icon, face_icon
from ui_theme import GAP, PAGE, T, morale_color
from ui_widgets import (attr_cell, cell, fit_cell, form_cell, money, ovr_cell, personality, pot_cell, speed_cell,
                        trend_cell)


class Context:
    """What a column needs to know besides the player."""

    def __init__(self, lg, faces=False, rating=None):
        self.lg = lg
        self.user = lg.user_team
        self.scouting = self.user.scouting if self.user else 10
        self.show = settings["show_ca_number"]
        self.cap = lg.salary_cap
        self.faces = faces            # pictures beside the names (too slow for the 1,500 rows of Players)
        self.rating = rating          # p -> the OVR to show, when a screen has its own rule
        self._career = {}

    def club(self, p):
        return self.lg.teams.get(p.team) if p.team else None

    def ovr(self, p):
        """Your own men as they are, everybody else as your scouts see him (the same rule as his profile)."""
        if self.rating is not None:
            return self.rating(p)
        return p.ovr if p.team and p.team == self.lg.user_abbr else p.scouted_ovr(self.scouting)

    def career(self, p):
        """His career stat line, this season included while it is being played."""
        got = self._career.get(p.id)
        if got is None:
            got = Counter()
            for s in p.career.values():
                got.update(s.get("stats") or {})
            if self.lg.year not in p.career and p.season_stats.get("gp"):
                got.update(p.season_stats)
            self._career[p.id] = got
        return got


def skills_known(p):
    """A rookie no club has signed has no pro film: his skills stay hidden, as on the card and the draft board."""
    return p.years_pro > 0 or p.team is not None


def status_of(lg, p):
    """(what to know about him now, its color)."""
    status, col = "", None
    if p.injury:
        status, col = f"{p.injury['name']} ({max(0, p.injury['weeks'])}w)", T("bad")
    elif p.recovery:
        status, col = f"{inj_mod.stage(p)}: {p.recovery['name'].lower()}", T("warn")
    if p.ir:
        return "IR" + (f" · {status}" if status else ""), T("bad")
    if p.waived:
        return "On waivers", T("warn")
    if p.ps:
        return "Practice squad", T("muted")
    if not status and p.id in lg.expiring:
        return "Expiring", T("warn")
    if not status and p.tender:
        return tenders.tag_word(p), None
    if not status and p.on_rookie_deal:
        return "Rookie deal", None
    return status, col


def _name(p, c):
    mine = p.team == c.lg.user_abbr
    return cell(p.name, bold=mine and p.grade >= 85, icon=face_icon(p, c.club(p)) if c.faces else None)


def _team(p, c):
    club = c.club(p)
    return cell(p.team, icon=badge_icon(club)) if club else "FA"


def _drafted(p, c):
    d = p.draft
    if not d:
        return cell("Undrafted", 9999)
    return cell(f"{d['year']} R{d['round']} #{d['pick']}", d["year"] * 1000 + d["round"] * 100 + d["pick"] % 100)


def _status(p, c):
    text, col = status_of(c.lg, p)
    return cell(text, color=col)


def _injury(p, c):
    if p.injury:
        return cell(f"{p.injury['name']} ({max(0, p.injury['weeks'])}w)", p.injury["weeks"], color=T("bad"))
    if p.recovery:
        return cell(p.recovery["name"], 0, color=T("warn"))
    return cell("", -1)


def _grade(st):
    if not st["grade_n"]:
        return cell("—", 0)
    g = grades.grade_of(st)
    return cell(f"{g:.1f}", g)


def _f1(v):
    return cell(f"{v:.1f}", v)


def _season(fn):
    return lambda p, c: fn(p.season_stats)


def _careers(fn):
    return lambda p, c: fn(c.career(p))


def _awards(p, c):
    n = sum(1 for _y, a in p.awards if a not in ("Champion", "All-Pro"))
    return cell(n or "", n)


def _count(name):
    def made(p, c):
        n = sum(1 for _y, a in p.awards if a == name)
        return cell(n or "", n)
    return made


def _cap_share(p, c):
    share = 100.0 * p.salary / max(1, c.cap) if p.contract else 0.0
    return cell(f"{share:.1f}%" if p.contract else "—", share)


def _value_cost(p, c):
    if not p.contract or not p.salary:
        return cell("—", 0)
    v = market_value(p, c.cap) / p.salary
    return cell(f"{v:.2f}x", v, color=T("good") if v >= 1.2 else T("bad") if v < 0.8 else None)


def _role(p, c):
    role, rv = p.best_role
    return cell(f"{role} {rv}", rv)


def _durability(p, c):
    return attr_cell(p.attrs.get("injury_resistance", 50)) if skills_known(p) else cell("—", 0)


# (label, group, maker). Labels are what the header shows and what the glossary explains.
COLUMNS = [
    ("Name", "Player", _name),
    ("#", "Player", lambda p, c: p.jersey),
    ("Pos", "Player", lambda p, c: cell(p.position, POSITIONS.index(p.position))),
    ("Team", "Player", _team),
    ("Age", "Player", lambda p, c: p.age),
    ("Ht", "Player", lambda p, c: cell(p.height_str, p.height)),
    ("Wt", "Player", lambda p, c: p.weight),
    ("Exp", "Player", lambda p, c: p.years_pro),
    ("Drafted", "Player", _drafted),
    ("College", "Player", lambda p, c: p.college or ""),
    ("Personality", "Player", lambda p, c: personality(p, homework.seen_traits(c.lg, c.user, p))),
    ("Archetype", "Player", lambda p, c: p.archetype or ""),

    ("OVR", "Ratings", lambda p, c: ovr_cell(c.ovr(p), c.show)),
    ("Sch OVR", "Ratings", lambda p, c: fit_cell(p, c.club(p), c.ovr(p), c.show)),
    ("Your Sch", "Ratings", lambda p, c: fit_cell(p, c.user, c.ovr(p), c.show)),
    ("POT", "Ratings", lambda p, c: pot_cell(p, c.scouting)),
    ("Best Role", "Ratings", _role),
    ("Speed", "Ratings", lambda p, c: speed_cell(p, c.user)),
    ("Trend", "Ratings", lambda p, c: trend_cell(p, c.lg.year)),

    ("Salary", "Contract", lambda p, c: cell(money(p.salary) if p.contract else "—", p.salary)),
    ("Yrs", "Contract", lambda p, c: p.contract_years),
    ("Market Value", "Contract", lambda p, c: cell(money(market_value(p, c.cap)), market_value(p, c.cap))),
    ("Cap %", "Contract", _cap_share),
    ("Value / Cost", "Contract", _value_cost),

    ("Status", "Condition", _status),
    ("Injury", "Condition", _injury),
    ("Morale", "Condition", lambda p, c: cell(p.morale, p.morale, color=morale_color(p.morale))),
    ("Form", "Condition", lambda p, c: form_cell(p)),
    ("Rep", "Condition", lambda p, c: p.reputation),
    ("Durability", "Condition", _durability),

    ("GP", "This season", _season(lambda s: s["gp"])),
    ("GS", "This season", _season(lambda s: s["gs"])),
    ("Grade", "This season", _season(_grade)),
    ("Season", "This season", lambda p, c: summary_line(p.season_stats, p.position) if p.season_stats["gp"] else ""),
    ("Pass Yds", "This season", _season(lambda s: s["pass_yds"])),
    ("Pass TD", "This season", _season(lambda s: s["pass_td"])),
    ("INT Thrown", "This season", _season(lambda s: s["pass_int"])),
    ("Cmp %", "This season", _season(lambda s: _f1(comp_pct(s)) if s["pass_att"] else cell("", 0))),
    ("Rate", "This season", _season(lambda s: _f1(passer_rating(s)) if s["pass_att"] else cell("", 0))),
    ("Rush Att", "This season", _season(lambda s: s["rush_att"])),
    ("Rush Yds", "This season", _season(lambda s: s["rush_yds"])),
    ("Rush Avg", "This season", _season(lambda s: _f1(ypc(s)) if s["rush_att"] else cell("", 0))),
    ("Rush TD", "This season", _season(lambda s: s["rush_td"])),
    ("Rec", "This season", _season(lambda s: s["rec"])),
    ("Rec Yds", "This season", _season(lambda s: s["rec_yds"])),
    ("Rec Avg", "This season", _season(lambda s: _f1(ypr(s)) if s["rec"] else cell("", 0))),
    ("Rec TD", "This season", _season(lambda s: s["rec_td"])),
    ("Scrim Yds", "This season", _season(scrimmage_yards)),
    ("Total TD", "This season", _season(total_td)),
    ("Tkl", "This season", _season(total_tackles)),
    ("TFL", "This season", _season(lambda s: s["tfl"])),
    ("Sacks", "This season", _season(lambda s: cell(f"{s['sacks']:g}", s["sacks"]))),
    ("Def INT", "This season", _season(lambda s: s["def_int"])),
    ("PD", "This season", _season(lambda s: s["pd"])),
    ("FF", "This season", _season(lambda s: s["ff"])),
    ("FG", "This season", _season(lambda s: cell(f"{s['fgm']}/{s['fga']}" if s["fga"] else "", s["fgm"]))),
    ("Off Snaps", "This season", _season(lambda s: s["off_snaps"])),
    ("Def Snaps", "This season", _season(lambda s: s["def_snaps"])),

    ("Career GP", "Career", _careers(lambda s: s["gp"])),
    ("Career Pass Yds", "Career", _careers(lambda s: s["pass_yds"])),
    ("Career Pass TD", "Career", _careers(lambda s: s["pass_td"])),
    ("Career Rush Yds", "Career", _careers(lambda s: s["rush_yds"])),
    ("Career Rec Yds", "Career", _careers(lambda s: s["rec_yds"])),
    ("Career TD", "Career", _careers(total_td)),
    ("Career Tkl", "Career", _careers(total_tackles)),
    ("Career Sacks", "Career", _careers(lambda s: cell(f"{s['sacks']:g}", s["sacks"]))),
    ("Career INT", "Career", _careers(lambda s: s["def_int"])),
    ("Awards", "Career", _awards),
    ("All-Pro", "Career", _count("All-Pro")),
    ("Titles", "Career", _count("Champion")),
]
# Every skill by its short name (SPD, ACC, THP...), between the ratings and the contract
def _skill(key):
    return lambda p, c: attr_cell(p.skill(key)) if skills_known(p) else cell("—", 0)


_SKILLS, _seen = [], {x[0] for x in COLUMNS}
for _key, (_full, _abbr, _g) in ATTRIBUTES.items():
    if _abbr not in _seen:
        _seen.add(_abbr)
        _SKILLS.append((_abbr, "Skills", _skill(_key)))
_at = [x[0] for x in COLUMNS].index("Salary")
COLUMNS = COLUMNS[:_at] + _SKILLS + COLUMNS[_at:]

SKILL_NAMES = {abbr: full for full, abbr, _g in ATTRIBUTES.values()}
BY_LABEL = {label: (group, maker) for label, group, maker in COLUMNS}


def available(extra=()):
    """[(label, group)] in catalogue order, with a screen's own columns (extra: [(label, group)]) after their
    group's last entry."""
    out = [(label, group) for label, group, _m in COLUMNS]
    for label, group in extra:
        if label in BY_LABEL:
            continue
        at = max((i for i, (_l, g) in enumerate(out) if g == group), default=len(out) - 1)
        out.insert(at + 1, (label, group))
    return out


def make(label, p, ctx, own=None):
    """The cell for column `label`; `own` holds the screen's own makers {label: maker(p, ctx)}."""
    if own and label in own:
        return own[label](p, ctx)
    entry = BY_LABEL.get(label)
    return entry[1](p, ctx) if entry else ""


# ── The user's columns for each view, and the chooser ─────────────────────────

class ColumnSet:
    """A screen's preset views and the columns the user chose for each (kept in ui_state). `extra` adds the
    screen's own columns to the catalogue; `only` replaces it: both [(label, group)]."""

    def __init__(self, key, presets, extra=(), only=None):
        self.key = key
        self.presets = presets
        self.catalogue = list(only) if only is not None else available(extra)
        self.known = {label for label, _g in self.catalogue}

    def chosen(self, view):
        """The columns the user picked for this view, or None while it shows its own."""
        saved = ui_state.get(f"colset.{self.key}.{view}")
        cols = [c for c in saved if c in self.known] if isinstance(saved, list) else []
        return cols or None

    def columns(self, view):
        """What the table shows. The Display setting can take archetypes out of the presets, never out of
        the user's own choice."""
        return self.chosen(view) or [c for c in self.presets[view]
                                     if c != "Archetype" or settings["show_archetype"]]

    def choose(self, view, cols):
        ui_state.set(f"colset.{self.key}.{view}", list(cols) if cols else None)

    def reset(self, view):
        self.choose(view, None)

    def connect(self, table, view, refresh):
        """Give a table the chooser: view() names the view on screen, refresh() fills the table again."""
        def forget():
            self.reset(view())
            refresh()

        def remove(label):
            self.choose(view(), [c for c in table.columns if c != label])
            refresh()
        table.on_choose_columns = lambda: open_chooser(table, self, view(), refresh)
        table.on_columns_reset = forget
        table.on_remove_column = remove


def columns_button(table):
    b = QPushButton("Columns…")
    b.setObjectName("chipbtn")
    b.setToolTip("Choose which columns this table shows. Drag a header to move a column, drag its edge to widen it.")
    b.clicked.connect(lambda: table.on_choose_columns())
    return b


def chooser_order(current, picked, catalogue):
    """The new column list: the columns kept stay in their order, new ones follow in catalogue order."""
    keep = [c for c in current if c in picked]
    return keep + [label for label, _g in catalogue if label in picked and label not in keep]


def open_chooser(table, colset, view, on_done):
    dlg = ColumnChooser(table.window(), colset, view, table.columns)
    if dlg.exec():
        on_done()


class ColumnChooser(QDialog):
    """Tick the columns to show. Drag a header in the table to move a column, drag its edge to widen it."""

    def __init__(self, parent, colset, view, current):
        super().__init__(parent if isinstance(parent, QWidget) else None)
        from glossary import column_tip
        self.colset, self.view = colset, view
        self.catalogue = colset.catalogue
        self.current = [c for c in current if c in colset.known]
        self.setWindowTitle(f"Columns — {view.capitalize()} view")
        self.resize(600, 680)
        root = QVBoxLayout(self)
        root.setContentsMargins(*PAGE)
        root.setSpacing(GAP)
        head = QLabel(f"Columns in the {view.capitalize()} view")
        head.setObjectName("h2")
        root.addWidget(head)
        hint = QLabel("Tick the columns to show. In the table, drag a header to move a column and drag "
                      "its edge to widen it; right-click a header to hide one.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        root.addWidget(hint)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find a column…")
        self.search.textChanged.connect(self._filter)
        root.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setColumnCount(1)
        self.items = {}
        groups = {}
        for label, group in self.catalogue:
            parent_item = groups.get(group)
            if parent_item is None:
                parent_item = QTreeWidgetItem([group])
                parent_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                f = parent_item.font(0)
                f.setBold(True)
                parent_item.setFont(0, f)
                self.tree.addTopLevelItem(parent_item)
                groups[group] = parent_item
            tip = column_tip(label)
            item = QTreeWidgetItem([f"{label}  ·  {SKILL_NAMES.get(label) or _short(tip)}" if tip else label])
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Checked if label in self.current else Qt.CheckState.Unchecked)
            if tip:
                item.setToolTip(0, tip)
            parent_item.addChild(item)
            self.items[label] = item
        self.groups = groups
        self.tree.expandAll()
        self.tree.itemChanged.connect(lambda _i, _c: self._count())
        root.addWidget(self.tree, 1)
        row = QHBoxLayout()
        self.count = QLabel("")
        self.count.setObjectName("muted")
        row.addWidget(self.count)
        row.addStretch(1)
        reset = QPushButton("Reset view")
        reset.setToolTip("Back to the columns this view starts with")
        reset.clicked.connect(self.reset)
        row.addWidget(reset)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        self.ok = ok = QPushButton("Apply")
        ok.setObjectName("primary")
        ok.setDefault(True)
        ok.clicked.connect(self.apply)
        row.addWidget(ok)
        root.addLayout(row)
        self._count()

    def picked(self):
        return {label for label, item in self.items.items() if item.checkState(0) == Qt.CheckState.Checked}

    def _count(self):
        n = len(self.picked())
        self.count.setText(f"{n} column{'' if n == 1 else 's'} shown")
        self.ok.setEnabled(n > 0)

    def _filter(self, text):
        q = text.strip().lower()
        for group, parent_item in self.groups.items():
            any_shown = False
            for i in range(parent_item.childCount()):
                child = parent_item.child(i)
                hit = not q or q in child.text(0).lower() or q in group.lower()
                child.setHidden(not hit)
                any_shown = any_shown or hit
            parent_item.setHidden(not any_shown)

    def apply(self):
        cols = chooser_order(self.current, self.picked(), self.catalogue)
        if cols and cols != self.current:
            self.colset.choose(self.view, cols)
        self.accept()

    def reset(self):
        self.colset.reset(self.view)
        self.accept()


def _short(text, n=80):
    """The glossary's first sentence, without the name it may open with."""
    first = text.split(". ")[0].rstrip(".")
    name, colon, rest = first.partition(": ")
    if colon and len(name) < 30:
        first = rest
    first = first[:1].upper() + first[1:]
    return first if len(first) <= n else first[:n - 1].rstrip() + "…"
