"""
ui_widgets.py — reusable widgets: sortable tables, cards, tiles, bars, charts.
"""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QBrush, QPainterPath
from PyQt6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QMenu,
                             QMessageBox, QPushButton, QSizePolicy, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from contracts import fmt_money
from ratings import stars_text
import ui_state
from settings import settings
from ui_theme import T, accent, attr_color, ca_color, ovr_color, fs

USER_ROLE = Qt.ItemDataRole.UserRole
ALIGN_LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
ALIGN_CENTER = Qt.AlignmentFlag.AlignCenter
ALIGN_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


# ── Formatting helpers ────────────────────────────────────────────────────────

def money(v):
    return fmt_money(int(v))


def cell(text, sort=None, color=None, bold=False, tip=None, align=None):
    """A table cell spec: display text plus optional sort key, colour, etc."""
    return {"text": "" if text is None else str(text), "sort": sort, "color": color,
            "bold": bold, "tip": tip, "align": align}


def ovr_cell(v, show=True):
    """A 1-99 rating cell (player OVR, team unit rating, scouted estimate)."""
    if not show:
        from ratings import ovr_tier
        return cell(ovr_tier(v), sort=v)
    return cell(v, sort=v, color=ovr_color(v), bold=True)


def fit_cell(p, team, base=None, show=True):
    """
    Scheme OVR cell: his rating in a team's system (scheme_ovr.py), with how far it is from
    his OVR. base: the OVR shown beside it (the scouts' estimate for another club's player).
    """
    import scheme_ovr
    b = p.ovr if base is None else base
    v = scheme_ovr.scheme_ovr(p, team, b)
    d = v - b
    tip = scheme_ovr.explain(p, team) if team is not None else "A free agent: no system yet."
    if not show:
        from ratings import ovr_tier
        return cell(ovr_tier(v), sort=v, tip=tip)
    text = f"{v} ({d:+d})" if d else f"{v}"
    col = T("good") if d >= 2 else T("bad") if d <= -2 else ovr_color(v)
    return cell(text, sort=v, color=col, bold=True, tip=tip)


def pot_text(p, scouting=10):
    lo, hi = p.scouted_pot_range(scouting)
    return f"{lo}" if lo == hi else f"{lo}–{hi}"


def pot_cell(p, scouting=10):
    lo, hi = p.scouted_pot_range(scouting)
    return cell(pot_text(p, scouting), sort=hi, color=ovr_color((lo + hi) // 2))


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


def team_cell(value, unit, scale=None):
    """Team unit strength shown on the 1-99 team scale (scale: League.unit_scale())."""
    from ratings import unit_ovr
    return ovr_cell(unit_ovr(value, unit, scale))


def attr_cell(v):
    if settings["color_attributes"]:
        return cell(v, sort=v, color=attr_color(v), bold=v >= 75)
    return cell(v, sort=v)






def personality(p):
    """FM-style personality description from hidden traits."""
    h = p.hidden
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
    f.setFrameShape(QFrame.Shape.HLine)
    return f


def confirm(parent, title, text):
    if not settings["confirm_actions"]:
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


class DataTable(QTableWidget):
    """
    Read-only, sortable table. Fill it with set_rows(); each cell is either a
    plain value or a dict from cell(). keys[i] is attached to row i so that
    double-click and selection still work after the user re-sorts.
    """

    def __init__(self, columns, stretch=None, sortable=True, parent=None):
        super().__init__(parent)
        self.columns = list(columns)
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(self.columns)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        hh = self.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        hh.setDefaultAlignment(ALIGN_LEFT)
        if stretch is not None:
            hh.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
        else:
            hh.setStretchLastSection(True)
        row_h = {"compact": 24, "normal": 30, "comfortable": 36}.get(settings["table_density"], 30)
        self.verticalHeader().setDefaultSectionSize(row_h)
        self._sortable = sortable
        self._user_sorted = False
        self._internal = False
        hh.sortIndicatorChanged.connect(self._sort_changed)
        self.cellDoubleClicked.connect(self._double_clicked)
        self.on_activate = None
        self.on_context = None        # key -> [(label, fn)] for a right-click menu (None = separator)
        self._state_key = None
        self._pending_sort = None
        self.setSortingEnabled(False)

    def _sort_changed(self, section, order):
        if not self._internal:
            self._user_sorted = True
            if self._state_key:
                ui_state.set(f"table.{self._state_key}", [int(section), _order_int(order)])

    def remember(self, key):
        """Keep this table's sort order between sessions under `key`."""
        self._state_key = key
        st = ui_state.get(f"table.{key}")
        if isinstance(st, list) and len(st) == 2:
            self._pending_sort = st
            self._apply_pending_sort()

    def _apply_pending_sort(self):
        """Restore a remembered sort once the table has that column (some tables get columns later)."""
        st = self._pending_sort
        if st is None or not 0 <= st[0] < self.columnCount():
            return
        self._pending_sort = None
        self._internal = True
        self.horizontalHeader().setSortIndicator(
            st[0], Qt.SortOrder.DescendingOrder if st[1] else Qt.SortOrder.AscendingOrder)
        self._internal = False
        self._user_sorted = True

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
                if isinstance(value, dict):
                    if value["color"]:
                        item.setForeground(QBrush(QColor(value["color"])))
                    if value["bold"]:
                        item.setFont(bold)
                    if value["tip"]:
                        item.setToolTip(value["tip"])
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
        # Keep the scroll position when the same table is refilled
        bar = self.verticalScrollBar()
        bar.setValue(min(scroll, bar.maximum()))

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
        n = self.rowCount() if max_rows is None else min(self.rowCount(), max_rows)
        h = self.verticalHeader().defaultSectionSize() * n + 34
        self.setMinimumHeight(h)
        self.setMaximumHeight(h)


# ── Containers ────────────────────────────────────────────────────────────────

class Card(QFrame):
    def __init__(self, title=None, right=None, parent=None, margins=14):
        super().__init__(parent)
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(margins, margins - 2, margins, margins)
        self.body.setSpacing(8)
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
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)
        self.lbl = QLabel(label.upper())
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
        c1, c2 = team.colors
        self.setText(team.abbr)
        r = self._size // 2
        self.setStyleSheet(f"background: {c1}; color: #ffffff; border: 2px solid {c2};"
                           f"border-radius: {r}px; font-weight: 800;"
                           f"font-size: {max(8, self._size // 3 - 1)}px;")


class Chip(QLabel):
    def __init__(self, text, color=None, parent=None):
        super().__init__(text, parent)
        self.setObjectName("chip")
        if color:
            self.setStyleSheet(f"color: {color}; border-color: {color};")


# ── Painted widgets ───────────────────────────────────────────────────────────

class AttrBar(QWidget):
    """Name, coloured value and a slim bar — the core of the player profile."""

    def __init__(self, name, value, maximum=100, parent=None, tip=None):
        super().__init__(parent)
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
        name_w = int(w * 0.48)
        p.setPen(QColor(T("text2")))
        p.drawText(QRectF(0, 0, name_w, h), int(ALIGN_LEFT.value), self.name)
        col = QColor(attr_color(self.value) if self.maximum == 100 else ca_color(self.value))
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
        pad = (y1 - y0) * 0.12 or 1.0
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
            p.drawText(QRectF(0, gy - 8, left - 6, 16), int(ALIGN_RIGHT.value), f"{val:.1f}")
        step = max(1, int(round((x1 - x0) / 8.0)))
        x = int(x0)
        while x <= x1:
            p.drawText(QRectF(X(x) - 20, h - bottom + 6, 40, 16), int(ALIGN_CENTER.value), str(x))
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
            p.setBrush(QBrush(QColor(T("info"))))
            p.drawRoundedRect(QRectF(lw, 0, w - lw, h), h / 2, h / 2)
        p.end()


class PotentialBar(QWidget):
    """His rating (solid) and the scouts' range for his potential (shaded band) on one 40-99 scale."""

    LOW, HIGH = 40.0, 99.0

    def __init__(self, ovr, lo, hi, parent=None):
        super().__init__(parent)
        self.ovr, self.lo, self.hi = ovr, lo, hi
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
        if self.hi > self.ovr:
            band = QColor(ovr_color(int((self.lo + self.hi) // 2)))
            band.setAlpha(120)
            p.setBrush(QBrush(band))
            a = X(self.lo)
            p.drawRoundedRect(QRectF(a, 0, max(6.0, X(self.hi) - a), 12), 6, 6)
        p.setBrush(QBrush(QColor(ovr_color(self.ovr))))
        p.drawRoundedRect(QRectF(0, 0, max(8.0, X(self.ovr)), 12), 6, 6)
        p.setPen(QColor(T("muted")))
        for v in (55, 74, 82, 90):                 # backup, average starter, Pro Bowl, elite
            p.drawLine(QPointF(X(v), 13), QPointF(X(v), 17))
            p.drawText(QRectF(X(v) - 15, 18, 30, 14), int(ALIGN_CENTER.value), str(v))
        p.end()


def screen_header(title, subtitle=""):
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 4)
    lay.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("h1")
    lay.addWidget(t)
    s = QLabel(subtitle)
    s.setObjectName("sub")
    lay.addWidget(s)
    w.title_label = t
    w.sub_label = s
    return w


def filter_chips(options, on_change, initial=None, state_key=None):
    """A row of mutually exclusive chip buttons. Returns (widget, getter).

    With state_key, the choice is remembered between sessions (the getter returns the restored value)."""
    if state_key:
        saved = ui_state.get(f"chips.{state_key}")
        if saved in [v for v, _ in options]:
            initial = saved
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)
    buttons = []
    state = {"value": initial if initial is not None else options[0][0]}

    def pick(value):
        state["value"] = value
        if state_key:
            ui_state.set(f"chips.{state_key}", value)
        for b, v in buttons:
            b.setChecked(v == value)
        on_change(value)

    for value, label in options:
        b = QPushButton(label)
        b.setObjectName("chipbtn")
        b.setCheckable(True)
        b.setChecked(value == state["value"])
        b.clicked.connect(lambda _checked=False, v=value: pick(v))
        lay.addWidget(b)
        buttons.append((b, value))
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
            w.setParent(None)
            w.deleteLater()
        else:
            child = item.layout()
            if child is not None:
                clear_layout(child)
