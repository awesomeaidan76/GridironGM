"""
ui_depth.py — the Depth Chart: your lineup on the field, one slot's list beside it, every player's rating at
every position, and game day (who dresses). The formations themselves are data in formation.py.
"""
from PyQt6.QtCore import QMimeData, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QDrag, QFont, QKeySequence, QPainter, QPen, QShortcut
from PyQt6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                             QScrollArea, QTabWidget, QVBoxLayout, QWidget)

import formation
import injuries as inj_mod
import packages
import position_fit as fit
import roster_rules as rr
import substitutions as sub
from position_fit import DEPTH_SLOTS, RETURN_SLOTS, STARTERS
from ratings import ATTRIBUTES, POSITIONS, POSITION_NAMES, key_attributes
from settings import settings
from ui_art import face as face_picture, face_icon
from ui_menu import ShortLabel, label as text_label, panel
from ui_screens_club import Screen
from ui_theme import GAP, PAGE, T, accent, attr_color, ovr_color, overall_color
from ui_widgets import (ALIGN_CENTER, ALIGN_RIGHT, Card, DataTable, DragTable, cell, clear_layout, divider, h_label,
                        info, ovr_cell, pot_value_cell, rating_brush)

# ── Depth chart ───────────────────────────────────────────────────────────────

RETURN_SKILLS = ("speed", "acceleration", "agility", "catching", "vision", "stamina", "stiff_arm")
FIT_COLORS = {"Natural": None, "Accomplished": "good", "Competent": None, "Learning": "warn",
              "Awkward": "bad", "Unfamiliar": "bad"}


def slot_name(slot):
    """A depth chart slot in words."""
    if packages.is_package(slot):
        return packages.label(slot)
    return {"KR": "Kick Returner", "PR": "Punt Returner"}.get(slot, POSITION_NAMES.get(slot, slot))


class Spot(QPushButton):
    """One man on the field: his face in the club's ring with his rating there, and under it a plate with his name,
    his spot, the injured starter he replaces and the men behind him in smaller lines."""

    def __init__(self, field, slot, label, p, rating, tag=None, picked=False, behind=()):
        super().__init__(field)
        self.p, self.pid = p, p.id if p is not None else None
        self.field, self.slot, self.label, self.rating = field, slot, label, rating
        self.tag, self.picked = tag, picked
        self.behind = [(q.name.split(" ", 1)[-1], field.rating(q, slot)) for q in behind]
        self.shown, self.face_size = len(self.behind), 48
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAcceptDrops(True)
        self.over = False               # somebody is being dragged over this spot
        self.pressed_at = None
        self.clicked.connect(lambda _c=False: field.on_pick(slot, self.pid))
        if p is not None:
            more = "".join(f"\nBehind him: {q.name} ({field.rating(q, slot)})" for q in behind)
            self.setToolTip(f"{p.name} ({p.position}, {p.ovr} OVR) at {slot_name(slot).lower()}: {rating}"
                            + (f"\nStarting while {tag[0]} is out" if tag else "") + more
                            + "\nClick for this slot's list, double-click for his profile, drag him to another spot.")

    def mouseDoubleClickEvent(self, event):
        if self.pid is not None:
            self.field.on_open(self.pid)

    # Dragging: a man from the list, or from another spot, takes this spot

    def mousePressEvent(self, event):
        self.pressed_at = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        far = self.pressed_at is not None and \
            (event.position().toPoint() - self.pressed_at).manhattanLength() >= QApplication.startDragDistance()
        if not far or self.pid is None or not event.buttons() & Qt.MouseButton.LeftButton:
            super().mouseMoveEvent(event)
            return
        self.pressed_at = None
        self.setDown(False)
        drag = QDrag(self)
        data = QMimeData()
        data.setText(self.p.name)
        drag.setMimeData(data)
        drag.setPixmap(face_picture(self.p, self.field.team.colors, 40))
        self.field.pending = None
        drag.exec(Qt.DropAction.CopyAction)
        # Only now: the drop redraws the field, and with it this very spot
        pending, self.field.pending = self.field.pending, None
        if pending is not None:
            self.field.on_put(*pending)

    def _dragged(self, event):
        """The id of the man being dragged here, or None."""
        source = event.source()
        pid = None
        if isinstance(source, Spot):
            pid = source.pid
        elif isinstance(source, DragTable):
            pid = source.selected_key()
        return None if pid == self.pid else pid

    def _set_over(self, on):
        self.over = on
        self.update()

    def dragEnterEvent(self, event):
        if self._dragged(event) is None:
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        self._set_over(True)

    def dragMoveEvent(self, event):
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()

    def dragLeaveEvent(self, event):
        self._set_over(False)

    def dropEvent(self, event):
        pid, source = self._dragged(event), event.source()
        self._set_over(False)
        if pid is None:
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.CopyAction)        # copy: Qt must not clear the dragged row
        event.accept()
        if isinstance(source, Spot):
            self.field.pending = (self.slot, self.pid, pid)
        else:
            self.field.on_put(self.slot, self.pid, pid)

    @staticmethod
    def rows_high():
        """Heights of the name, the spot under it and one of the men behind him, at the text size in the settings."""
        f = settings["font_size"]
        return f + 4, f, f + 2

    def full_height(self, rows=None, tag=None):
        """Height with `rows` of the men behind him shown (all of them by default)."""
        name, pos, row = self.rows_high()
        n = len(self.behind) if rows is None else rows
        tagged = bool(self.tag) if tag is None else tag
        return self.face_size + name + pos + (row if tagged else 0) + (row * n + 3 if n else 0) + 4

    def fit_to(self, face, height):
        """Use this size of face and show as many of the men behind him as fit; returns the height used."""
        self.face_size = face
        self.shown = len(self.behind)
        while self.shown and self.full_height(self.shown) > height:
            self.shown -= 1
        return self.full_height(self.shown)

    def paintEvent(self, event):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, fs = self.width(), self.height(), self.face_size
        name_h, pos_h, row_h = self.rows_high()
        hover = self.underMouse()
        # The plate, tucked under the face
        edge = accent() if self.picked or self.over else T("bad") if self.tag else \
            T("text2") if self.hasFocus() else T("border")
        q.setPen(QPen(QColor(edge), 2 if self.picked or self.over else 1))
        q.setBrush(QBrush(QColor(T("hover" if hover or self.over else "card"))))
        top = fs - 5
        q.drawRoundedRect(QRectF(1, top, w - 2, h - top - 1), 5, 5)
        # The face in a ring of the club's color
        x0 = (w - fs) / 2
        ring = QColor(accent() if self.picked else self.field.team.colors[1])
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(QBrush(ring))
        q.drawEllipse(QRectF(x0, 0, fs, fs))
        if self.p is not None:
            pic = face_picture(self.p, self.field.team.colors, fs - 6, max(1.0, self.devicePixelRatioF()))
            q.drawPixmap(int(x0) + 3, 3, pic)
        small, bold = QFont(self.font()), QFont(self.font())
        f = settings["font_size"]
        bold.setPixelSize(f)
        bold.setBold(True)
        small.setPixelSize(max(9, f - 2))
        if self.p is not None:
            chip = QRectF(min(w - 27, x0 + fs - 13), fs - 24, 26, 17)
            q.setBrush(rating_brush(overall_color(self.rating), chip))
            q.setPen(QPen(QColor(T("card")), 1))
            q.drawRoundedRect(chip, 3, 3)
            q.setFont(bold)
            q.setPen(QColor(T("ink")))
            q.drawText(chip, int(ALIGN_CENTER.value), str(self.rating))
        y = fs - 2

        def text(line, high, font, color, align=ALIGN_CENTER, right=0):
            q.setFont(font)
            q.setPen(QColor(color))
            room = w - 8 - right
            while q.fontMetrics().horizontalAdvance(line) > room and font.pixelSize() > 10:      # a long name: smaller
                font = QFont(font)
                font.setPixelSize(font.pixelSize() - 1)
                q.setFont(font)
            line = q.fontMetrics().elidedText(line, Qt.TextElideMode.ElideRight, int(room))
            q.drawText(QRectF(4, y, room, high), int(align.value), line)
        text(self.p.name.split(" ", 1)[-1] if self.p is not None else "Nobody", name_h, bold, T("text"))
        y += name_h
        caps = QFont(small)
        caps.setPixelSize(max(9, f - 3))
        caps.setBold(True)
        text(self.label.upper(), pos_h, caps, T("muted"))
        y += pos_h
        if self.tag:
            text(" ".join(self.tag), row_h, caps, T("bad"))
            y += row_h
        if self.shown:
            q.setPen(QPen(QColor(T("border")), 1))
            q.drawLine(5, int(y) + 1, w - 6, int(y) + 1)
            y += 2
        for who, v in self.behind[:self.shown]:
            text(who, row_h, small, T("text2"), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, 20)
            text(str(v), row_h, small, ovr_color(v), ALIGN_RIGHT)
            y += row_h
        q.end()


class Field(QWidget):
    """Your lineup standing on a strip of field, at its line of scrimmage. on_pick(slot, player id) is called when a
    man is clicked, on_put(slot, id of the man there, id of the dragged man) when somebody is dropped on a spot."""

    def __init__(self, on_pick, on_open, on_put):
        super().__init__()
        self.on_pick, self.on_open, self.on_put = on_pick, on_open, on_put
        self.pending = None             # a drop waiting for its drag to end
        self.team = None
        self.unit = "off"
        self.los = None                 # where the line of scrimmage is drawn, in pixels from the top
        self.spots = []                 # [(Spot, across, down)]
        self.setMinimumSize(420, 330)

    @staticmethod
    def rating(p, slot):
        return p.return_rating if slot in RETURN_SLOTS else p.ovr_at(slot)

    def show_lineup(self, team, unit, men, players, hurt, slot, pid, behind=None):
        """hurt: {index in men: (the injured starter he replaces, how long he is out)}; behind: the men behind each spot."""
        for w, _x, _y in self.spots:
            w.hide()
            w.deleteLater()
        self.team, self.unit, self.spots = team, unit, []
        behind = behind or [[] for _ in men]
        picked = [i for i, (m, p) in enumerate(zip(men, players)) if m[0] == slot and p is not None and p.id == pid]
        for i, (m, p) in enumerate(zip(men, players)):
            rating = 0 if p is None else self.rating(p, m[0])
            w = Spot(self, m[0], m[1], p, rating, hurt.get(i), i in picked, behind[i])
            w.show()
            self.spots.append((w, m[2], m[3]))
        self._place()
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place()

    def _place(self):
        if not self.spots:
            return
        w, h = self.width(), self.height()
        # As wide as the two closest men on about the same line allow
        gaps = [abs(x2 - x) for _s, x, y in self.spots for _s2, x2, y2 in self.spots
                if x2 != x and abs(y2 - y) < 0.25]
        edge = min(min(x, 1 - x) for _s, x, _y in self.spots)
        cw = min(150, int(w * min(gaps + [0.25])) - 4, int(w * edge * 2) - 6)
        face = max(34, min(84, cw - 8, int(h * 0.105)))
        for spot, _x, _y in self.spots:
            spot.face_size = face
        # The formation, with its line of scrimmage, fills the field between even margins at the top and bottom
        margin, line = max(12, int(h * 0.055)), 0 if self.unit == "st" else 16
        above = margin + (line if self.unit == "off" else 0)
        below = margin + (line if self.unit == "def" else 0)
        tall = max(spot.full_height() for spot, _x, _y in self.spots)
        rows = {y: int(above + (h - above - below - tall) * y) for _s, _x, y in self.spots}
        boxes = []
        for spot, x, y in self.spots:
            left = max(3, min(w - cw - 3, int(w * x - cw / 2)))
            under = [rows[y2] for _s, x2, y2 in self.spots if y2 > y and abs(x2 - x) * w < cw + 4]
            limit = (min(under) - 5 if under else h - below) - rows[y]
            boxes.append((spot, left, rows[y], spot.fit_to(face, limit)))
        # Men with fewer backups are shorter: share out what that leaves
        down = (h - below - max(top + high for _s, _l, top, high in boxes)) // 2
        for spot, left, top, high in boxes:
            spot.setGeometry(left, top + down, cw, high)
        self.los = {"off": above + down - 9, "def": h - below - down + 9}.get(self.unit)

    def paintEvent(self, event):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        q.fillRect(0, 0, w, h, QColor(T("turf")))
        # Yard lines are counted from the line of scrimmage, one every five yards, with mowing stripes between them
        yd = h / 15
        zero = self.los if self.los is not None else 0
        first = -int(zero / yd) - 1
        for k in range(first - first % 5 - 5, 21, 5):
            if (k // 5) % 2:
                q.fillRect(0, int(zero + k * yd), w, int(5 * yd) + 1, QColor(T("turf_alt")))
        for k in range(first, 17):
            y = int(zero + k * yd)
            if k % 5 == 0:
                q.setPen(QPen(QColor(255, 255, 255, 60), 2))
                q.drawLine(0, y, w, y)
            else:
                q.setPen(QPen(QColor(255, 255, 255, 50), 1))
                for x in (4, w * 0.36, w * 0.64, w - 13):
                    q.drawLine(int(x), y, int(x) + 9, y)
        q.setPen(QPen(QColor(255, 255, 255, 110), 3))
        q.drawLine(1, 0, 1, h)
        q.drawLine(w - 2, 0, w - 2, h)
        if self.los is not None:
            q.setPen(QPen(QColor(accent()), 3))
            q.drawLine(3, int(self.los), w - 4, int(self.los))
            q.setPen(QPen(QColor("#f4e9dc"), 1))                     # the ball
            q.setBrush(QBrush(QColor("#8a4b2a")))
            q.drawEllipse(QRectF(w / 2 - 9, self.los - 6, 18, 11))
            q.drawLine(int(w / 2 - 4), int(self.los), int(w / 2 + 4), int(self.los))
        q.end()


class DepthChartScreen(Screen):
    subtitle = "Click a man for his slot's list. Drag a player onto a spot to start him there."

    def __init__(self, main):
        super().__init__(main)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        page = QWidget()
        page.setObjectName("lines")
        both = QHBoxLayout(page)
        both.setContentsMargins(0, 0, 0, 0)
        both.setSpacing(1)
        # Left: the unit and formation pickers over the field
        left = QVBoxLayout()
        left.setSpacing(0)
        bar = QWidget()
        bar.setObjectName("fieldbar")
        bars = QVBoxLayout(bar)
        bars.setContentsMargins(10, 6, 10, 6)
        bars.setSpacing(5)
        self.form_row = QHBoxLayout()
        self.form_row.setSpacing(5)
        self.kind_row = QHBoxLayout()
        self.kind_row.setSpacing(5)
        bars.addLayout(self.form_row)
        bars.addLayout(self.kind_row)
        self.unit, self.form = "off", "11"
        left.addWidget(bar)
        self.field = Field(self._pick_spot, self.main.open_player, self._put_on_field)
        left.addWidget(self.field, 1)
        both.addLayout(left, 1)
        # Right: one slot's list
        inner, mid = panel(margins=(10, 8, 10, 8))
        side = QScrollArea()                 # scrolls only when the window is too short for all of it
        side.setWidgetResizable(True)
        side.setFrameShape(QScrollArea.Shape.NoFrame)
        side.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side.setWidget(inner)
        self.side = side
        both.addWidget(side)
        top = QHBoxLayout()
        self.slots = QComboBox()
        for s in DEPTH_SLOTS:
            self.slots.addItem(slot_name(s), s)
        self.slots.setMaxVisibleItems(len(DEPTH_SLOTS))
        self.slots.setToolTip("Every slot, packages included. Clicking a man on the field also opens his slot.")
        self.slots.currentIndexChanged.connect(lambda _r: self._show_slot())
        top.addWidget(self.slots, 1)
        self.everyone = QCheckBox("Everyone")
        self.everyone.setToolTip("List the whole roster with each player's rating at this slot, so you can "
                                 "play anyone here.")
        self.everyone.toggled.connect(lambda _c: self._show_slot())
        top.addWidget(self.everyone)
        self.keep_sorted = QCheckBox("Keep auto sorted")
        self.keep_sorted.setToolTip("Every slot stays sorted by rating as players improve, get hurt or "
                                    "join the team. Locked players keep their places.")
        self.keep_sorted.toggled.connect(self._keep_sorted_changed)
        top.addWidget(self.keep_sorted)
        mid.addLayout(top)
        self.order = DragTable(["#", "Name", "Pos", "Slot OVR", "Slot POT", "Fit", "Snap %", "Status"], stretch=7)
        self.order.on_drop = self._drop
        self.order.on_activate = self.main.open_player
        self.order.on_context = self._context_actions
        self.order.setToolTip("Right-click a player to move him to this position for good, train it as his "
                              "second position, or open his profile.")
        self.order.itemSelectionChanged.connect(self._show_fit)
        mid.addWidget(self.order, 3)
        self.fit_note = QLabel("")
        self.fit_note.setObjectName("muted")
        self.fit_note.setWordWrap(True)
        self.fit_note.setTextFormat(Qt.TextFormat.RichText)
        mid.addWidget(self.fit_note)
        btns = QHBoxLayout()
        for label, fn, tip in (
                ("▲ Up", lambda: self._move(-1), "Move up (Ctrl+Up). You can also drag players."),
                ("▼ Down", lambda: self._move(1), "Move down (Ctrl+Down)"),
                ("Make Starter", self._to_top, "Put him first at this slot"),
                ("Lock / Unlock", self._toggle_lock, "Auto sort never moves a locked player")):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            btns.addWidget(b)
        btns.addStretch(1)
        mid.addLayout(btns)
        btns2 = QHBoxLayout()
        for label, fn, tip in (
                ("Add / Remove", self._add_remove, "Add a player from another position to this slot, "
                                                   "or take him off it"),
                ("Auto Sort", self._auto, "Sort this slot by rating at the slot. Players from other "
                                          "positions are added only if clearly better than your starters."),
                ("Auto Sort All", self._auto_all, "Auto sort every slot"),
                ("Reset to Auto", self._reset, "Clear this slot's list: its own position, best first")):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            btns2.addWidget(b)
        btns2.addStretch(1)
        mid.addLayout(btns2)
        mid.addSpacing(6)
        self.compare = QGridLayout()
        self.compare.setContentsMargins(0, 0, 0, 0)
        self.compare.setHorizontalSpacing(10)
        self.compare.setVerticalSpacing(2)
        self.compare.setColumnStretch(0, 1)
        mid.addLayout(self.compare)
        mid.addStretch(1)
        mid.addWidget(divider())
        rules = QGridLayout()
        rules.setContentsMargins(0, 4, 0, 0)
        rules.setHorizontalSpacing(8)
        rules.setVerticalSpacing(4)
        rules.setColumnStretch(1, 1)
        rules.addWidget(h_label("Game day", "h3"), 0, 0, 1, 2)
        rules.addWidget(text_label("Rotation", "sub"), 1, 0)
        self.rot_combo = QComboBox()
        for key, label in (("coach", "Head coach's style"), ("none", "Starters play every snap"),
                           ("light", "Light rotation"), ("normal", "Normal rotation"),
                           ("heavy", "Heavy rotation (keep them fresh)")):
            self.rot_combo.addItem(label, key)
        self.rot_combo.currentIndexChanged.connect(lambda _i: self._rotation_changed())
        rules.addWidget(self.rot_combo, 1, 1)
        rules.addWidget(text_label("Injured players", "sub"), 2, 0)
        self.inj_combo = QComboBox()
        for key, label in (("coach", "Head coach decides"), ("ride", "Play through it when they can"),
                           ("protect", "Protect them (questionable players sit)")):
            self.inj_combo.addItem(label, key)
        self.inj_combo.setToolTip("Who plays through a questionable injury (one game left on the clock) or "
                                  "goes back in after a knock, and how big a lead it takes to send in the "
                                  "backups in the final minute.")
        self.inj_combo.currentIndexChanged.connect(lambda _i: self._injury_policy_changed())
        rules.addWidget(self.inj_combo, 2, 1)
        mid.addLayout(rules)
        self.rot_note = QLabel("")
        self.rot_note.setObjectName("muted")
        self.rot_note.setWordWrap(True)
        mid.addWidget(self.rot_note)
        self.tabs.addTab(page, "Formation")

        mpage = QWidget()
        mlay = QVBoxLayout(mpage)
        mlay.setContentsMargins(*PAGE)
        note = QLabel("Every player's rating at every position today (his own in bold). "
                      "Double-click a rating to put him at that slot.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        mlay.addWidget(note)
        self.matrix = DataTable(["Name", "Pos", "Age"] + POSITIONS, stretch=0)
        self.matrix.remember("depth_matrix")
        self.matrix.cellDoubleClicked.connect(self._matrix_pick)
        mlay.addWidget(self.matrix, 1)
        self.tabs.addTab(mpage, "Position Matrix")
        self._build_game_day()
        self.tabs.currentChanged.connect(lambda _i: (self._fill_matrix(), self._fill_game_day()))
        self.outer.addWidget(self.tabs, 1)
        for keys, d in (("Ctrl+Up", -1), ("Ctrl+Down", 1)):
            sc = QShortcut(QKeySequence(keys), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda d=d: self._move(d))
        self._show_formations()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.side.setFixedWidth(max(490, min(610, int(self.width() * 0.44))))

    def _slot(self):
        return self.slots.currentData() or "QB"

    def _open_slot(self, slot):
        self.slots.setCurrentIndex(DEPTH_SLOTS.index(slot))

    # ── The field ────────────────────────────────────────────────────────────

    def _show_formations(self):
        """The buttons above the field: offense, defense, special teams, then that unit's formations."""
        clear_layout(self.form_row)
        clear_layout(self.kind_row)
        for unit, name in (("off", "Offense"), ("def", "Defense"), ("st", "Special Teams")):
            self._form_button(self.form_row, name, unit == self.unit, lambda unit=unit: self._set_formation(unit),
                              obj="unitbtn")
        self.form_row.addStretch(1)
        self.warn_link = QPushButton("")
        self.warn_link.setObjectName("link")
        self.warn_link.setToolTip("Players out of position or starting twice. Click for the whole lineup.")
        self.warn_link.clicked.connect(lambda _c=False: self.show_game_day())
        self.form_row.addWidget(self.warn_link)
        what = ""
        forms = formation.formations(self.user, self.unit) if self.lg is not None else formation.FORMATIONS[self.unit]
        for name, desc, _men in forms:
            if self.unit != "st":
                self._form_button(self.kind_row, name, name == self.form,
                                  lambda n=name: self._set_formation(self.unit, n), desc)
            if name == self.form:
                what = desc
        self.form_note = ShortLabel(what if self.unit == "st" else
                                    f"{self.form}{' personnel' if self.form.isdigit() else ''} · {what}", "muted")
        self.kind_row.addSpacing(6)
        self.kind_row.addWidget(self.form_note, 1)

    def _form_button(self, row, text, on, fn, tip="", obj="chipbtn"):
        b = QPushButton(text)
        b.setObjectName(obj)
        b.setCheckable(True)
        b.setChecked(on)
        b.setToolTip(tip)
        b.clicked.connect(lambda _c=False: fn())
        row.addWidget(b)

    def _set_formation(self, unit, name=None):
        self.unit, self.form = unit, name or formation.FORMATIONS[unit][0][0]
        men = next(f[2] for f in formation.FORMATIONS[unit] if f[0] == self.form)
        slots = [m[0] for m in men]
        if self._slot() in slots:
            self._show_slot()
        else:
            self._open_slot(slots[0])

    def _pick_spot(self, slot, pid):
        """A man on the field was clicked: his slot's list, with him selected."""
        if slot != self._slot():
            self._open_slot(slot)
        if pid in self._listed_ids:
            self.order.selectRow(self._listed_ids.index(pid))
        self._draw_field()

    def _put_on_field(self, slot, there, pid):
        """A man was dropped on a spot: he takes it, and the man who had it takes his place on the slot's list."""
        if self.user.get_player(pid) is None:
            return
        if slot != self._slot():
            self._open_slot(slot)
        ids = list(self._listed_ids)
        at = ids.index(there) if there in ids else 0
        if pid in ids:
            i = ids.index(pid)
            ids[i], ids[at] = ids[at], ids[i]
        else:
            ids.insert(at, pid)
        self._set_order(ids, pid)

    def _draw_field(self):
        team, slot = self.user, self._slot()
        self.unit, self.form = formation.where(slot, self.unit, self.form)
        self._show_formations()
        men = next(f[2] for f in formation.formations(team, self.unit) if f[0] == self.form)
        got = self._gd_projection() if self.lg.phase in ("regular", "playoffs") else None
        if got is not None:
            rr.set_inactives(self.lg, team, got["ids"], got["eqb"])
        try:
            players = formation.lineup(team, men)
            behind = formation.backups(team, men, players)
        finally:
            if got is not None:
                rr.clear_inactives(team)
        # In the card of the man who steps in: the starter who is out
        hurt, told = {}, set()
        for s in dict.fromkeys(m[0] for m in men):
            if s in RETURN_SLOTS:
                continue
            spots = [i for i, m in enumerate(men) if m[0] == s]
            out = [p for p in team.full_depth(s)[:len(spots)] if (p.sidelined or p.ir) and p not in players and p.id not in told]
            for i, p in zip(reversed(spots), out):
                wk = (p.injury or {}).get("weeks", 0)
                told.add(p.id)
                hurt[i] = (p.name.split(" ", 1)[-1], f"{wk}w" if 0 < wk < 18 else "out")
        pid = self.order.selected_key()
        if pid is None:
            pid = next((p.id for m, p in zip(men, players) if m[0] == slot and p is not None), None)
        self.field.show_lineup(team, self.unit, men, players, hurt, slot, pid, behind)
        n = self.n_warnings
        self.warn_link.setText(f"{n} warning{'s' if n != 1 else ''} ›" if n else "")

    def _show_compare(self):
        """The slot's first men side by side, with the selected one always among them."""
        clear_layout(self.compare)
        slot = self._slot()
        listed = [self.user.get_player(i) for i in self._listed_ids]
        men = [p for p in listed if p is not None][:3]
        p = self.user.get_player(self.order.selected_key()) if self.order.selected_key() is not None else None
        if p is not None and p not in men:
            men = men[:2] + [p]
        if not men:
            return
        keys = RETURN_SKILLS if slot in RETURN_SLOTS else key_attributes(packages.base_of(slot), 10)
        self.compare.addWidget(h_label("Compare", "h3"), 0, 0)
        for c, q in enumerate(men, 1):
            self.compare.addWidget(text_label(q.name.split(" ", 1)[-1], "strong", accent() if q is p else None,
                                              ALIGN_RIGHT), 0, c)
        for c in range(1, 4):
            self.compare.setColumnMinimumWidth(c, 84 if c <= len(men) else 0)
        rows = [("Age", [(str(q.age), None) for q in men])]
        rows += [(ATTRIBUTES[k][0], [(str(q.skill(k)), attr_color(q.skill(k))) for q in men])
                 for k in list(keys) + [k for k in ("stamina",) if k not in keys]]
        for r, (name, values) in enumerate(rows, 1):
            self.compare.addWidget(text_label(name, "sub"), r, 0)
            for c, (v, color) in enumerate(values, 1):
                self.compare.addWidget(text_label(v, "strong", color, ALIGN_RIGHT), r, c)

    def _candidates(self, slot):
        """(players on this slot's list in order, everyone else when the Everyone box is ticked)."""
        team = self.user
        if slot in RETURN_SLOTS:
            listed = formation.return_order(team, slot)
        else:
            listed = team.full_depth(slot)
        others = []
        if self.everyone.isChecked():
            ids = {p.id for p in listed}
            others = sorted((p for p in team.roster if p.id not in ids and not p.ps),
                            key=lambda p: -self._rating(p, slot))
        return listed, others

    def _rating(self, p, slot):
        return p.return_rating if slot in RETURN_SLOTS else p.ovr_at(slot)

    def _fit_cell(self, p, slot):
        if fit.natural(p, slot):
            return cell("Natural" if p.position == packages.base_of(slot) else "", 100)
        fam = fit.familiarity(p, slot)
        label = fit.familiarity_label(fam)
        under, over = fit.size_gap(p, slot)
        size = " · light" if under > 0.05 else " · heavy" if over > 0.05 else ""
        col = FIT_COLORS.get(label)
        if size and col is None:
            col = "warn"
        return cell(f"{label} {fam:.0f}{size}", fam, color=T(col) if col else None,
                    tip=f"Familiarity {fam:.0f}/100 at {slot}" + (f"; {fit.size_note(p, slot)}" if size else ""))

    def _show_slot(self):
        slot = self._slot()
        team = self.user
        pkg = packages.is_package(slot)
        base = packages.base_of(slot)
        self.keep_sorted.blockSignals(True)
        self.keep_sorted.setChecked(bool(team.depth_auto))
        self.keep_sorted.blockSignals(False)
        listed, others = self._candidates(slot)
        self._listed_ids = [p.id for p in listed]
        rows, keys = [], []
        n_start = packages.starters(slot) if pkg else STARTERS.get(slot, 1)
        healthy_rank = 0
        unit = "def_snaps" if base in fit.DEFENSE_SLOTS else "off_snaps"
        team_snaps = max([p.season_stats[unit] for p in team.roster] + [1])
        locks = set((team.depth_locks or {}).get(slot, []))
        two = team.two_slot_starters() if slot not in RETURN_SLOTS else {}
        scouting = team.scouting
        plan = team.inactive_plan or {}
        plan_out = set(plan.get("ids", [])) | ({plan["eqb"]} if plan.get("eqb") is not None else set())
        for i, p in enumerate(listed + others):
            on_list = i < len(listed)
            starter = False
            if on_list and not p.is_injured and not p.holdout and not p.ir and p.id not in plan_out:
                healthy_rank += 1
                starter = healthy_rank <= n_start
            share = 100.0 * p.season_stats[unit] / team_snaps
            elsewhere = [s for s in two.get(p.id, []) if s != slot]
            if p.injury and p.injury.get("play"):
                status, col = f"Playing through {p.injury['name'].lower()}", T("warn")
            elif p.injury and p.injury.get("weeks") == 1 and not p.ir:
                status, col = f"Questionable: {p.injury['name'].lower()} (1w)", T("bad")
            elif p.injury:
                status, col = f"{p.injury['name']} ({max(0, p.injury['weeks'])}w)", T("bad")
            elif p.holdout:
                status, col = "Holding out", T("bad")
            elif p.id in plan_out:
                status, col = "Inactive (your game-day list)", T("bad")
            elif not on_list:
                status, col = "Not on this list", T("muted")
            elif starter and pkg:
                status, col = "In the package", None
            elif starter and elsewhere:
                status, col = f"Also starts at {', '.join(elsewhere)}", T("warn")
            else:
                status, col = "", None             # starters stand out by name (bold, in the accent color)
            worn = sub.load_label(p.load) if not p.injury else ""
            if worn:
                status = f"{status} · {worn}" if status else worn
                col = col or T("warn")
            if p.recovery and not p.injury:
                back = inj_mod.stage(p)        # Limited (first game back) or Returning
                status = f"{status} · {back}" if status else back
                col = col or T("warn")
            own = p.position == base or slot in RETURN_SLOTS
            pos_tip = None if own else f"{p.ovr} at his own position ({p.position})"
            if p.converted_from:
                pos_tip = fit.conversion_status(p) + ("" if own else f"; {p.ovr} at {p.position}")
            if slot in RETURN_SLOTS:
                pot = cell("", 0)
            else:
                top = p.pot_range_at(slot, scouting)[1]
                pot = pot_value_cell(top)
            rows.append([cell((f"{i + 1} 🔒" if p.id in locks else i + 1) if on_list else "—", i,
                              tip="Locked: auto sort never moves him" if p.id in locks else None),
                         cell(p.name, bold=starter, color=accent() if starter else None,
                              tip=("Starter. " if starter else "") + f"Age {p.age}, stamina {p.skill('stamina')}",
                              icon=face_icon(p, team)),
                         cell(p.position + ("*" if p.converted_from else ""),
                              color=None if own else T("warn"), tip=pos_tip),
                         ovr_cell(self._rating(p, slot)), pot, self._fit_cell(p, slot),
                         cell(f"{share:.0f}%" if p.season_stats[unit] else "—", share),
                         cell(status, color=col, tip=status or None)])
            keys.append(p.id)
        self.order.set_rows(rows, keys)
        # As tall as its rows, no taller: what is below follows straight on
        row_h = self.order.verticalHeader().defaultSectionSize()
        cols = range(self.order.columnCount())
        wide = sum(self.order.columnWidth(c) for c in cols if not self.order.isColumnHidden(c))
        bar = 12 if wide > self.order.viewport().width() else 0         # room for the sideways scroll bar
        self.order.setMinimumHeight(row_h * min(6, len(rows)) + 34 + bar)
        self.order.setMaximumHeight(row_h * max(1, len(rows)) + 34 + bar)
        self._show_rotation(slot)
        self._lineup()
        self._show_fit()
        self._draw_field()

    def _show_fit(self):
        """Why the selected player is rated what he is at this slot, and the men beside him."""
        self._show_compare()
        self._write_fit_note()
        self.fit_note.setVisible(bool(self.fit_note.text()))

    def _write_fit_note(self):
        slot = self._slot()
        pid = self.order.selected_key()
        p = self.user.get_player(pid) if pid is not None else None
        if packages.is_package(slot):
            self.fit_note.setText(self._package_note(p, slot))
            return
        if p is None or slot in RETURN_SLOTS:
            self.fit_note.setText("")
            return
        if fit.natural(p, slot):
            self.fit_note.setText(f"<b>{p.name}</b> is a natural {slot}: {p.ovr} OVR.")
            return
        b = fit.breakdown(p, slot)
        who = f"converted from {p.converted_from}" if p.position == slot else f"{p.position} {p.ovr}"
        parts = [f"<b>{p.name}</b> ({who}) at {slot}: the {slot} formula on his "
                 f"attributes gives {b['formula']}"]
        if b["size"]:
            parts.append(f"{b['size']}: {b['after_size'] - b['formula']:+d}")
        parts.append(f"familiarity {b['fam_label']} ({b['familiarity']:.0f}/100): "
                     f"{b['ovr'] - b['after_size']:+d}")
        tail = f" = <b>{b['ovr']}</b> today"
        if b["familiarity"] < 90:
            tail += (f", about {b['after_size']} once he knows the position "
                     f"(roughly {b['weeks_to_learn']} weeks of practice and game reps)")
        if p.train_pos == slot:
            tail += f". He is training {slot} as his second position"
        self.fit_note.setText("; ".join(parts) + tail + ".")

    def _package_note(self, p, slot):
        """What a package list is for, and how the selected player rates in it."""
        base = packages.base_of(slot)
        text = (f"{packages.when(slot)}. Players here play {base} (familiarity and size are his {base}'s) "
                f"and are rated by the {' / '.join(packages.PACKAGE_SLOTS[slot][1])} formula.")
        if p is None:
            return text
        v = p.ovr_at(slot)
        who = f"{p.position} {p.ovr}"
        line = f"<b>{p.name}</b> ({who}) rates <b>{v}</b> as a {packages.best_role(p, slot)}"
        if not fit.natural(p, base):
            fam = fit.familiarity(p, base)
            line += f", still learning {base} ({fit.familiarity_label(fam).lower()}, {fam:.0f}/100)"
            note = fit.size_note(p, base)
            if note:
                line += f"; {note}"
        return line + ". " + text

    ROT_GROUPS = {"DT": "DL", "EDGE": "DL", "LB": "LB", "CB": "DB", "S": "DB", "WR": "WR", "TE": "TE",
                  "RB": "RB", "OT": "OL", "IOL": "OL"}

    def _show_rotation(self, slot):
        grp = self.ROT_GROUPS.get(packages.base_of(slot))
        if grp == "OL":
            grp = None                       # the line plays every snap
        style = sub.coach_rotation(self.user.coach)
        self.rot_combo.setItemText(0, f"Head coach's style ({style.lower()})")
        self.rot_combo.setEnabled(grp is not None)
        self.rot_combo.blockSignals(True)
        cur = (self.user.rotation or {}).get(grp) or "coach" if grp else "coach"
        self.rot_combo.setCurrentIndex(max(0, self.rot_combo.findData(cur)))
        self.rot_combo.blockSignals(False)
        self.inj_combo.blockSignals(True)
        self.inj_combo.setCurrentIndex(max(0, self.inj_combo.findData(self.user.injury_policy or "coach")))
        self.inj_combo.blockSignals(False)
        self.rot_note.setText(f"Rotation applies to the whole {grp} group: backups rest tired starters, mostly "
                              "on early downs." if grp else
                              "Quarterbacks, kickers, returners and the offensive line don't rotate.")
        self.rot_note.setToolTip(
            "Your order decides who plays. Tired players lose speed, strength and technique and get hurt more. "
            "The starters stay in on third down, in the red zone and late in close games. Heavy workloads carry "
            "over to next week." if grp else "Their backups come in only for a blowout's final minute.")

    def _rotation_changed(self):
        grp = self.ROT_GROUPS.get(packages.base_of(self._slot()))
        if not grp:
            return
        team = self.user
        rot = dict(team.rotation or {})
        key = self.rot_combo.currentData()
        if key == "coach":
            rot.pop(grp, None)
        else:
            rot[grp] = key
        team.rotation = rot

    def _injury_policy_changed(self):
        key = self.inj_combo.currentData()
        self.user.injury_policy = None if key == "coach" else key

    def _keep_sorted_changed(self, on):
        self.user.depth_auto = bool(on)
        self._show_slot()

    def _set_order(self, ids, moved=None):
        team = self.user
        slot = self._slot()
        team.depth_overrides[slot] = ids
        if team.depth_auto and moved is not None and slot not in RETURN_SLOTS:
            # with Keep auto sorted on, a player you move by hand is locked where you put him
            locks = dict(team.depth_locks or {})
            mine = list(locks.get(slot, []))
            if moved not in mine:
                mine.append(moved)
            locks[slot] = mine
            team.depth_locks = locks
        self._show_slot()
        if moved in ids:
            self.order.selectRow(ids.index(moved))

    def _move(self, d):
        ids = list(self._listed_ids)
        pid = self.order.selected_key()
        if pid not in ids:
            return
        i = ids.index(pid)
        j = i + d
        if 0 <= j < len(ids):
            ids[i], ids[j] = ids[j], ids[i]
            self._set_order(ids, pid)

    def _to_top(self, pid=None):
        ids = list(self._listed_ids)
        pid = self.order.selected_key() if pid is None else pid
        if pid is None:
            return
        if pid in ids:
            ids.remove(pid)
        self._set_order([pid] + ids, pid)

    def _drop(self, src, dst):
        pid = self.order.key_at(src)
        ids = list(self._listed_ids)
        if pid is None:
            return
        if pid in ids:
            ids.remove(pid)
        ids.insert(min(dst, len(ids)), pid)
        self._set_order(ids, pid)

    def _insert_by_rating(self, slot, p):
        """Put a player on a slot's list where his rating there puts him."""
        team = self.user
        listed = [q for q in self._candidates(slot)[0] if q.id != p.id]
        score = team.depth_score(p, slot) if slot not in RETURN_SLOTS else p.return_rating
        i = next((k for k, q in enumerate(listed)
                  if (team.depth_score(q, slot) if slot not in RETURN_SLOTS else q.return_rating) < score),
                 len(listed))
        ids = [q.id for q in listed]
        ids.insert(i, p.id)
        team.depth_overrides[slot] = ids
        return i

    def _add_remove(self):
        slot = self._slot()
        team = self.user
        pid = self.order.selected_key()
        p = team.get_player(pid) if pid is not None else None
        if p is None:
            return
        if pid in self._listed_ids:
            if p.position == slot or packages.in_pool(p, slot):
                info(self, "Depth Chart", f"{p.name} is a {p.position}, so he stays on this list. "
                                          "Move him down instead.")
                return
            team.depth_overrides[slot] = [i for i in self._listed_ids if i != pid]
            for groups in (team.depth_locks or {},):
                if pid in groups.get(slot, []):
                    groups[slot].remove(pid)
            self._show_slot()
            return
        i = self._insert_by_rating(slot, p)
        self._show_slot()
        self.order.selectRow(i)

    def _toggle_lock(self, pid=None):
        slot = self._slot()
        team = self.user
        pid = self.order.selected_key() if pid is None else pid
        if pid is None or pid not in self._listed_ids or slot in RETURN_SLOTS:
            return
        team.depth_overrides[slot] = list(self._listed_ids)     # the lock holds his current place
        locks = dict(team.depth_locks or {})
        mine = list(locks.get(slot, []))
        if pid in mine:
            mine.remove(pid)
        else:
            mine.append(pid)
        locks[slot] = mine
        team.depth_locks = locks
        self._show_slot()
        self.order.selectRow(self._listed_ids.index(pid))

    def _context_actions(self, pid):
        """Right-click menu for a player on the slot's list: [(label, fn)], None for a separator."""
        p = self.user.get_player(pid)
        if p is None:
            return []
        slot = self._slot()
        acts = [("Open profile", lambda: self.main.open_player(pid))]
        if pid in self._listed_ids:
            acts.append((f"Make starter at {slot}", lambda: self._to_top(pid)))
            if slot not in RETURN_SLOTS:
                locked = pid in (self.user.depth_locks or {}).get(slot, [])
                acts.append(("Unlock" if locked else "Lock in place", lambda: self._toggle_lock(pid)))
        slot = packages.base_of(slot)                   # a package's permanent move is to its base position
        if slot not in RETURN_SLOTS and slot != p.position:
            acts.append((None, None))
            back = " (back to his old position)" if slot == p.converted_from else ""
            acts.append((f"Move to {slot} permanently{back}…", lambda: self._change_position(p, slot)))
            if p.train_pos == slot:
                acts.append((f"Stop training {slot}", lambda: self._set_train(p, None)))
            else:
                acts.append((f"Train {slot} as his second position", lambda: self._set_train(p, slot)))
        return acts

    def _change_position(self, p, slot):
        from ui_dialogs import PositionChangeDialog
        dlg = PositionChangeDialog(self.main, p, slot)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.main.refresh_all()

    def _set_train(self, p, slot):
        p.train_pos = slot
        self._show_slot()

    def _auto(self):
        slot = self._slot()
        if slot in RETURN_SLOTS:
            self._reset()
            return
        self.user.auto_sort(slot)
        self._show_slot()

    def _auto_all(self):
        self.user.auto_sort_all()
        self._show_slot()

    def _reset(self):
        slot = self._slot()
        self.user.depth_overrides.pop(slot, None)
        if self.user.depth_locks:
            self.user.depth_locks.pop(slot, None)
        self._show_slot()

    def _fill_matrix(self):
        if self.tabs.currentIndex() != 1:
            return
        team = self.user
        players = [p for p in team.roster if not p.ps]
        players.sort(key=lambda p: (POSITIONS.index(p.position), -p.ca))
        rows, keys = [], []
        for p in players:
            row = [cell(p.name), cell(p.position, POSITIONS.index(p.position)), p.age]
            for slot in POSITIONS:
                v = p.ovr_at(slot)
                c = ovr_cell(v)
                if slot == p.position:
                    c["tip"] = fit.conversion_status(p) or "His own position"
                else:
                    c["bold"] = False
                    c["tip"] = f"{fit.familiarity_label(fit.familiarity(p, slot))} at {slot}"
                row.append(c)
            rows.append(row)
            keys.append(p.id)
        self.matrix.set_rows(rows, keys)

    def _matrix_pick(self, row, col):
        if col < 3:
            pid = self.matrix.key_at(row)
            if pid is not None:
                self.main.open_player(pid)
            return
        slot = POSITIONS[col - 3]
        team = self.user
        p = team.get_player(self.matrix.key_at(row))
        if p is None:
            return
        self._open_slot(slot)
        if p.id not in self._listed_ids:
            self._insert_by_rating(slot, p)
        self.tabs.setCurrentIndex(0)
        self._show_slot()
        if p.id in self._listed_ids:
            self.order.selectRow(self._listed_ids.index(p.id))

    def _lineup(self):
        """The lineup that takes the field on game day: after this week's inactives."""
        team = self.user
        got = self._gd_projection() if self.lg.phase in ("regular", "playoffs") else None
        if got is not None:
            rr.set_inactives(self.lg, team, got["ids"], got["eqb"])
        try:
            self._lineup_text(team, got)
        finally:
            if got is not None:
                rr.clear_inactives(team)

    def _lineup_text(self, team, got):
        s = team.starters()
        kr, pr = team.returner("KR"), team.returner("PR")

        def name(p, pos):
            tag = "" if p.position == packages.base_of(pos) else \
                f" <span style='color:{T('warn')}'>({p.position})</span>"
            return f"{p.name}{tag} <span style='color:{ovr_color(p.ovr_at(pos))}'>{p.ovr_at(pos)}</span>"

        def line(pos, players):
            return f"<b>{pos}</b> " + ", ".join(name(p, pos) for p in players)
        off = [line(k, s[k]) for k in ("QB", "RB", "WR", "TE", "OT", "IOL")]
        de = [line(k, s[k]) for k in ("DT", "EDGE", "LB", "CB", "S")]
        st = [line(k, s[k]) for k in ("K", "P")]
        st.append(f"<b>KR</b> {kr.name if kr else '—'} · <b>PR</b> {pr.name if pr else '—'}")
        pk = []
        rb1 = s["RB"][0] if s["RB"] else None
        for slot in packages.PACKAGE_ORDER:
            players = team.lineup(slot, packages.starters(slot))
            if slot in ("3DRB", "PWRB") and players and players[0] is rb1:
                pk.append(f"<b>{slot}</b> <span style='color:{T('muted')}'>the lead back stays on</span>")
            elif players:
                pk.append(f"<b>{slot}</b> " + ", ".join(name(p, slot) for p in players))
            else:
                pk.append(f"<b>{slot}</b> <span style='color:{T('muted')}'>— (filled from {packages.base_of(slot)})</span>")
        warn = []
        byid = {p.id: p for p in team.roster}
        for pid, slots in team.two_slot_starters().items():
            p = byid.get(pid)
            if p is not None:
                warn.append(f"{p.name} starts at {' and '.join(slots)}: one spot per snap, "
                            "and fatigue counts every snap he plays")
        for pos, players in s.items():
            for p in players:
                if fit.natural(p, pos):
                    continue
                fam = fit.familiarity(p, pos)
                if fam < 70:
                    warn.append(f"{p.name} is still learning {pos} ({fit.familiarity_label(fam).lower()}, "
                                f"{fam:.0f}/100): expect penalties and blown assignments")
                note = fit.size_note(p, pos)
                if note:
                    warn.append(f"{p.name} is {note}")
        text = "<br>".join(["<u>Offense</u>"] + off + ["", "<u>Defense</u>"] + de
                           + ["", "<u>Special Teams</u>"] + st + ["", "<u>Packages</u>"] + pk)
        if got is not None:
            byid = {p.id: p for p in team.roster}
            sat = [byid[i] for i in got["ids"] if i in byid]
            text += (f"<br><br><u>Inactive</u> ({got['dressed']} of {got['limit']} dressed)<br>"
                     + (", ".join(f"{p.position} {p.name}" for p in sat) or "nobody"))
            if got["eqb"] is not None and got["eqb"] in byid:
                text += f"<br><b>Emergency QB</b> {byid[got['eqb']].name}"
        if warn:
            text += f"<br><br><span style='color:{T('warn')}'><b>Warnings</b><br>" + \
                "<br>".join("• " + w for w in warn) + "</span>"
        self.lineup_text.setText(text)
        self.n_warnings = len(warn)

    # ── Game Day: inactives ──────────────────────────────────────────────────

    def _build_game_day(self):
        page = QWidget()
        across = QHBoxLayout(page)
        across.setContentsMargins(*PAGE)
        across.setSpacing(GAP)
        lay = QVBoxLayout()
        across.addLayout(lay, 1)
        top = QHBoxLayout()
        top.addWidget(QLabel("Inactives:"))
        self.gd_mode = QComboBox()
        self.gd_mode.addItem("Head coach picks", "coach")
        self.gd_mode.addItem("My list", "mine")
        self.gd_mode.setToolTip("Who picks the players who don't dress. The head coach re-picks every week "
                                "around injuries; your own list stays as you set it (he only sits extra "
                                "players if you are over the limit).")
        self.gd_mode.currentIndexChanged.connect(lambda _i: self._gd_mode_changed())
        top.addWidget(self.gd_mode)
        top.addStretch(1)
        self.gd_summary = h_label("", "h2")
        top.addWidget(self.gd_summary)
        lay.addLayout(top)
        note = QLabel(f"{settings['roster_size'] - rr.GAMEDAY_INACTIVE} of your {settings['roster_size']} "
                      f"dress on game day ({settings['roster_size'] - rr.GAMEDAY_INACTIVE - 1} unless "
                      f"{rr.GAMEDAY_OL} of them are offensive linemen). Hurt players take inactive spots "
                      "first. A third quarterback can be the emergency quarterback: he doesn't count, and "
                      "comes in only if both active quarterbacks are out. Inactive players can't play at "
                      "all: not on offense or defense, special teams, returns or in any package.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.gd_table = DataTable(["Game Day", "Name", "Pos", "Age", "OVR", "Depth", "ST", "Reason"],
                                  stretch=7)
        self.gd_table.remember("depth_gameday")
        self.gd_table.on_activate = lambda pid: self._gd_toggle(pid)
        self.gd_table.on_context = lambda pid: [("Dress / Sit", lambda: self._gd_toggle(pid)),
                                                ("Make emergency quarterback", lambda: self._gd_eqb(pid)),
                                                None, ("Open profile", lambda: self.main.open_player(pid))]
        self.gd_table.setToolTip("Double-click a player to dress or sit him.")
        lay.addWidget(self.gd_table, 1)
        self.gd_warn = QLabel("")
        self.gd_warn.setWordWrap(True)
        self.gd_warn.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self.gd_warn)
        btns = QHBoxLayout()
        for label, fn, tip in (
                ("Dress / Sit", lambda: self._gd_toggle(self.gd_table.selected_key()),
                 "Switch the selected player between active and inactive"),
                ("Emergency QB", lambda: self._gd_eqb(self.gd_table.selected_key()),
                 "Make the selected quarterback the emergency third quarterback (select him again to "
                 "take it away)"),
                ("Use Head Coach's List", self._gd_coach, "Let the head coach pick the inactives every week")):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            btns.addWidget(b)
        btns.addStretch(1)
        lay.addLayout(btns)
        self.lineup = Card("Game-Day Lineup")
        self.lineup_text = QLabel()
        self.lineup_text.setTextFormat(Qt.TextFormat.RichText)
        self.lineup_text.setWordWrap(True)
        self.lineup.add(self.lineup_text)
        self.lineup.body.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.lineup)
        scroll.setFixedWidth(350)
        across.addWidget(scroll)
        self.tabs.addTab(page, "Game Day")
        self._gd_index = self.tabs.count() - 1

    def show_game_day(self):
        self.tabs.setCurrentIndex(self._gd_index)
        self._fill_game_day()

    def _gd_projection(self):
        import front_office as fo
        team = self.user
        plan = team.inactive_plan
        if plan is None:
            return fo.choose_inactives(self.lg, team)
        return fo.choose_inactives(self.lg, team, picks=plan.get("ids", []), eqb=plan.get("eqb"))

    def _gd_mine(self):
        """Switch to the user's own list, starting from what the head coach would do."""
        team = self.user
        if team.inactive_plan is None:
            got = self._gd_projection()
            hurt = {pid for pid, why in got["reasons"].items() if not why.startswith(("Healthy", "Emergency"))}
            team.inactive_plan = {"ids": [pid for pid in got["ids"] if pid not in hurt], "eqb": got["eqb"]}
        return team.inactive_plan

    def _gd_mode_changed(self):
        if self.gd_mode.currentData() == "mine":
            self._gd_mine()
        else:
            self.user.inactive_plan = None
        self._fill_game_day()

    def _gd_toggle(self, pid):
        p = self.user.get_player(pid) if pid is not None else None
        if p is None or not rr.is_active(p):
            return
        if rr.must_sit(p):
            self.main.status(f"{p.name} can't play this week, so he is inactive either way.")
            return
        if self.user.inactive_plan is not None and pid in self._gd_projection()["added"]:
            self.main.status(f"{p.name} sits because your list dresses too many: sit someone else first.")
            return
        plan = self._gd_mine()
        ids = plan.setdefault("ids", [])
        if plan.get("eqb") == pid:
            plan["eqb"] = None
        elif pid in ids:
            ids.remove(pid)
        else:
            ids.append(pid)
        self._fill_game_day()

    def _gd_eqb(self, pid):
        p = self.user.get_player(pid) if pid is not None else None
        if p is None:
            return
        if p.position != "QB":
            self.main.status("Only a quarterback can be the emergency third quarterback.")
            return
        plan = self._gd_mine()
        if plan.get("eqb") == pid:
            plan["eqb"] = None
        else:
            plan["eqb"] = pid
            if pid in plan.get("ids", []):
                plan["ids"].remove(pid)
        self._fill_game_day()

    def _gd_coach(self):
        self.user.inactive_plan = None
        self._fill_game_day()

    def _fill_game_day(self):
        if self.tabs.currentIndex() != self._gd_index:
            return
        import front_office as fo
        team = self.user
        self.gd_mode.blockSignals(True)
        self.gd_mode.setCurrentIndex(0 if team.inactive_plan is None else 1)
        self.gd_mode.blockSignals(False)
        got = self._gd_projection()
        out = set(got["ids"])
        roles = fo._dress_roles(team)
        rank = {}
        for pos in POSITIONS:
            for i, p in enumerate(q for q in team.depth(pos, include_injured=True) if q.position == pos):
                rank[p.id] = i + 1
        rows, keys = [], []
        roster = sorted(rr.gameday_roster(team), key=lambda p: (POSITIONS.index(p.position), rank.get(p.id, 99)))
        for p in roster:
            if p.id == got["eqb"]:
                status, col, order = "Emergency QB", T("warn"), 1
            elif p.id in out:
                status, col, order = "Inactive", T("bad"), 2
            else:
                status, col, order = "Active", T("good"), 0
            if p.injury and p.injury.get("weeks") == 1 and not p.injury.get("play") and not p.holdout:
                why = f"Questionable ({p.injury['name'].lower()}): decided at kickoff"
            else:
                why = got["reasons"].get(p.id) or roles.get(p.id, "")
                if p.id in got["added"]:
                    why += " (the head coach adds him: your list is over the limit)"
            stv = fo.st_value(p) if p.position in fo.ST_POSITIONS else None
            rows.append([cell(status, order, color=col, bold=order != 0), p.name, p.position, p.age,
                         ovr_cell(p.ovr), cell(f"{p.position} #{rank.get(p.id, '—')}", rank.get(p.id, 99)),
                         cell(f"{stv:.0f}" if stv is not None else "—", stv or 0,
                              tip="Special-teams coverage value: speed, tackling, pursuit, strength and awareness"),
                         cell(why, color=T("muted") if order == 0 else None)])
            keys.append(p.id)
        self.gd_table.set_rows(rows, keys)
        n_out = len(out)
        self.gd_summary.setText(f"{got['dressed']} of {got['limit']} dressed · {n_out} inactive"
                                + (" · emergency QB" if got["eqb"] is not None else ""))
        ok, problems, warnings = rr.check_inactives(team, got["ids"], got["eqb"])
        lines = [f"<span style='color:{T('bad')}'>• {x}</span>" for x in problems]
        lines += [f"<span style='color:{T('warn')}'>• {x}</span>" for x in warnings]
        if got["added"]:
            lines.append(f"<span style='color:{T('warn')}'>• Your list dresses too many: the head coach will "
                         f"also sit {', '.join(team.get_player(i).name for i in got['added'])}.</span>")
        elif team.inactive_plan is not None and got["dressed"] < got["limit"]:
            lines.append(f"<span style='color:{T('warn')}'>• {got['limit'] - got['dressed']} game-day spot"
                         f"{'s' if got['limit'] - got['dressed'] != 1 else ''} unused.</span>")
        self.gd_warn.setText("<br>".join(lines))
        self._lineup()

    def refresh(self):
        self._show_slot()
        self._fill_matrix()
        self._fill_game_day()
