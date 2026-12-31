"""
ui_widgets.py — reusable widgets: sortable tables, cards, tiles, bars, charts.
"""
import math

from PyQt6.QtCore import QEvent, Qt, QRectF, QPointF, QSize
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen, QBrush, QPainterPath, QPolygonF
from PyQt6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QMenu,
                             QMessageBox, QPushButton, QSizePolicy, QStyledItemDelegate,
                             QStyleOptionViewItem, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from contracts import fmt_money
from ratings import stars_text
import ui_art
import ui_state
from settings import settings
from ui_theme import PAD, RAINBOW, T, accent, attr_color, ovr_color, overall_color, rainbow, scale_color, team_color, fs

USER_ROLE = Qt.ItemDataRole.UserRole
CHIP_ROLE = Qt.ItemDataRole.UserRole.value + 1        # colour of a cell drawn as a rating chip
ALIGN_LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
ALIGN_CENTER = Qt.AlignmentFlag.AlignCenter
ALIGN_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


# ── Formatting helpers ────────────────────────────────────────────────────────

def money(v):
    return fmt_money(int(v))


def cell(text, sort=None, color=None, bold=False, tip=None, align=None, chip=None, icon=None):
    """A table cell spec: display text plus optional sort key, colour, etc. chip: draw it on this colour."""
    return {"text": "" if text is None else str(text), "sort": sort, "color": color,
            "bold": bold, "tip": tip, "align": align, "chip": RAINBOW if color == RAINBOW else chip, "icon": icon}


def ovr_text(v):
    """A rating inside a line of text: "84 OVR", or its tier when the Display setting hides the numbers."""
    from ratings import ovr_tier
    return f"{v} OVR" if settings["show_ca_number"] else ovr_tier(v)


def mine_color(mine):
    """The color that marks the user's club in tables, or None (other clubs, or switched off in Settings)."""
    return accent() if mine and settings["highlight_player_team"] else None


def set_window_mode(win):
    """A normal, maximized or full-screen window, as the Display setting asks."""
    state = {"maximized": Qt.WindowState.WindowMaximized,
             "full screen": Qt.WindowState.WindowFullScreen}.get(settings["window_mode"], Qt.WindowState.WindowNoState)
    win.setWindowState(state)


def ovr_cell(v, show=None):
    """A player's 1-99 rating cell (OVR, scouted estimate). show: as a number; None asks the Display setting."""
    if not (settings["show_ca_number"] if show is None else show):
        from ratings import ovr_tier
        return cell(ovr_tier(v), sort=v)
    return cell(v, sort=v, color=overall_color(v), bold=True, chip=overall_color(v))


def fit_cell(p, team, base=None, show=None):
    """
    Scheme OVR cell: his rating in a team's system (scheme_ovr.py), with how far it is from
    his OVR. base: the OVR shown beside it (the scouts' estimate for another club's player).
    """
    import scheme_ovr
    b = p.ovr if base is None else base
    v = scheme_ovr.scheme_ovr(p, team, b)
    d = v - b
    tip = scheme_ovr.explain(p, team) if team is not None else "A free agent: no system yet."
    if not (settings["show_ca_number"] if show is None else show):
        from ratings import ovr_tier
        return cell(ovr_tier(v), sort=v, tip=tip)
    text = f"{v} ({d:+d})" if d else f"{v}"
    return cell(text, sort=v, color=overall_color(v), bold=True, tip=tip)


def pot_text(p, scouting=10):
    return str(p.shown_pot(scouting))


def pot_cell(p, scouting=10):
    return pot_value_cell(p.shown_pot(scouting))


def pot_value_cell(v):
    """A potential, or a dash when the Display setting hides the scouts' estimates."""
    if not settings["show_pa_number"]:
        return cell("—", 0, color=T("muted"), tip="Potential is hidden (Settings, Display).")
    return cell(v, sort=v, color=overall_color(v))


SPEED_COLORS = {"Rapid": "gold", "Quick": "good", "Steady": None, "Slow": "bad"}
SPEED_ORDER = {"Slow": 0, "Steady": 1, "Quick": 2, "Rapid": 3}


def speed_word(p, team):
    """His development speed as your staff read it ("" once his growing years are over)."""
    if p.years_to_peak() <= 0:
        return ""
    from front_office import seen_rate
    from player import dev_speed_word
    return dev_speed_word(seen_rate(team, p))


def speed_cell(p, team):
    """Development speed cell; players past their growing years show a dash."""
    w = speed_word(p, team)
    if not w:
        return cell("—", -1, color=T("muted"))
    col = SPEED_COLORS[w]
    return cell(w, SPEED_ORDER[w], color=T(col) if col else None)


def trend_cell(p, year):
    """Trend cell: which way his rating is going, with the points a year on hover."""
    from development import trend
    word, d, way = trend(p, year)
    arrow = "▲ " if way > 0 else "▼ " if way < 0 else ""
    return cell(arrow + word, d, color=T("good") if way > 0 else T("bad") if way < 0 else None,
                tip=f"{d:+.1f} OVR a year lately." if word != "New" else "No full season to judge him on yet.")


def team_ovr_cell(v):
    """A club's rating cell: its own colours, since 74 is the average club."""
    return cell(v, sort=v, color=team_color(v), bold=True, chip=team_color(v))


def team_cell(value, unit, scale=None):
    """Team unit strength shown on the 1-99 team scale (scale: League.unit_scale())."""
    from ratings import unit_ovr
    return team_ovr_cell(unit_ovr(value, unit, scale))


def attr_cell(v):
    if settings["color_attributes"]:
        return cell(v, sort=v, color=attr_color(v), bold=v >= 75)
    return cell(v, sort=v)






def personality(p, h=None):
    """FM-style personality description from hidden traits (`h`: the traits as a club believes them)."""
    h = h or p.hidden
    w, t, a, amb, c, bg = (h.get("work_rate", 50), h.get("temperament", 50),
                           h.get("adaptability", 50), h.get("ambition", 50),
                           h.get("consistency", 50), h.get("big_game", 50))
    if w >= 80 and t >= 70:
        return "Model Professional"
    if w >= 80 and amb >= 75:
        return "Driven"
    if amb >= 80:
        return "Ambitious"
    if bg >= 82:
        return "Big-Game Player"
    if t <= 25:
        return "Volatile"
    if w <= 25:
        return "Lazy"
    if c <= 25:
        return "Inconsistent"
    if t >= 80:
        return "Composed"
    if a >= 80:
        return "Quick Learner"
    if w >= 70:
        return "Hard Worker"
    if amb <= 25:
        return "Content"
    return "Balanced"


def form_cell(p):
    """Hot / cold indicator from a player's current game-to-game form."""
    if not p.season_stats.get("gp"):
        return cell("—", 0.0, color=T("muted"))
    z = getattr(p, "form_z", 0.0)
    if z >= 1.0:
        return cell("▲▲ Hot", z, color=T("good"), tip="On a hot streak")
    if z >= 0.4:
        return cell("▲ Good", z, color=T("good"))
    if z <= -1.0:
        return cell("▼▼ Cold", z, color=T("bad"), tip="Struggling for form")
    if z <= -0.4:
        return cell("▼ Poor", z, color=T("warn"))
    return cell("● Steady", z, color=T("text2"))


def trait_word(v):
    if v >= 85:
        return "Exceptional"
    if v >= 70:
        return "Very good"
    if v >= 55:
        return "Good"
    if v >= 40:
        return "Average"
    if v >= 25:
        return "Poor"
    return "Very poor"


def h_label(text, kind="h2"):
    lbl = QLabel(text)
    lbl.setObjectName(kind)
    return lbl


def divider():
    f = QFrame()
    f.setObjectName("divider")
    return f


def confirm(parent, title, text, always=False):
    """Ask yes or no. The Game setting can skip it, except (always) where something is lost for good."""
    if not always and not settings["confirm_actions"]:
        return True
    btn = QMessageBox.question(parent, title, text,
                               QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    return btn == QMessageBox.StandardButton.Yes


def info(parent, title, text):
    QMessageBox.information(parent, title, text)


# ── Table ─────────────────────────────────────────────────────────────────────

def _order_int(order):
    return 1 if order == Qt.SortOrder.DescendingOrder else 0


class SortItem(QTableWidgetItem):
    """Table item that sorts by a numeric key when one is provided."""

    def __init__(self, text, key=None):
        super().__init__(text)
        self._key = key

    def __lt__(self, other):
        a = self._key if self._key is not None else self.text()
        b = getattr(other, "_key", None)
        if b is None:
            b = other.text()
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return a < b
        return str(a) < str(b)


def rating_brush(color, rect):
    """Paint for a rating's color across rect, RAINBOW included."""
    if color != RAINBOW:
        return QBrush(QColor(color))
    g = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
    for at, c in rainbow():
        g.setColorAt(at, QColor(c))
    return QBrush(g)


class ChipDelegate(QStyledItemDelegate):
    """Draws rating cells as solid chips; every other cell looks as it always did."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.data(CHIP_ROLE):
            option.text = ""                  # the chip carries the number

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        color = index.data(CHIP_ROLE)
        if not color:
            return
        text = str(index.data() or "")
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = QFont(option.font)
        f.setBold(True)
        painter.setFont(f)
        box = QRectF(option.rect)
        w = min(box.width() - 2, max(30.0, painter.fontMetrics().horizontalAdvance(text) + 12.0))
        h = min(box.height() - 4, 21.0)
        chip = QRectF(box.center().x() - w / 2, box.center().y() - h / 2, w, h)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(rating_brush(color, chip))
        painter.drawRoundedRect(chip, 4, 4)
        painter.setPen(QColor(T("ink")))
        painter.drawText(chip, int(ALIGN_CENTER.value), text)
        painter.restore()


# Columns that hold a name: they never get narrower than the names in them (up to NAME_MAX pixels)
NAME_COLUMNS = ("Name", "Player", "Team", "Play", "Club", "Home", "Away", "Opponent", "Coach")
NAME_MAX = 300


class SlimHeader(QHeaderView):
    """
    Column headers only as wide as their text. Qt keeps room for a sort arrow in every column;
    here only the sorted column gets it, which saves about 25 px a column on the wide tables.
    It also tells the table when the user (not the program) drags a column edge.
    """

    ARROW = 26

    def __init__(self, table):
        super().__init__(Qt.Orientation.Horizontal, table)
        self._table = table
        self.setSectionsClickable(True)
        self._fm = None
        self.pressed = False          # a mouse button is down on the header: resizes and moves are the user's
        self.dragged = False

    def sectionSizeFromContents(self, section):
        size = super().sectionSizeFromContents(section)
        item = self._table.horizontalHeaderItem(section)
        if item is None:
            return size
        if self._fm is None:
            f = QFont(self._table.font())
            f.setPixelSize(max(9, settings["font_size"] - 2))
            f.setBold(True)
            self._fm = QFontMetrics(f)
        width = int(self._fm.horizontalAdvance(item.text())) + 14
        if section == self.sortIndicatorSection():
            width += self.ARROW
        return QSize(width, size.height())

    def mousePressEvent(self, event):
        self.pressed, self.dragged = True, False
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.pressed = False
        if self.dragged:
            self.dragged = False
            self._table.user_resized()


# Saved per table under "columns.<key>": {"order": [labels in the order shown], "hidden": [labels],
# "widths": {label: pixels}}. Labels, not positions, so a table whose columns change keeps what fits.
def _blank_layout():
    return {"order": [], "hidden": [], "widths": {}}


class DataTable(QTableWidget):
    """
    Read-only, sortable table. Fill it with set_rows(); each cell is either a
    plain value or a dict from cell(). keys[i] is attached to row i so that
    double-click and selection still work after the user re-sorts.

    The user can drag a header to move a column, drag a column edge to widen it and right-click a header to
    hide or show columns (or, where the screen offers one, open its column chooser). remember(key) keeps all
    of that between sessions.
    """

    def __init__(self, columns, stretch=None, sortable=True, parent=None):
        super().__init__(parent)
        self.columns = list(columns)
        self.setHorizontalHeader(SlimHeader(self))
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(self.columns)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setIconSize(QSize(20, 20))
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        hh = self.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hh.setSectionsMovable(True)
        hh.setMinimumSectionSize(28)
        hh.setDefaultAlignment(ALIGN_LEFT)
        if stretch is not None:
            hh.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
        else:
            hh.setStretchLastSection(True)
        self._stretch = stretch
        self._name_floor = 0          # width the stretched column needs to show its names in full
        self._content = {}            # column -> width its header and cells need
        self._chips = ChipDelegate(self)
        self._chip_cols = set()
        self._fit_rows = None         # row count fit_height() sized this table for
        row_h = {"compact": 24, "normal": 28, "comfortable": 34}.get(settings["table_density"], 28)
        self.verticalHeader().setDefaultSectionSize(row_h)
        self._sortable = sortable
        self._user_sorted = False
        self._internal = False
        self._laying_out = 0          # depth of moves and resizes made here, not by the user
        self._layout = _blank_layout()
        hh.sortIndicatorChanged.connect(self._sort_changed)
        hh.sectionResized.connect(self._section_resized)
        hh.sectionMoved.connect(self._section_moved)
        hh.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        hh.customContextMenuRequested.connect(self._header_menu)
        self.cellDoubleClicked.connect(self._double_clicked)
        self.on_activate = None
        self.on_context = None        # key -> [(label, fn)] for a right-click menu (None = separator)
        self.on_choose_columns = None  # opens the screen's column chooser ("Choose columns..." on the header menu)
        self.on_remove_column = None   # (label) -> the screen drops it from its own columns
        self.on_columns_reset = None   # called after "Reset columns", for screens that pick their own columns
        self.on_hover = None          # (key, global point) -> shows a card for the row's player; None hides it
        self._hover_key = None
        self._state_key = None
        self._pending_sort = None
        self.setSortingEnabled(False)

    @property
    def spread(self):
        """Share spare width between all columns instead of giving it to one: by default, unless the wide column
        holds longer text (a play, a note), since a name leaves a wide empty band beside it."""
        if self._spread_set is not None:
            return self._spread_set
        c = self._stretch
        return c is None or (c < len(self.columns) and self.columns[c] in ("Name", "Player", "Team", "Coach"))

    @spread.setter
    def spread(self, value):
        self._spread_set = value

    _spread_set = None

    def set_columns(self, columns):
        """Show other columns (the next set_rows fills them)."""
        for i in range(self.columnCount()):
            self.setColumnHidden(i, False)        # `optional` may have hidden some of the old ones
        hh = self.horizontalHeader()
        sort = hh.sortIndicatorSection() if self._user_sorted else -1
        if 0 <= sort < len(self.columns):         # keep sorting by the same column wherever it is now
            self._pending_sort = [sort, _order_int(hh.sortIndicatorOrder()), self._label(sort)]
            self._user_sorted = False
        self._internal = True
        self.setSortingEnabled(False)
        hh.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self._internal = False
        self._laying_out += 1
        for i in range(self.columnCount()):       # back to the program's order before the user's is laid over it
            if hh.visualIndex(i) != i:
                hh.moveSection(hh.visualIndex(i), i)
        self._laying_out -= 1
        self.columns = list(columns)
        self._content = {}
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(list(columns))
        if self._stretch is not None and self._stretch < len(columns) and not self.spread:
            hh.setSectionResizeMode(self._stretch, QHeaderView.ResizeMode.Stretch)
        self._apply_layout()

    def _sort_changed(self, section, order):
        if not self._internal:
            self._user_sorted = True
            if self._state_key:
                ui_state.set(f"table.{self._state_key}", [int(section), _order_int(order), self._label(section)])
            if self.rowCount():
                self._autosize()          # the sorted column's header now holds the arrow
                self._fit_names()

    def remember(self, key):
        """Keep this table's sort order and column layout between sessions under `key`."""
        self._state_key = key
        st = ui_state.get(f"table.{key}")
        if isinstance(st, list) and len(st) in (2, 3):
            self._pending_sort = st
            self._apply_pending_sort()
        saved = ui_state.get(f"columns.{key}")
        if isinstance(saved, dict):
            lay = _blank_layout()
            if isinstance(saved.get("order"), list):
                lay["order"] = [str(x) for x in saved["order"]]
            if isinstance(saved.get("hidden"), list):
                lay["hidden"] = [str(x) for x in saved["hidden"]]
            if isinstance(saved.get("widths"), dict):
                lay["widths"] = {str(k): int(v) for k, v in saved["widths"].items()
                                 if isinstance(v, (int, float)) and 20 <= v <= 2000}
            self._layout = lay
            self._apply_layout()

    def _apply_pending_sort(self):
        """Restore a remembered sort once the table has that column (some tables get columns later)."""
        st = self._pending_sort
        if st is None:
            return
        if len(st) == 3:                      # by label: the columns may have changed since
            if st[2] not in self.columns:
                return
            st = [self.columns.index(st[2]), st[1]]
        if not 0 <= st[0] < self.columnCount():
            return
        self._pending_sort = None
        self._internal = True
        self.horizontalHeader().setSortIndicator(
            st[0], Qt.SortOrder.DescendingOrder if st[1] else Qt.SortOrder.AscendingOrder)
        self._internal = False
        self._user_sorted = True

    # ── The user's column layout ──────────────────────────────────────────────

    def _save_layout(self):
        if self._state_key:
            ui_state.set(f"columns.{self._state_key}", {"order": list(self._layout["order"]),
                                                        "hidden": list(self._layout["hidden"]),
                                                        "widths": dict(self._layout["widths"])})

    def _label(self, c):
        return self.columns[c] if 0 <= c < len(self.columns) else ""

    def _apply_layout(self):
        """Lay the user's column order and hidden columns over the table's own."""
        hh = self.horizontalHeader()
        n = self.columnCount()
        self._laying_out += 1
        order = self._layout["order"]
        if order:
            rank = {lab: i for i, lab in enumerate(order)}
            ranked = [c for c in range(n) if self._label(c) in rank]
            # The columns the user placed go, in his order, into the places those columns hold;
            # columns he never placed stay where the table puts them
            want = list(range(n))
            for slot, c in zip(ranked, sorted(ranked, key=lambda c: rank[self._label(c)])):
                want[slot] = c
            for visual, c in enumerate(want):
                if hh.visualIndex(c) != visual:
                    hh.moveSection(hh.visualIndex(c), visual)
        self._laying_out -= 1
        self._apply_hidden()

    def _apply_hidden(self):
        hidden = set(self._layout["hidden"])
        shown = [c for c in range(self.columnCount()) if self._label(c) not in hidden]
        for c in range(self.columnCount()):
            want = self._label(c) in hidden and bool(shown)     # never hide every column
            if self.isColumnHidden(c) != want:
                self.setColumnHidden(c, want)

    def _section_moved(self, logical, old, new):
        if self._laying_out:
            return
        hh = self.horizontalHeader()
        now = [self._label(hh.logicalIndex(v)) for v in range(self.columnCount())]
        self._layout["order"] = now + [lab for lab in self._layout["order"] if lab not in now]
        self._save_layout()

    def _section_resized(self, logical, old, new):
        hh = self.horizontalHeader()
        if self._laying_out or not getattr(hh, "pressed", False):
            return
        hh.dragged = True
        lab = self._label(logical)
        if lab:
            self._layout["widths"][lab] = int(new)

    def user_resized(self):
        """The user let go of a column edge: keep the new widths and lay the other columns out again."""
        self._save_layout()
        self._fit_names()

    def hide_column(self, label):
        if label not in self._layout["hidden"]:
            self._layout["hidden"].append(label)
        self._apply_hidden()
        self._save_layout()
        self._fit_names()

    def show_column(self, label):
        self._layout["hidden"] = [h for h in self._layout["hidden"] if h != label]
        self._apply_hidden()
        self._save_layout()
        self._autosize()
        self._fit_names()

    def reset_columns(self):
        """Back to the table's own order, widths and columns."""
        self._layout = _blank_layout()
        self._save_layout()
        hh = self.horizontalHeader()
        self._laying_out += 1
        for i in range(self.columnCount()):
            if hh.visualIndex(i) != i:
                hh.moveSection(hh.visualIndex(i), i)
        self._laying_out -= 1
        self._apply_hidden()
        if self.on_columns_reset is not None:
            self.on_columns_reset()
        self._autosize()
        self._fit_names()

    def header_menu_actions(self, clicked=""):
        """The header's right-click menu: [(label, fn or None for a separator, checked or None)]. A table with
        a chooser offers that and hides the column clicked; the others list their columns to tick."""
        if self.on_choose_columns is not None:
            acts = [("Choose columns…", self.on_choose_columns, None)]
            if clicked and self.on_remove_column is not None and len(self.columns) > 1:
                acts.insert(0, (f"Hide {clicked}", lambda: self.on_remove_column(clicked), None))
            return acts + [("Reset columns", self.reset_columns, None)]
        acts = []
        shown = [c for c in range(self.columnCount()) if not self.isColumnHidden(c)]
        hh = self.horizontalHeader()
        hidden = set(self._layout["hidden"])
        for v in range(self.columnCount()):
            c = hh.logicalIndex(v)
            lab = self._label(c)
            if not lab:
                continue
            on = lab not in hidden
            if on and len(shown) <= 1:
                continue
            acts.append((lab, (lambda l=lab: self.hide_column(l)) if on else (lambda l=lab: self.show_column(l)), on))
        acts.append((None, None, None))
        acts.append(("Reset columns", self.reset_columns, None))
        return acts

    def _header_menu(self, pos):
        menu = QMenu(self)
        tip = menu.addAction("Drag a header to move it, drag its edge to widen it")
        tip.setEnabled(False)
        menu.addSeparator()
        for label, fn, checked in self.header_menu_actions(self._label(self.horizontalHeader().logicalIndexAt(pos))):
            if label is None:
                menu.addSeparator()
                continue
            act = menu.addAction(label)
            if checked is not None:
                act.setCheckable(True)
                act.setChecked(checked)
            act.triggered.connect(lambda _c=False, f=fn: f())
        menu.exec(self.horizontalHeader().mapToGlobal(pos))

    def _autosize(self):
        """Every column as wide as its header and cells, or as the user made it."""
        hh = self.horizontalHeader()
        widths = self._layout["widths"]
        self._content = {}
        self._laying_out += 1
        for c in range(self.columnCount()):
            if self.isColumnHidden(c):
                continue
            need = max(self.sizeHintForColumn(c), hh.sectionSizeHint(c))
            self._content[c] = need
            if hh.sectionResizeMode(c) == QHeaderView.ResizeMode.Stretch:
                continue
            if hh.stretchLastSection() and hh.visualIndex(c) == self._last_shown_visual():
                continue
            w = widths.get(self._label(c), need)
            if self.columnWidth(c) != w:
                hh.resizeSection(c, w)
        self._laying_out -= 1

    def _last_shown_visual(self):
        hh = self.horizontalHeader()
        shown = [hh.visualIndex(c) for c in range(self.columnCount()) if not self.isColumnHidden(c)]
        return max(shown) if shown else -1

    def showEvent(self, event):
        super().showEvent(event)
        # The stylesheet's font is only known once the table is shown: measure again with it
        if self.rowCount():
            self._autosize()
            self._fit_names()

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        if self.on_hover is not None and self._hover_key is not None:
            idx = self.indexAt(event.position().toPoint())
            if not idx.isValid() or self.key_at(idx.row()) != self._hover_key or not self._hover_column(idx.column()):
                self._end_hover()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._end_hover()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._end_hover()

    def _end_hover(self):
        if self._hover_key is not None:
            self._hover_key = None
            if self.on_hover is not None:
                self.on_hover(None, None)

    def _hover_column(self, c):
        return self._label(c) in ("Name", "Player")

    def viewportEvent(self, event):
        # Hovering over a name opens the screen's card for that player, after the usual tooltip pause
        if self.on_hover is not None and event.type() == QEvent.Type.ToolTip:
            idx = self.indexAt(event.pos())
            if idx.isValid() and self._hover_column(idx.column()):
                key = self.key_at(idx.row())
                if key is not None:
                    self._hover_key = key
                    self.on_hover(key, self.viewport().mapToGlobal(self.visualRect(idx).topRight()))
                    return True
        return super().viewportEvent(event)

    def _double_clicked(self, row, col):
        if self.on_activate is not None:
            key = self.key_at(row)
            if key is not None:
                self.on_activate(key)

    def set_rows(self, rows, keys=None):
        self._apply_pending_sort()
        hh = self.horizontalHeader()
        sort_col = hh.sortIndicatorSection()
        sort_order = hh.sortIndicatorOrder()
        scroll = self.verticalScrollBar().value()
        self.setSortingEnabled(False)
        # Drop the old rows rather than clearContents(): refilling a table that has been sorted
        # with clearContents() is quadratic in Qt 6 (a 1,500-row Players list took minutes).
        self.setRowCount(0)
        self.setRowCount(len(rows))
        self._header_tips()
        bold = QFont()
        bold.setBold(True)
        centered = {}                 # column -> alignment of its first filled cell
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                if c >= len(self.columns):
                    break
                if isinstance(value, dict):
                    text, key = value["text"], value["sort"]
                else:
                    text = "" if value is None else str(value)
                    key = value if isinstance(value, (int, float)) else None
                item = SortItem(text, key)
                numeric = key is not None and isinstance(key, (int, float)) and c > 0
                align = value.get("align") if isinstance(value, dict) else None
                flag = align if align is not None else (ALIGN_CENTER if numeric else ALIGN_LEFT)
                item.setTextAlignment(int(flag.value))
                if text:
                    centered.setdefault(c, flag)
                if isinstance(value, dict):
                    if value["color"] and value["color"] != RAINBOW:
                        item.setForeground(QBrush(QColor(value["color"])))
                    if value["bold"]:
                        item.setFont(bold)
                    if value["tip"]:
                        item.setToolTip(value["tip"])
                    if value.get("icon") is not None:
                        item.setIcon(value["icon"])
                    if value.get("chip"):
                        item.setData(CHIP_ROLE, value["chip"])
                        if c not in self._chip_cols:
                            self._chip_cols.add(c)
                            self.setItemDelegateForColumn(c, self._chips)
                if c == 0 and keys is not None and r < len(keys):
                    item.setData(USER_ROLE, keys[r])
                self.setItem(r, c, item)
        if self._sortable:
            self._internal = True
            if self._user_sorted and sort_col >= 0:
                self.setSortingEnabled(True)
                self.sortItems(sort_col, sort_order)
            else:
                hh.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
                self.setSortingEnabled(True)
            self._internal = False
        # Headers line up with what is under them. Signals off: each change would otherwise make
        # Qt measure every column again.
        self.model().blockSignals(True)
        for c, flag in centered.items():
            head = self.horizontalHeaderItem(c)
            if head is not None:
                head.setTextAlignment(int(flag.value))
        self.model().blockSignals(False)
        self._autosize()
        self._measure_names(rows)
        self._fit_names()
        # Keep the scroll position when the same table is refilled
        bar = self.verticalScrollBar()
        bar.setValue(min(scroll, bar.maximum()))

    def _measure_names(self, rows):
        """How wide the stretched column must be to show every name in it."""
        self._name_floor = 0
        c = self._stretch
        if c is None or c >= len(self.columns) or not self._is_name_column(c):
            return
        texts = {str(row[c]["text"] if isinstance(row[c], dict) else row[c] or "")
                 for row in rows if c < len(row)}
        if not texts:
            return
        self.ensurePolished()         # the stylesheet's font, not the system's
        f = QFont(self.font())
        f.setBold(True)
        fm = QFontMetrics(f)
        longest = sorted(texts, key=len, reverse=True)[:12]
        self._name_floor = min(NAME_MAX, max(int(fm.horizontalAdvance(t)) for t in longest) + 22
                               + (26 if any(isinstance(r[c], dict) and r[c].get("icon") for r in rows[:1]) else 0))

    def _is_name_column(self, c):
        head = self.horizontalHeaderItem(c)
        text = head.text() if head is not None else self.columns[c]
        return text in NAME_COLUMNS

    def _fit_names(self):
        """Stretch the name column while there is room; otherwise fix it at the width the names
        need and let the table scroll sideways."""
        hh = self.horizontalHeader()
        if self.optional and self._stretch is not None:
            self._hide_optional(hh)
        if self.spread:
            self._spread()
            return
        c = self._stretch
        if c is None or not self._name_floor:
            return
        others = sum(self.columnWidth(i) for i in range(self.columnCount())
                     if i != c and not self.isColumnHidden(i))
        if self.viewport().width() - others >= self._name_floor:
            mode = QHeaderView.ResizeMode.Stretch
        else:
            mode = QHeaderView.ResizeMode.Fixed
        if hh.sectionResizeMode(c) != mode:
            hh.setSectionResizeMode(c, mode)
        if mode == QHeaderView.ResizeMode.Fixed and self.columnWidth(c) != self._name_floor:
            hh.resizeSection(c, self._name_floor)

    # Groups of column headers that may be left out when space is short, first to go first
    optional = ()

    def _need(self, c):
        """How wide column c must be: as the user set it, else what its header and cells need."""
        lab = self._label(c)
        if lab in self._layout["widths"]:
            return self._layout["widths"][lab]
        if c not in self._content:
            self._content[c] = max(self.sizeHintForColumn(c), self.horizontalHeader().sectionSizeHint(c))
        return self._content[c]

    def _spread(self):
        """Every column gets what it needs plus an equal share of what is left (columns the user sized keep
        his width). When there is not enough room the last column takes the rest."""
        hh = self.horizontalHeader()
        shown = sorted((i for i in range(self.columnCount()) if not self.isColumnHidden(i)), key=hh.visualIndex)
        if not shown:
            return
        self._laying_out += 1
        if hh.stretchLastSection():
            hh.setStretchLastSection(False)
        if self._stretch is not None and self._stretch < self.columnCount() and \
                hh.sectionResizeMode(self._stretch) != QHeaderView.ResizeMode.Interactive:
            hh.setSectionResizeMode(self._stretch, QHeaderView.ResizeMode.Interactive)
        need = {i: self._need(i) for i in shown}
        if self._stretch in need:
            need[self._stretch] = max(need[self._stretch], min(self._name_floor, NAME_MAX))
        free = [i for i in shown if self._label(i) not in self._layout["widths"]] or shown
        spare = self.viewport().width() - sum(need.values())
        each = max(0, spare) // len(free)
        for i in shown[:-1]:
            w = need[i] + (each if i in free else 0)
            if self.columnWidth(i) != w:
                hh.resizeSection(i, w)
        rest = self.viewport().width() - sum(self.columnWidth(i) for i in shown[:-1])
        # A last column cut a little is fine; squeezed to nothing it is not, so then the table scrolls sideways
        last = shown[-1]
        w = rest if rest >= min(need[last], 160) else need[last]
        if self._label(last) in self._layout["widths"]:
            w = max(w, need[last]) if rest > need[last] else need[last]
        if self.columnWidth(last) != w:
            hh.resizeSection(last, w)
        self._laying_out -= 1

    def keep_names(self, width):
        """Leave out `optional` columns before the names get narrower than this."""
        self._name_floor = width
        self._fit_names()

    def _hide_optional(self, hh):
        mine = set(self._layout["hidden"])
        width = {i: self._need(i) for i in range(self.columnCount())
                 if i != self._stretch and self._label(i) not in mine}
        spare = self.viewport().width() - self._name_floor - sum(width.values())
        for group in self.optional:
            hide = spare < 0
            for name in group:
                if name not in self.columns or name in mine:
                    continue
                i = self.columns.index(name)
                if self.isColumnHidden(i) != hide:
                    self.setColumnHidden(i, hide)
                    if not hide and self.columnWidth(i) != width[i]:
                        self._laying_out += 1
                        hh.resizeSection(i, width[i])
                        self._laying_out -= 1
                if hide:
                    spare += width[i]
        shown = sum(self.columnWidth(i) for i in range(self.columnCount()) if not self.isColumnHidden(i))
        if hh.length() != shown:
            # Qt keeps the space of a column hidden while its table was out of sight: hide it again to close the gap
            for i in range(self.columnCount()):
                if self.isColumnHidden(i):
                    self.setColumnHidden(i, False)
                    self.setColumnHidden(i, True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_names()
        if self._fit_rows is not None:
            self._apply_height()

    # What a header means in this table when it differs from the glossary's general meaning:
    # {label: text}, or {column index: text} where two columns share a label ("" = no hover text)
    header_tips = {}

    def _header_tips(self):
        """Glossary text on hover for every column header the glossary explains."""
        from glossary import column_tip
        for c in range(self.columnCount()):
            it = self.horizontalHeaderItem(c)
            if it is not None:
                text = it.text()
                tip = self.header_tips.get(c, self.header_tips.get(text))
                if tip is None:
                    tip = column_tip(text)
                if it.toolTip() != tip:
                    it.setToolTip(tip)

    def key_at(self, row):
        item = self.item(row, 0)
        return item.data(USER_ROLE) if item is not None else None

    def selected_key(self):
        row = self.currentRow()
        return self.key_at(row) if row >= 0 else None

    def context_actions(self, row):
        """The right-click menu entries for a row: [(label, fn)], a None label for a separator."""
        if self.on_context is None or row < 0:
            return []
        key = self.key_at(row)
        return (self.on_context(key) or []) if key is not None else []

    def contextMenuEvent(self, event):
        row = self.rowAt(event.pos().y())
        acts = self.context_actions(row)
        if not acts:
            return
        self.selectRow(row)
        menu = QMenu(self)
        for label, fn in acts:
            if label is None:
                menu.addSeparator()
            else:
                menu.addAction(label).triggered.connect(lambda _c=False, f=fn: f())
        menu.exec(event.globalPos())

    def fit_height(self, max_rows=None):
        """Show every row (or max_rows of them) without an up-down scroll bar."""
        self._fit_rows = self.rowCount() if max_rows is None else min(self.rowCount(), max_rows)
        if max_rows is None:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._apply_height()

    def _apply_height(self):
        wide = sum(self.columnWidth(i) for i in range(self.columnCount()) if not self.isColumnHidden(i))
        h = self.verticalHeader().defaultSectionSize() * self._fit_rows + 32
        if self.isVisible() and wide > self.viewport().width():
            h += 12                   # room for the sideways scroll bar
        if self.minimumHeight() != h or self.maximumHeight() != h:
            self.setMinimumHeight(h)
            self.setMaximumHeight(h)


# ── Containers ────────────────────────────────────────────────────────────────

class Card(QFrame):
    def __init__(self, title=None, right=None, parent=None, margins=PAD):
        super().__init__(parent)
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(margins, margins - 3, margins, margins - 1)
        self.body.setSpacing(5)
        if title is not None or right is not None:
            head = QHBoxLayout()
            head.setSpacing(8)
            self.title_label = QLabel(title or "")
            self.title_label.setObjectName("h3")
            head.addWidget(self.title_label)
            head.addStretch(1)
            if right is not None:
                head.addWidget(right)
            self.body.addLayout(head)

    def add(self, w, stretch=0):
        self.body.addWidget(w, stretch)
        return w


class DragTable(DataTable):
    """
    A DataTable whose rows can be dragged to a new place (the depth chart).
    The table never moves its own rows: on a drop it calls on_drop(from_row,
    to_row) and the screen rebuilds the list in its new order.
    """

    def __init__(self, columns, stretch=None, parent=None):
        super().__init__(columns, stretch=stretch, sortable=False, parent=parent)
        self.on_drop = None
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropOverwriteMode(False)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)

    def dropEvent(self, event):
        if event.source() is not self or self.on_drop is None:
            event.ignore()
            return
        src = self.currentRow()
        idx = self.indexAt(event.position().toPoint())
        dst = idx.row() if idx.isValid() else self.rowCount() - 1
        if idx.isValid() and self.dropIndicatorPosition() == \
                QAbstractItemView.DropIndicatorPosition.BelowItem and dst < src:
            dst += 1
        # Copy, not move: Qt must not clear the dragged row after the screen has rebuilt the table
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        if src >= 0 and dst >= 0 and src != dst:
            self.on_drop(src, dst)



class StatTile(QFrame):
    def __init__(self, label, value="—", sub="", parent=None):
        super().__init__(parent)
        self.setObjectName("tile")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(PAD, 5, PAD, 5)
        lay.setSpacing(0)
        self.lbl = QLabel(label)
        self.lbl.setObjectName("caps")
        self.val = QLabel(str(value))
        self.val.setObjectName("bigvalue")
        self.sub = QLabel(sub)
        self.sub.setObjectName("muted")
        lay.addWidget(self.lbl)
        lay.addWidget(self.val)
        lay.addWidget(self.sub)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set(self, value, sub=None, color=None):
        self.val.setText(str(value))
        self.val.setStyleSheet(f"color: {color};" if color else "")
        if sub is not None:
            self.sub.setText(sub)


class TeamBadge(QLabel):
    def __init__(self, team=None, size=34, parent=None):
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)
        self.setAlignment(ALIGN_CENTER)
        if team is not None:
            self.set_team(team)

    def set_team(self, team):
        self.setPixmap(ui_art.badge(team.abbr, team.colors, self._size, max(1.0, self.devicePixelRatioF())))


class Chip(QLabel):
    def __init__(self, text, color=None, parent=None):
        super().__init__(text, parent)
        self.setObjectName("chip")
        if color:
            self.setStyleSheet(f"color: {color}; border-color: {color};")


# ── Painted widgets ───────────────────────────────────────────────────────────

class AttrBar(QWidget):
    """Name, coloured value and a slim bar — the core of the player profile."""

    def __init__(self, name, value, maximum=100, parent=None, tip=None, rating=True):
        """rating=False for a level that is not a player's rating (a coach, the owner)."""
        super().__init__(parent)
        self.rating = rating
        self.name = name
        self.value = value
        self.maximum = maximum
        self.setMinimumHeight(22)
        self.setMaximumHeight(24)
        if tip:
            self.setToolTip(tip)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        num_w = 34
        name_w = max(int(w * 0.48), min(152, w - num_w - 60))      # room for the longest skill names
        p.setPen(QColor(T("text2")))
        p.drawText(QRectF(0, 0, name_w, h), int(ALIGN_LEFT.value), self.name)
        col = QColor((attr_color if self.rating else scale_color)(self.value))
        bar_x = name_w + 4
        bar_w = max(10, w - name_w - num_w - 10)
        bar_h = 6
        y = (h - bar_h) / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(T("border_soft"))))
        p.drawRoundedRect(QRectF(bar_x, y, bar_w, bar_h), 3, 3)
        frac = max(0.0, min(1.0, self.value / float(self.maximum)))
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(bar_x, y, bar_w * frac, bar_h), 3, 3)
        f = QFont(p.font())
        f.setBold(True)
        p.setFont(f)
        p.setPen(col)
        p.drawText(QRectF(w - num_w, 0, num_w, h), int(ALIGN_RIGHT.value), str(self.value))
        p.end()


class LineChart(QWidget):
    """Minimal multi-series line chart drawn with QPainter."""

    def __init__(self, parent=None, y_label="", height=220):
        super().__init__(parent)
        self.series = []          # [(name, color, [(x, y), ...])]
        self.y_label = y_label
        self.setMinimumHeight(height)

    def set_series(self, series):
        self.series = series
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        left, right, top, bottom = 46, 14, 14, 28
        pts = [pt for _, _, s in self.series for pt in s]
        p.setPen(QColor(T("muted")))
        if not pts:
            p.drawText(QRectF(0, 0, w, h), int(ALIGN_CENTER.value), "No data yet")
            p.end()
            return
        xs = [x for x, _ in pts]
        ys = [y for _, y in pts]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        if x1 == x0:
            x0, x1 = x0 - 1, x1 + 1
        pad = (y1 - y0) * 0.12 or 4.0
        y0, y1 = y0 - pad, y1 + pad
        pw, ph = w - left - right, h - top - bottom

        def X(x):
            return left + (x - x0) / (x1 - x0) * pw

        def Y(y):
            return top + (1 - (y - y0) / (y1 - y0)) * ph

        grid = QPen(QColor(T("border_soft")))
        grid.setWidth(1)
        for i in range(5):
            gy = top + ph * i / 4
            p.setPen(grid)
            p.drawLine(QPointF(left, gy), QPointF(w - right, gy))
            val = y1 - (y1 - y0) * i / 4
            p.setPen(QColor(T("muted")))
            p.drawText(QRectF(0, gy - 8, left - 6, 16), int(ALIGN_RIGHT.value),
                       f"{val:.0f}" if y1 - y0 >= 8 else f"{val:.1f}")
        step = max(1, int(round((x1 - x0) / 8.0)))
        x = int(x0)
        while x <= x1:
            p.drawText(QRectF(min(X(x) - 20, w - 40), h - bottom + 6, 40, 16), int(ALIGN_CENTER.value), str(x))
            x += step
        for name, color, s in self.series:
            if not s:
                continue
            pen = QPen(QColor(color))
            pen.setWidth(2)
            p.setPen(pen)
            path = QPainterPath()
            path.moveTo(QPointF(X(s[0][0]), Y(s[0][1])))
            for sx, sy in s[1:]:
                path.lineTo(QPointF(X(sx), Y(sy)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            p.setBrush(QBrush(QColor(color)))
            for sx, sy in s:
                p.drawEllipse(QPointF(X(sx), Y(sy)), 2.5, 2.5)
        p.end()


class RadarChart(QWidget):
    """A player's strengths as a shape: one spoke per group of skills, 20 at the center and 100 at the edge."""

    def __init__(self, spokes, height=200):
        super().__init__()
        self.spokes = spokes                     # [(name, value)]
        self.setFixedHeight(height)
        self.setToolTip("\n".join(f"{name}: {value:.0f}" for name, value in spokes))

    def paintEvent(self, event):
        n = len(self.spokes)
        if n < 3:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2, self.height() / 2
        r = min(self.height() / 2 - 20, (self.width() / 2 - 72) / 0.87)

        def at(i, share):
            angle = 2 * math.pi * i / n - math.pi / 2
            return QPointF(cx + r * share * math.cos(angle), cy + r * share * math.sin(angle))

        p.setPen(QPen(QColor(T("border")), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for ring in (0.25, 0.5, 0.75, 1.0):
            p.drawPolygon(QPolygonF([at(i, ring) for i in range(n)]))
        for i in range(n):
            p.drawLine(QPointF(cx, cy), at(i, 1.0))
        fill = QColor(accent())
        fill.setAlpha(70)
        p.setBrush(QBrush(fill))
        p.setPen(QPen(QColor(accent()), 2))
        p.drawPolygon(QPolygonF([at(i, max(0.04, min(1.0, (v - 20) / 80))) for i, (_, v) in enumerate(self.spokes)]))
        p.setPen(QColor(T("text2")))
        for i, (name, _v) in enumerate(self.spokes):
            q = at(i, 1.0)
            side = q.x() - cx
            if abs(side) < 4:
                box = QRectF(cx - 60, q.y() - 19 if q.y() < cy else q.y() + 2, 120, 17)
                align = ALIGN_CENTER
            else:
                box = QRectF(q.x() + 5, q.y() - 8, 90, 16) if side > 0 else QRectF(0, q.y() - 8, q.x() - 5, 16)
                align = ALIGN_LEFT if side > 0 else ALIGN_RIGHT
            p.drawText(box, int(align.value), name)
        p.end()


class MeterBar(QWidget):
    """Horizontal comparison meter (e.g. trade value: give vs get)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.left = 0.0
        self.right = 0.0
        self.setMinimumHeight(16)

    def set_values(self, left, right):
        self.left, self.right = max(0.0, left), max(0.0, right)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        tot = self.left + self.right
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(T("border_soft"))))
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        if tot > 0:
            lw = w * self.left / tot
            p.setBrush(QBrush(QColor(accent())))
            p.drawRoundedRect(QRectF(0, 0, lw, h), h / 2, h / 2)
            p.setBrush(QBrush(QColor(T("gold"))))
            p.drawRoundedRect(QRectF(lw, 0, w - lw, h), h / 2, h / 2)
        p.end()


class PotentialBar(QWidget):
    """His rating (solid) and the room up to his potential (shaded) on one 40-99 scale."""

    LOW, HIGH = 40.0, 99.0

    def __init__(self, ovr, pot, parent=None):
        super().__init__(parent)
        self.ovr, self.pot = ovr, pot
        self.setMinimumHeight(34)
        self.setMinimumWidth(260)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()

        def X(v):
            return (max(self.LOW, min(self.HIGH, v)) - self.LOW) / (self.HIGH - self.LOW) * w
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(T("border_soft"))))
        p.drawRoundedRect(QRectF(0, 0, w, 12), 6, 6)
        if self.pot > self.ovr:
            room = QRectF(0, 0, max(8.0, X(self.pot)), 12)
            p.setOpacity(0.47)
            p.setBrush(rating_brush(overall_color(self.pot), room))
            p.drawRoundedRect(room, 6, 6)
            p.setOpacity(1.0)
        now = QRectF(0, 0, max(8.0, X(self.ovr)), 12)
        p.setBrush(rating_brush(overall_color(self.ovr), now))
        p.drawRoundedRect(now, 6, 6)
        p.setPen(QColor(T("muted")))
        for v in (65, 77, 84, 90):                 # backup, average starter, Pro Bowl, elite
            p.drawLine(QPointF(X(v), 13), QPointF(X(v), 17))
            p.drawText(QRectF(X(v) - 15, 18, 30, 14), int(ALIGN_CENTER.value), str(v))
        p.end()


def filter_chips(options, on_change, initial=None, state_key=None):
    """A row of mutually exclusive chip buttons. Returns (widget, getter).

    With state_key, the choice is remembered between sessions (the getter returns the restored value)."""
    if state_key:
        saved = ui_state.get(f"chips.{state_key}")
        if saved in [v for v, _ in options]:
            initial = saved
    w = QWidget()
    outer = QVBoxLayout(w)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(4)
    per_row = len(options) if len(options) <= 13 else (len(options) + 1) // 2    # long lists: two rows
    buttons = []
    state = {"value": initial if initial is not None else options[0][0]}

    def pick(value):
        state["value"] = value
        if state_key:
            ui_state.set(f"chips.{state_key}", value)
        for b, v in buttons:
            b.setChecked(v == value)
        on_change(value)

    for i, (value, label) in enumerate(options):
        if i % per_row == 0:
            lay = QHBoxLayout()
            lay.setSpacing(6)
            outer.addLayout(lay)
        b = QPushButton(label)
        b.setObjectName("chipbtn")
        b.setCheckable(True)
        b.setChecked(value == state["value"])
        b.clicked.connect(lambda _checked=False, v=value: pick(v))
        lay.addWidget(b)
        buttons.append((b, value))
        if i % per_row == per_row - 1 or i == len(options) - 1:
            lay.addStretch(1)
    w.pick = pick
    return w, (lambda: state["value"])


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item is None:
            break
        w = item.widget()
        if w is not None:
            # Hide, never setParent(None): Qt may still owe the widget a queued show from its layout,
            # and a parentless widget shown pops up as its own little window for a moment.
            w.hide()
            w.deleteLater()
        else:
            child = item.layout()
            if child is not None:
                clear_layout(child)
