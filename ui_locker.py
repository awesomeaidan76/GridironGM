"""
ui_locker.py — the Locker Room: a club's chemistry and what drives it, its captains, who leads and who
disturbs the room, recent events and the partnerships that run on timing. Shown as the Team > Locker Room
screen for your own club (where you can name your own captains) and as a tab on every club's page.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

import locker_room as lr
import reputation
import ui_hover
from glossary import RATING_DESC
from ui_menu import label, panel
from ui_screens_club import Screen
from ui_theme import GAP, T, morale_color
from ui_widgets import AttrBar, DataTable, cell, clear_layout, info

ROLE_COLORS = {"Captain": "gold", "Leader": "good", "Mentor": "good", "Professional": "good",
               "Disruptive": "bad", "Short fuse": "warn"}


def chem_color(chem):
    if chem >= 64:
        return T("good")
    if chem >= 48:
        return T("text2")
    if chem >= 38:
        return T("warn")
    return T("bad")


def voice_word(v):
    return "Loud" if v >= 2.4 else "Heard" if v >= 1.6 else "Quiet"


def _tip(name):
    return dict(RATING_DESC).get(name, "")


class LockerRoomView(QWidget):
    """Everything about one club's room. `editable` lets the user name his own captains."""

    def __init__(self, main, team, editable=False):
        super().__init__()
        self.main, self.team, self.editable = main, team, editable
        body = QHBoxLayout(self)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(GAP)
        left = QVBoxLayout()
        left.setSpacing(GAP)
        box, self.chem_box = panel("Team chemistry")
        box.setToolTip(_tip("Team chemistry"))
        left.addWidget(box)
        box, self.cap_box = panel("Captains")
        box.setToolTip(_tip("Captains"))
        left.addWidget(box)
        left.addStretch(1)
        body.addLayout(left, 2)

        mid_box, mid = panel("The room")
        self.table = DataTable(["Name", "Pos", "Room role", "Voice", "Morale", "With club"], stretch=0)
        self.table.on_activate = main.open_player
        ui_hover.attach(self.table, main)
        mid.addWidget(self.table, 1)
        if editable:
            row = QHBoxLayout()
            self.cap_btn = QPushButton("Make Captain")
            self.cap_btn.clicked.connect(self._toggle_captain)
            self.table.itemSelectionChanged.connect(self._selected)
            row.addWidget(self.cap_btn)
            auto = QPushButton("Let the Coach Choose")
            auto.setToolTip("Your head coach names his own captains again, now and every summer.")
            auto.clicked.connect(self._coach_choose)
            row.addWidget(auto)
            row.addStretch(1)
            mid.addLayout(row)
        body.addWidget(mid_box, 4)

        right = QVBoxLayout()
        right.setSpacing(GAP)
        box, self.event_box = panel("Recent events")
        right.addWidget(box)
        box, self.pair_box = panel("Partnerships")
        box.setToolTip(_tip("Partnerships"))
        right.addWidget(box)
        right.addStretch(1)
        body.addLayout(right, 3)
        self.refresh()

    @property
    def lg(self):
        return self.main.lg

    def refresh(self):
        lg, team = self.lg, self.team
        lr.ensure(lg)
        for lay in (self.chem_box, self.cap_box, self.event_box, self.pair_box):
            while lay.count() > 1:            # keep the panel's title row
                item = lay.takeAt(1)
                if item.widget() is not None:
                    item.widget().hide()
                    item.widget().deleteLater()
                elif item.layout() is not None:
                    clear_layout(item.layout())
        chem = lr.chemistry(team)
        head = QHBoxLayout()
        big = label(f"{chem:.0f}", "h1", chem_color(chem))
        head.addWidget(big)
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addWidget(label(lr.label(chem), "strong", chem_color(chem)))
        pts = lr.form_points(team)
        words.addWidget(label(f"Worth about {pts:+.1f} points a game" if abs(pts) >= 0.05 else
                              "No edge on game day", "muted"))
        head.addLayout(words, 1)
        self.chem_box.addLayout(head)
        if team.room_quit:
            q = label("Out of the race and no longer playing for the coach.", "sub", T("bad"))
            q.setWordWrap(True)
            self.chem_box.addWidget(q)
        self.chem_box.addWidget(label("What it is heading toward", "strong"))
        for _k, name, v in lr.factors(lg, team):
            line = QHBoxLayout()
            line.addWidget(label(name, "sub"))
            line.addStretch(1)
            line.addWidget(label(f"{v:+.0f}", "strong", T("good") if v >= 1 else T("bad") if v <= -1 else T("text2")))
            w = QWidget()
            line.setContentsMargins(0, 1, 0, 1)
            w.setLayout(line)
            w.setToolTip(_tip(f"Chemistry: {name}"))
            self.chem_box.addWidget(w)

        by_id = {p.id: p for p in team.roster}
        starters = team.starter_ids()
        caps = [by_id[i] for i in (team.captains or []) if i in by_id]
        for p in caps:
            unit = lr.captain_unit(p, starters).title()
            b = QPushButton(f"{p.name}  ·  {p.position}  ·  {unit}")
            b.setObjectName("link")
            b.clicked.connect(lambda _=False, pid=p.id: self.main.open_player(pid))
            self.cap_box.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
        if not caps:
            self.cap_box.addWidget(label("None named.", "muted"))
        who = "You named them." if getattr(team, "user_captains", False) else "Named by the head coach."
        self.cap_box.addWidget(label(who, "muted"))

        rows, keys = [], []
        order = sorted(team.roster, key=lambda p: -lr.voice(team, p, starters))
        for p in order:
            v = lr.voice(team, p, starters)
            role = lr.role(team, p)
            col = ROLE_COLORS.get(role.split(" (")[0])
            yrs = reputation.tenure(p)
            rows.append([p.name, p.position, cell(role, role, color=T(col) if col else None),
                         cell(voice_word(v), round(v, 2)), cell(p.morale, p.morale, color=morale_color(p.morale)),
                         cell(f"{yrs} season{'s' if yrs != 1 else ''}", yrs)])
            keys.append(p.id)
        self.table.set_rows(rows, keys)

        log = [e for e in reversed(team.room_log or []) if e[0] >= lg.year - 1][:8]
        for year, week, _kind, text, effect, _pid in log:
            col = T("good") if effect > 0 else T("bad")
            t = label(f"<span style='color:{T('muted')}'>{year} · wk {week + 1}</span>  {text} "
                      f"<span style='color:{col}'>{effect:+.0f}</span>", "sub")
            t.setTextFormat(Qt.TextFormat.RichText)
            t.setWordWrap(True)
            self.event_box.addWidget(t)
        if not log:
            self.event_box.addWidget(label("Nothing out of the ordinary.", "muted"))

        qb = team.depth("QB")[:1]
        if qb:
            q = qb[0]
            self.pair_box.addWidget(label(f"{q.name} and his receivers", "strong"))
            for mate, n in [x for x in lr.partners(q, team, 8) if x[0].position in ("WR", "TE", "RB", "FB")][:4]:
                self.pair_box.addWidget(AttrBar(f"{mate.name} ({mate.position})", int(round(lr.familiarity(q, mate) * 100)),
                                                tip=f"{n} games together (100 = two seasons or more)"))
        ol = [p for p in team.roster if p.position in ("OT", "IOL") and p.id in starters]
        coh = lr.line_cohesion(ol)
        self.pair_box.addWidget(AttrBar("Offensive line together", int(round(coh * 100)), maximum=100,
                                        tip="How long the starting linemen have played beside each other "
                                            "(100 = two seasons or more for every pair)."))

    def _selected(self):
        pid = self.table.selected_key()
        on = pid in (self.team.captains or [])
        self.cap_btn.setText("Remove Captain" if on else "Make Captain")

    def _toggle_captain(self):
        pid = self.table.selected_key()
        if pid is None:
            return
        caps = list(self.team.captains or [])
        if pid in caps:
            caps.remove(pid)
        elif len(caps) >= lr.MAX_CAPTAINS:
            info(self, "Captains", f"A club can name at most {lr.MAX_CAPTAINS} captains. Remove one first.")
            return
        else:
            caps.append(pid)
        lr.set_captains(self.team, caps)
        self.refresh()
        self._selected()

    def _coach_choose(self):
        self.team.user_captains = False
        lr.name_captains(self.lg, self.team)
        self.refresh()


class LockerRoomScreen(Screen):
    """Team > Locker Room: your own club's room."""
    subtitle = "How your players pull together: chemistry, captains, leaders, trouble and partnerships."

    def __init__(self, main):
        super().__init__(main)
        self.view = None

    def refresh(self):
        team = self.lg.user_team
        if team is None:
            return
        if self.view is None or self.view.team is not team:
            if self.view is not None:
                self.view.deleteLater()
            self.view = LockerRoomView(self.main, team, editable=True)
            self.outer.addWidget(self.view, 1)
        else:
            self.view.refresh()
