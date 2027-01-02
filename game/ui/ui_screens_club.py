"""
ui_screens_club.py — My Club screens: Inbox, Roster,
Staff, Finances and Cap Planner.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QProgressBar,
                             QPushButton, QScrollArea, QSpinBox,
                             QTabWidget, QVBoxLayout, QWidget)

import capplan
import crowd
import free_agency as fa
import coordinators
import homework
import inbox
import market
import revenue
import roster_rules as rr
import negotiation as nego
import tenders
import trades
import waivers
import menu_summary
import ui_columns
import ui_hover
from coach import COACH_RATINGS, COACH_RATING_LABELS
from contracts import market_value
from ratings import (POSITIONS, key_attributes, attr_abbr)
from settings import settings
from ui_art import Face, face_icon
from ui_card import PlayerCard
from ui_menu import ShortLabel, label, panel
from ui_theme import GAP, PAGE, ROW, T, accent, scale_color
from ui_widgets import (ALIGN_RIGHT, AttrBar, Card, DataTable, LineChart, StatTile, TeamBadge, ovr_cell, cell, clear_layout,
                        confirm, divider, filter_chips, info, money, ovr_text)

POS_GROUP_FILTERS = [("ALL", "All"), ("QB", "QB"), ("RB", "RB/FB"), ("WR", "WR"), ("TE", "TE"),
                     ("OL", "OL"), ("DL", "DL"), ("LB", "LB"), ("DB", "DB"), ("ST", "K/P"),
                     ("INJ", "Injured")]
FILTER_POSITIONS = {"QB": {"QB"}, "RB": {"RB", "FB"}, "WR": {"WR"}, "TE": {"TE"},
                    "OL": {"OT", "IOL"}, "DL": {"DT", "EDGE"}, "LB": {"LB"},
                    "DB": {"CB", "S"}, "ST": {"K", "P"}}


ROSTER_FILTERS = POS_GROUP_FILTERS + [("PS", "Practice"), ("IRL", "IR")]


def pos_matches(p, f):
    if f == "ALL":
        return True
    if f == "INJ":
        return p.is_injured
    if f == "PS":
        return bool(p.ps)
    if f == "IRL":
        return bool(p.ir)
    return p.position in FILTER_POSITIONS.get(f, {f})


class Screen(QWidget):
    subtitle = ""

    def __init__(self, main):
        super().__init__()
        self.setObjectName("screen")
        self.main = main
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(*PAGE)
        self.outer.setSpacing(ROW)
        self.subline = self.subtitle          # shown beside the tabs at the top of the window

    @property
    def lg(self):
        return self.main.lg

    @property
    def user(self):
        return self.main.lg.user_team

    def _cap_moves(self, p):
        """The window that restructures or releases a player."""
        from ui_dialogs import CapMoveDialog
        if CapMoveDialog(self.main, p).exec():
            self.main.refresh_all()

    def set_subtitle(self, text):
        self.subline = text
        self.main.show_note(self)

    def refresh(self):
        pass


# ── News and inbox rows ───────────────────────────────────────────────────────

NEWS_COLORS = {"Injury": "bad", "Championship": "gold", "Awards": "gold", "Hall of Fame": "gold",
               "Trade": "info", "Signing": "info", "Release": "warn", "Coaching": "warn",
               "Draft": "info", "Performance": "good", "Development": "good", "Shortlist": "info",
               "Front Office": "warn", "Locker Room": "warn", "Rivalry": "bad"}


def story_row(main, item, club=True):
    """One news item: the club's badge, what kind of story, its headline and a line of detail."""
    year, wk, cat, text, abbr = item
    title, detail = menu_summary.headline(cat, text)
    row = QFrame()
    row.setObjectName("feedrow")
    lay = QHBoxLayout(row)
    lay.setContentsMargins(2, 5, 2, 6)
    lay.setSpacing(10)
    team = main.lg.teams.get(abbr) if abbr else None
    if club:
        if team is not None:
            lay.addWidget(TeamBadge(team, 28), 0, Qt.AlignmentFlag.AlignTop)
        else:
            lay.addSpacing(38)
    col = QVBoxLayout()
    col.setSpacing(0)
    col.addWidget(label(f"{cat}  <span style='color:{T('muted')}'>{year} · {wk}</span>", "kind",
                        T(NEWS_COLORS.get(cat, "text2"))))
    head = label(title, "strong")
    head.setWordWrap(True)
    col.addWidget(head)
    if detail:
        more = label(detail, "sub")
        more.setWordWrap(True)
        col.addWidget(more)
    lay.addLayout(col, 1)
    return row


# ── Inbox ─────────────────────────────────────────────────────────────────────

PRIORITY_COLORS = {1: "bad", 2: "warn", 3: "info"}
PRIORITY_WORDS = {1: " · act now", 2: " · soon", 3: ""}


def run_inbox_action(main, item, action):
    """Carry out one inbox button: inline actions, dialogs or navigation."""
    lg = main.lg
    if action in inbox.GO:
        main.goto(inbox.GO[action])
        if item["kind"] == "wire":
            main.screens["fa"].show_kind("waivers")
        if action == "go_inactives":
            main.screens["depth"].show_game_day()
        return
    p = lg.find_player(item["pid"]) if item.get("pid") is not None else None
    if action == "open_player":
        if p is not None:
            main.open_player(p.id)
        return
    if action == "negotiate":
        if p is not None:
            from ui_dialogs import OfferDialog
            if OfferDialog(main, p, resign=True).exec():
                main.refresh_all()
        return
    if action == "bid":
        if p is not None:
            from ui_dialogs import OfferDialog
            if OfferDialog(main, p).exec():
                main.refresh_all()
        return
    if action == "accept_offer":
        give, get = market.offer_assets(lg, item["offer"])
        note = "" if any(a is None for a in give + get) else f"\n\n{trades.cap_note(lg, lg.user_team, give, get)}"
        if not confirm(main, "Accept offer", f"Accept this trade?{note}"):
            return
    if action == "tag":
        if p is not None:
            from ui_dialogs import KeepDialog
            if KeepDialog(main, p).exec():
                main.refresh_all()
        return
    ok, msg = inbox.act(lg, item, action)
    if not ok or action in ("accept_offer", "match_sheet", "let_go"):
        info(main, "Inbox", msg)
    main.status(msg)
    main.refresh_all()


KIND_NAMES = {"system": "Coach", "raid": "Practice squad", "wire": "Waivers",
              "offer": "Trade offer", "holdout": "Holdout", "expiring": "Contract", "extension": "Contract",
              "ir": "Injury", "depth": "Depth chart", "roster": "Roster", "cap": "Salary cap", "draft": "Draft"}


def decision_card(main, item):
    """One thing waiting on you: what it is, why, and buttons that settle it."""
    card = QFrame()
    card.setObjectName("decision")
    color = T(PRIORITY_COLORS[item["priority"]])
    card.setStyleSheet(f"QFrame#decision {{ background: {T('bg2')}; border: none; border-radius: 0; "
                       f"border-left: 3px solid {color}; }}")
    col = QVBoxLayout(card)
    col.setContentsMargins(10, 6, 8, 7)
    col.setSpacing(1)
    col.addWidget(label(KIND_NAMES.get(item["kind"], "To do") + PRIORITY_WORDS[item["priority"]], "kind", color))
    title = label(item["title"], "strong")
    title.setWordWrap(True)
    col.addWidget(title)
    detail = ShortLabel(item["detail"], "muted")
    detail.setToolTip(item["detail"])
    col.addWidget(detail)
    row = QHBoxLayout()
    row.setContentsMargins(0, 4, 0, 0)
    row.setSpacing(5)
    for action, name in item["actions"]:
        b = QPushButton(name)
        b.setObjectName("chipbtn")
        b.clicked.connect(lambda _c=False, a=action, i=item: run_inbox_action(main, i, a))
        row.addWidget(b)
    row.addStretch(1)
    col.addLayout(row)
    return card


def scrolled(widget):
    """The widget in a page that scrolls up and down."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(widget)
    return scroll


class InboxScreen(Screen):
    """What waits on you, beside the latest news about your club."""

    def __init__(self, main):
        super().__init__(main)
        body = QHBoxLayout()
        body.setSpacing(GAP)
        self.todo_box, self.todo = self._column(body, "Needs a decision")
        self.news_box, self.news = self._column(body, "Your club's news", "News ›", lambda: main.goto("news"))
        self.outer.addLayout(body, 1)

    def _column(self, body, title, link="", on_link=None):
        box, lay = panel(title, link, on_link)
        inner = QWidget()
        inner.setObjectName("feed")
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 0, 4, 0)
        col.setSpacing(5)
        lay.addWidget(scrolled(inner), 1)
        body.addWidget(box, 1)
        return box, col

    def refresh(self):
        clear_layout(self.todo)
        clear_layout(self.news)
        items = inbox.action_items(self.lg)
        n1 = sum(1 for it in items if it["priority"] == 1)
        self.set_subtitle(f"{len(items)} item{'s' if len(items) != 1 else ''}"
                          f"{f', {n1} need action now' if n1 else ''}")
        for it in items:
            self.todo.addWidget(decision_card(self.main, it))
        if not items:
            self.todo.addWidget(label("Nothing needs a decision right now. You can play on.", "muted"))
        self.todo.addStretch(1)
        me = self.lg.user_abbr
        mine = [n for n in reversed(self.lg.news) if n[4] == me][:25]
        for n in mine:
            self.news.addWidget(story_row(self.main, n, club=False))
        if not mine:
            self.news.addWidget(label("No news about your club yet.", "muted"))
        self.news.addStretch(1)


# ── Roster ────────────────────────────────────────────────────────────────────

# What the roster table shows: a few columns that belong together, so nothing runs off the screen
ROSTER_VIEWS = {
    "overview": ["Name", "#", "Pos", "Age", "OVR", "Sch OVR", "POT", "Best Role", "Morale", "Form", "Status", "Season"],
    "growth": ["Name", "Pos", "Age", "OVR", "Sch OVR", "POT", "Speed", "Trend", "Best Role", "Rep", "Status"],
    "skills": ["Name", "Pos", "Age", "OVR"],
    "contract": ["Name", "Pos", "Age", "OVR", "Salary", "Yrs", "Market Value", "Morale", "Rep", "Status"],
    "stats": ["Name", "Pos", "Age", "OVR", "GP", "GS", "Grade", "Form", "Season"],
}
ROSTER_ATTRIBUTES = ("speed", "acceleration", "agility", "strength", "jumping", "stamina", "injury_resistance",
                     "awareness")


class RosterScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        chips, self.get_filter = filter_chips(ROSTER_FILTERS, self._set_filter, state_key="roster")
        self.filter = self.get_filter()
        views, get_view = filter_chips([(k, k.capitalize()) for k in ROSTER_VIEWS], self._set_view,
                                       state_key="roster_view")
        self.view = get_view()
        self.colset = ui_columns.ColumnSet("roster", ROSTER_VIEWS)
        tops = QHBoxLayout()
        tops.setSpacing(GAP)
        tops.addWidget(chips)
        tops.addStretch(1)
        tops.addWidget(views)
        self.table = DataTable([])
        self.colset.connect(self.table, lambda: self.view, self.refresh)
        tops.addWidget(ui_columns.columns_button(self.table))
        self.outer.addLayout(tops)
        self.table.spread = True
        self.table.on_activate = self.main.open_player
        ui_hover.attach(self.table, main)
        body = QHBoxLayout()
        body.setSpacing(GAP)
        body.addWidget(self.table, 1)
        self.card = PlayerCard(main)
        self.card.pick_first = False            # the buttons below act on the man you clicked, never on a default
        self.card.follow(self.table)
        body.addWidget(self.card)
        self.outer.addLayout(body, 1)
        row = QHBoxLayout()
        self.summary = QLabel("")
        self.summary.setObjectName("sub")
        row.addWidget(self.summary)
        row.addStretch(1)
        view = QPushButton("View Profile")
        view.clicked.connect(lambda: self._with_selected(self.main.open_player))
        row.addWidget(view)
        ir = QPushButton("Injured Reserve")
        ir.setToolTip("Place a player out 4+ weeks on IR, or activate a healthy player from IR")
        ir.clicked.connect(self._toggle_ir)
        row.addWidget(ir)
        ps = QPushButton("Practice Squad")
        ps.setToolTip("Move a young player to the practice squad, or promote one to the active roster")
        ps.clicked.connect(self._toggle_ps)
        row.addWidget(ps)
        rel = QPushButton("Restructure or Release…")
        rel.setObjectName("danger")
        rel.clicked.connect(self._release)
        row.addWidget(rel)
        self.outer.addLayout(row)

    WIDE = 1500                                 # the card needs this much room beside the columns

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.card.setVisible(self.width() >= self.WIDE)

    def _set_filter(self, f):
        self.filter = f
        self.refresh()

    def _set_view(self, view):
        self.view = view
        self.refresh()

    def _with_selected(self, fn):
        pid = self.table.selected_key()
        if pid is not None:
            fn(pid)

    def _selected_player(self):
        pid = self.table.selected_key()
        p = self.lg.find_player(pid) if pid is not None else None
        if p is None or p.team != self.lg.user_abbr:
            return None
        return p

    def _toggle_ir(self):
        p = self._selected_player()
        if p is None:
            return
        if p.ir:
            ok, msg = rr.activate_ir(self.lg, self.user, p)
        else:
            ok, msg = rr.place_ir(self.lg, self.user, p)
        info(self, "Injured reserve", msg)
        self.main.refresh_all()

    def _toggle_ps(self):
        p = self._selected_player()
        if p is None:
            return
        if p.ps:
            ok, msg = rr.promote(self.lg, self.user, p)
        else:
            ok, why = rr.can_move_to_ps(self.lg, self.user, p)
            if not ok:
                info(self, "Practice squad", why)
                return
            if not confirm(self, "Practice squad",
                           f"Move {p.name} to the practice squad? His contract becomes a one-year "
                           f"practice-squad deal ({money(rr.ps_salary(self.lg.salary_cap))})"
                           + (". He goes through waivers first: another club can claim him before the next game"
                              if waivers.subject(self.lg, p) else "")
                           + ". During the season other clubs can sign him to their active roster."):
                return
            ok, msg = rr.move_to_ps(self.lg, self.user, p)
        info(self, "Practice squad", msg)
        self.main.refresh_all()

    def _release(self):
        pid = self.table.selected_key()
        p = self.lg.find_player(pid) if pid is not None else None
        if p is None or p.team != self.lg.user_abbr:
            return
        self._cap_moves(p)

    def refresh(self):
        lg, team = self.lg, self.user
        players = [p for p in team.roster if pos_matches(p, self.filter)]
        players.sort(key=lambda p: (POSITIONS.index(p.position), -p.ca))
        cols = self.colset.columns(self.view)
        if self.view == "skills" and self.colset.chosen("skills") is None:
            # Not chosen by hand: the skills that matter most at the position picked, else the physical ones
            single = None
            if self.filter in FILTER_POSITIONS and len(FILTER_POSITIONS[self.filter]) == 1:
                single = next(iter(FILTER_POSITIONS[self.filter]))
            attrs = key_attributes(single, 12) if single else ROSTER_ATTRIBUTES
            cols = cols + [attr_abbr(a) for a in attrs] + ["Status"]
        if self.table.columns != cols:
            self.table.set_columns(cols)
        ctx = ui_columns.Context(lg, faces=True)
        rows, keys = [], []
        for p in players:
            rows.append([ui_columns.make(c, p, ctx) for c in cols])
            keys.append(p.id)
        self.card.fill(rows, keys)
        if self.card.p is None and keys:                     # nobody clicked yet: the first man, only to look at
            self.card.show_player(lg.find_player(self.table.key_at(0)))
        n = len(team.roster)
        active = fa.active_count(team)
        self.set_subtitle(f"{n} players ({active} active, limit "
                          f"{fa.roster_limit(lg)}) · Double-click a player for his full profile")
        avg_age = sum(p.age for p in team.roster) / max(1, n)
        self.summary.setText(f"Average age {avg_age:.1f} · Practice squad {len(rr.practice_squad(team))}/"
                             f"{rr.ps_size()} · IR {len(rr.injured_reserve(team))} · "
                             f"Cap space {money(team.cap_space(lg.salary_cap))}")


# ── Staff ─────────────────────────────────────────────────────────────────────

COACH_SHORT = {"offense": "Offensive calls", "defense": "Defensive calls", "game_management": "Game mgmt",
               "development": "Development"}


def _drop(layout, index):
    """Take one item out of a layout, with everything in it."""
    item = layout.takeAt(index)
    w = item.widget()
    if w is not None:
        w.hide()                # hide, never setParent(None): see clear_layout
        w.deleteLater()
    elif item.layout() is not None:
        clear_layout(item.layout())


SHORT_ROLE = {"OC": "Off. Coordinator", "DC": "Def. Coordinator"}


class StaffScreen(Screen):
    subtitle = ("Coordinators call the plays, position coaches develop players, scouts learn the "
                "draft class and the owner judges you.")

    def __init__(self, main):
        super().__init__(main)
        self.tabs = QTabWidget()
        self.outer.addWidget(self.tabs, 1)

        # Head coach: yours, the men who are available, and the one you click beside yours
        hc = QWidget()
        body = QHBoxLayout(hc)
        body.setContentsMargins(0, ROW, 0, 0)
        body.setSpacing(GAP)
        left = QVBoxLayout()
        left.setSpacing(GAP)
        box, self.coach_box = panel("Your head coach")
        left.addWidget(box)
        box, self.club_box = panel("Club facilities")
        self.club_box.addStretch(1)
        left.addWidget(box, 1)
        inner = QWidget()
        inner.setObjectName("feed")
        inner.setLayout(left)
        left.setContentsMargins(0, 0, 0, 0)
        left_scroll = scrolled(inner)
        left_scroll.setMinimumWidth(270)
        body.addWidget(left_scroll, 2)
        pool_box, lay = panel("Available head coaches")
        self.pool = DataTable(["Name", "Age", "Overall", "Offense", "Defense", "Dev", "Record",
                               "Scheme"], stretch=0)
        self.pool.optional = (("Record",), ("Dev",), ("Age",), ("Offense", "Defense"))
        self.pool.itemSelectionChanged.connect(self._compare)
        lay.addWidget(self.pool, 1)
        body.addWidget(pool_box, 4)
        box, lay = panel("Compared with your coach")
        self.pick_box = QVBoxLayout()
        self.pick_box.setSpacing(4)
        lay.addLayout(self.pick_box)
        lay.addStretch(1)
        hire = QPushButton("Hire Selected Coach")
        hire.setObjectName("primary")
        hire.clicked.connect(self._hire)
        lay.addWidget(hire)
        box.setMinimumWidth(270)
        body.addWidget(box, 2)
        self.tabs.addTab(hc, "Head Coach")

        # Assistants
        asst = QWidget()
        al = QHBoxLayout(asst)
        al.setContentsMargins(0, ROW, 0, 0)
        al.setSpacing(GAP)
        mine = Card("Your Coaching Staff")
        self.staff_table = DataTable(["Role", "Name", "System", "Age", "Overall", "Teaching", "Tactics",
                                      "Motivation", "Seasons"], stretch=1, sortable=False)
        self.staff_table.optional = (("Seasons",), ("Age",), ("Motivation",))
        self.staff_table.itemSelectionChanged.connect(self._staff_selected)
        mine.add(self.staff_table)
        self.runs = QLabel("")
        self.runs.setObjectName("sub")
        self.runs.setWordWrap(True)
        mine.add(self.runs)
        note = QLabel("Coordinators' tactics drive play-calling; teaching drives development at "
                      "the positions each coach looks after. A coordinator's system counts when your head coach "
                      "leaves that side to him.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        mine.add(note)
        al.addWidget(mine, 3)
        avail = Card("Available")
        self.avail_table = DataTable(["Name", "Role", "System", "Age", "Overall", "Teaching", "Tactics",
                                      "Motivation"], stretch=0)
        self.avail_table.optional = (("Age",), ("Role",), ("Motivation",))
        avail.add(self.avail_table)
        hire_s = QPushButton("Hire for Selected Role")
        hire_s.setObjectName("primary")
        hire_s.clicked.connect(self._hire_staff)
        avail.add(hire_s)
        al.addWidget(avail, 3)
        self.tabs.addTab(asst, "Coaching Staff")

        # Scouts
        sc = QWidget()
        sl = QHBoxLayout(sc)
        sl.setContentsMargins(0, ROW, 0, 0)
        sl.setSpacing(GAP)
        mine_s = Card("Your Scouts")
        self.scout_table = DataTable(["Name", "Age", "Region", "Judge Ability", "Judge Potential", "Arguments"],
                                     stretch=0, sortable=False)
        mine_s.add(self.scout_table)
        row = QHBoxLayout()
        row.addWidget(QLabel("Assign region:"))
        self.region = QComboBox()
        import staff as staff_mod
        for r in staff_mod.REGIONS:
            self.region.addItem(r, r)
        row.addWidget(self.region)
        assign = QPushButton("Assign")
        assign.clicked.connect(self._assign_region)
        row.addWidget(assign)
        fire = QPushButton("Release Scout")
        fire.clicked.connect(self._fire_scout)
        row.addWidget(fire)
        mine_s.body.addLayout(row)
        self.scout_note = QLabel()
        self.scout_note.setObjectName("muted")
        self.scout_note.setWordWrap(True)
        mine_s.add(self.scout_note)
        sl.addWidget(mine_s, 1)
        pool_s = Card("Available Scouts")
        self.scout_pool = DataTable(["Name", "Age", "Region", "Judge Ability", "Judge Potential", "Arguments"],
                                    stretch=0)
        pool_s.add(self.scout_pool)
        hire_sc = QPushButton("Hire Scout")
        hire_sc.setObjectName("primary")
        hire_sc.clicked.connect(self._hire_scout)
        pool_s.add(hire_sc)
        sl.addWidget(pool_s, 1)
        self.tabs.addTab(sc, "Scouting")

        # Owner
        ow = QWidget()
        ol = QHBoxLayout(ow)
        ol.setContentsMargins(0, ROW, 0, 0)
        ol.setSpacing(GAP)
        box, lay = panel("Owner")
        self.owner_box = QVBoxLayout()
        self.owner_box.setSpacing(4)
        lay.addLayout(self.owner_box)
        self.conf_bar = AttrBar("Confidence in you", 50, rating=False)
        lay.addWidget(self.conf_bar)
        lay.addStretch(1)
        ol.addWidget(box, 2)
        box, lay = panel("Your record as general manager")
        self.gm_table = DataTable(["Year", "Team", "Record", "Goal", "Met", "Confidence"],
                                  stretch=3, sortable=False)
        lay.addWidget(self.gm_table, 1)
        ol.addWidget(box, 3)
        self.tabs.addTab(ow, "Owner")

    # ── Refresh ─────────────────────────────────────────────────────────────

    def refresh(self):
        import staff as staff_mod
        staff_mod.ensure_league(self.lg)
        team = self.user
        c = team.coach
        while self.coach_box.count() > 1:          # keep the panel's title
            _drop(self.coach_box, 1)
        self._coach_card(self.coach_box, c)
        from ui_coaching import standing
        standing(self.coach_box, self.lg, team, events=4)
        rows, keys = [], []
        for pc in sorted(self.lg.coach_pool, key=lambda x: -x.overall):
            rows.append([cell(pc.name, icon=face_icon(pc, team, coach=True)), pc.age, cell(f"{pc.overall:.1f}", pc.overall, bold=True),
                         pc.ratings["offense"], pc.ratings["defense"], pc.ratings["development"],
                         pc.record_str, f"{pc.off_scheme} / {pc.def_scheme}"])
            keys.append(id(pc))
        self.pool.set_rows(rows, keys)
        if self.pool.selected_key() is None and keys:
            self.pool.selectRow(0)
        self._compare()
        while self.club_box.count() > 1:
            _drop(self.club_box, 1)
        for name, value, shown, why in (
                ("Training", team.facilities * 5, f"{team.facilities}/20", "Speeds up player development."),
                ("Scouting department", team.scouting * 5, f"{team.scouting}/20",
                 "How much every scout learns each week."),
                ("Fan support", team.fan_support, f"{team.fan_support}/100",
                 "Rises with winning and star players, falls back toward the market's own level. Makes free agents "
                 "more willing to sign, and a Showman owner pushes harder for stars when it sags."),
                ("Home atmosphere", crowd.rating(self.lg, team), f"{round(crowd.rating(self.lg, team))}/100",
                 f"{crowd.label(crowd.rating(self.lg, team))}, {crowd.ordinal(crowd.rank(self.lg, team))} in the league. How "
                 "hard the stadium is for visitors: the home edge and the visitors' false starts. It builds over seasons "
                 "of winning and playoff runs and fades over losing ones, around the stadium's own tradition."),
                ("Offensive play-calling", staff_mod.off_calling(team) * 5, f"{staff_mod.off_calling(team):.1f}/20",
                 "Head coach and coordinator combined."),
                ("Defensive play-calling", staff_mod.def_calling(team) * 5, f"{staff_mod.def_calling(team):.1f}/20",
                 "Head coach and coordinator combined.")):
            row = QHBoxLayout()
            row.addWidget(label(name, "strong"))
            row.addStretch(1)
            row.addWidget(label(shown, "strong", scale_color(value)))
            self.club_box.addLayout(row)
            self.club_box.addWidget(_bar(value / 100, scale_color(value)))
            note = label(why, "muted")
            note.setWordWrap(True)
            self.club_box.addWidget(note)
        self.club_box.addStretch(1)
        # Staff
        rows, keys = [], []
        for role, (title, poss, _) in staff_mod.STAFF_ROLES.items():
            m = team.staff[role]
            rows.append([cell(SHORT_ROLE.get(role, title.replace(" Coach", "")), bold=role in ("OC", "DC")), cell(m.name, icon=face_icon(m, team, coach=True)),
                         m.scheme or "", m.age,
                         cell(f"{m.overall:.1f}", m.overall, bold=True), m.r("teaching"),
                         m.r("tactics"), m.r("motivation"), m.seasons])
            keys.append(role)
        self.staff_table.set_rows(rows, keys)
        self.runs.setText(f"Offense: {coordinators.who_text(team, 'off')}.\n"
                          f"Defense: {coordinators.who_text(team, 'def')}.")
        self._staff_selected()
        # Scouts
        rows, keys = [], []
        for s in team.scouts:
            rows.append([cell(s.name, icon=face_icon(s, team, coach=True)), s.age, s.region, s.ability, s.potential,
                         cell(homework.record_text(s), s.right - s.wrong)])
            keys.append(id(s))
        self.scout_table.set_rows(rows, keys)
        covered = sorted({s.region for s in team.scouts})
        missing = [r for r in staff_mod.REGIONS if r not in covered]
        self.scout_note.setText(f"Covered: {', '.join(covered) or 'none'}. "
                                + (f"Not covered: {', '.join(missing)} — prospects there are only "
                                   f"known from film." if missing else "Every region is covered."))
        rows, keys = [], []
        for s in sorted(self.lg.scout_pool, key=lambda x: -x.overall):
            rows.append([cell(s.name, icon=face_icon(s, team, coach=True)), s.age, s.region, s.ability, s.potential,
                         cell(homework.record_text(s), s.right - s.wrong)])
            keys.append(id(s))
        self.scout_pool.set_rows(rows, keys)
        # Owner
        g = self.lg.gm
        exp = g.get("expectation") or {}
        o = team.owner
        patience = "very patient" if o.patience >= 15 else "patient" if o.patience >= 10 else \
            "impatient" if o.patience >= 6 else "ruthless"
        import front_office as fo
        fo.owner_traits(o)
        otype = fo.owner_type(o)
        clear_layout(self.owner_box)
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(Face(o, team, 64, coach=True))
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addWidget(label(o.name, "h2"))
        words.addWidget(label(f"{otype} · {patience}", "sub"))
        head.addLayout(words, 1)
        self.owner_box.addLayout(head)
        kind = label(fo.OWNER_TYPES[otype], "sub")
        kind.setWordWrap(True)
        self.owner_box.addWidget(kind)
        for name, value in (("Ambition", o.ambition), ("Spending", o.spending), ("Meddling", o.meddling)):
            self.owner_box.addWidget(AttrBar(name, value * 5, tip=f"{value}/20", rating=False))
        self.owner_box.addWidget(divider())
        for name, value in ((f"Goal for {exp.get('year', self.lg.year)}", exp.get("label", "—")),
                            ("That is around", f"{exp.get('wins', '?')} wins"),
                            ("Your reputation in the league", f"{g['reputation']}/100")):
            row = QHBoxLayout()
            row.addWidget(label(name, "sub"))
            row.addStretch(1)
            row.addWidget(label(str(value), "strong"))
            self.owner_box.addLayout(row)
        self.conf_bar.value = int(g["confidence"])
        self.conf_bar.update()
        self.gm_table.set_rows([[h["year"], h["team"], h["record"], h["expectation"],
                                 cell("Yes" if h["met"] else "No",
                                      color=T("good") if h["met"] else T("bad")), h["confidence"]]
                                for h in reversed(g["history"])])

    def _coach_card(self, lay, c, rival=None):
        """A coach's face, record and ratings. With a rival, each rating shows how far he is ahead."""
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(Face(c, self.user, 64, coach=True))
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addWidget(ShortLabel(c.name, "h2"))
        words.addWidget(ShortLabel(f"Age {c.age} · {c.record_str} career · {c.titles} titles", "strong"))
        if rival is not None:
            words.addWidget(ShortLabel(f"{c.off_scheme} / {c.def_scheme}", "sub"))
        head.addLayout(words, 1)
        lay.addLayout(head)
        if rival is None:
            lines = [f"Offense: {coordinators.who_text(self.user, 'off')}.",
                     f"Defense: {coordinators.who_text(self.user, 'def')}."]
        else:
            lines = [coordinators.hands_text(c)]
        for text in lines:
            line = label(text, "sub")
            line.setWordWrap(True)
            lay.addWidget(line)
        for r in COACH_RATINGS:
            row = QHBoxLayout()
            row.addWidget(AttrBar(COACH_SHORT.get(r, COACH_RATING_LABELS[r]), c.ratings[r] * 5, tip=f"{c.ratings[r]}/20", rating=False), 1)
            if rival is not None:
                gap = (c.ratings[r] - rival.ratings[r]) * 5
                mark = label(f"{gap:+d}" if gap else "=", "strong",
                             T("good") if gap > 0 else T("bad") if gap < 0 else T("muted"), ALIGN_RIGHT)
                mark.setFixedWidth(34)
                row.addWidget(mark)
            lay.addLayout(row)
        note = f"Reputation {c.reputation}."
        if c.mentor:
            note += f" Learned under {c.mentor} ({c.tree_origin})."
        lay.addWidget(ShortLabel(note, "muted"))

    def _compare(self):
        clear_layout(self.pick_box)
        key = self.pool.selected_key()
        pick = next((c for c in self.lg.coach_pool if id(c) == key), None)
        if pick is None:
            self.pick_box.addWidget(label("Click a coach to compare him.", "muted"))
            return
        self._coach_card(self.pick_box, pick, rival=self.user.coach)

    def _staff_selected(self):
        role = self.staff_table.selected_key()
        pool = [m for m in self.lg.staff_pool if role is None or m.role == role]
        rows, keys = [], []
        for m in sorted(pool, key=lambda x: -x.overall):
            rows.append([cell(m.name, icon=face_icon(m, self.user, coach=True)), m.title, m.scheme or "", m.age, cell(f"{m.overall:.1f}", m.overall, bold=True),
                         m.r("teaching"), m.r("tactics"), m.r("motivation")])
            keys.append(id(m))
        self.avail_table.set_rows(rows, keys)

    def _hire(self):
        key = self.pool.selected_key()
        pick = next((c for c in self.lg.coach_pool if id(c) == key), None)
        if pick is None:
            return
        team = self.user
        if not confirm(self, "Hire coach", f"Fire {team.coach.name} and hire {pick.name}?"):
            return
        old = team.coach
        self.lg.coach_pool.remove(pick)
        import coaching
        coaching.note_departure(self.lg, team, old)
        coaching.leave_in_season(self.lg, team)
        self.lg.coach_pool.append(old)
        pick.team_seasons = 0
        team.coach = pick
        coaching.new_coach(self.lg, team, hired_by="user")
        self.lg.add_news("Coaching", f"{team.full_name} hire {pick.name} as head coach, replacing "
                                     f"{old.name}.", team.abbr)
        self.main.refresh_all()

    def _hire_staff(self):
        import staff as staff_mod
        key = self.avail_table.selected_key()
        m = next((x for x in self.lg.staff_pool if id(x) == key), None)
        if m is None:
            return
        old = self.user.staff[m.role]
        if not confirm(self, "Hire coach", f"Replace {old.name} with {m.name} as {m.title.lower()}? "
                       + coordinators.effect_text(self.lg, self.user, m)):
            return
        staff_mod.hire_staff(self.lg, self.user, m)
        self.main.refresh_all()

    def _scout(self):
        key = self.scout_table.selected_key()
        return next((s for s in self.user.scouts if id(s) == key), None)

    def _assign_region(self):
        s = self._scout()
        if s is None:
            return
        s.region = self.region.currentData()
        self.refresh()

    def _fire_scout(self):
        s = self._scout()
        if s is None or len(self.user.scouts) <= 1:
            return
        if confirm(self, "Release scout", f"Release {s.name}?"):
            self.user.scouts.remove(s)
            self.lg.scout_pool.append(s)
            self.refresh()

    def _hire_scout(self):
        import staff as staff_mod
        key = self.scout_pool.selected_key()
        s = next((x for x in self.lg.scout_pool if id(x) == key), None)
        if s is None:
            return
        ok, msg = staff_mod.hire_scout(self.lg, self.user, s)
        info(self, "Scouting", msg)
        self.refresh()


# ── Finances ──────────────────────────────────────────────────────────────────

SPENDING_GROUPS = [("QB", "Quarterback"), ("RB", "Running backs"), ("WR", "Wide receivers"), ("TE", "Tight ends"),
                   ("OL", "Offensive line"), ("DL", "Defensive line"), ("LB", "Linebackers"),
                   ("DB", "Secondary"), ("ST", "Kickers")]


def _bar(share, color, height=5):
    """A thin bar filled to `share` (0 to 1)."""
    bar = QProgressBar()
    bar.setRange(0, 1000)
    bar.setValue(round(1000 * min(1.0, max(0.0, share))))
    bar.setTextVisible(False)
    bar.setFixedHeight(height)
    bar.setStyleSheet(f"QProgressBar {{ background: {T('bg2')}; border: none; border-radius: 2px; }} "
                      f"QProgressBar::chunk {{ background: {color}; border-radius: 2px; }}")
    return bar


FINANCE_COLUMNS = ["Name", "Pos", "Age", "OVR", "Salary", "Yrs", "Market Value", "Value / Cost", "Morale", "Status"]


class FinancesScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        tiles = QHBoxLayout()
        tiles.setSpacing(GAP)
        self.t_cap = StatTile("Salary Cap")
        self.t_pay = StatTile("Payroll")
        self.t_space = StatTile("Cap Space")
        self.t_dead = StatTile("Dead Cap")
        self.t_next = StatTile("Committed Next Year")
        for t in (self.t_cap, self.t_pay, self.t_space, self.t_dead, self.t_next):
            tiles.addWidget(t)
        self.outer.addLayout(tiles)
        chips, get = filter_chips([("all", "All Contracts"), ("expiring", "Expiring"),
                                   ("rookie", "Rookie Deals")], self._set_filter, state_key="finances")
        self.filter = get()
        self.colset = ui_columns.ColumnSet("finances", {"contracts": FINANCE_COLUMNS})
        self.table = DataTable(FINANCE_COLUMNS, stretch=0)
        self.colset.connect(self.table, lambda: "contracts", self.refresh)
        ui_hover.attach(self.table, main)
        self.table.on_activate = self.main.open_player
        tops = QHBoxLayout()
        tops.addWidget(chips)
        tops.addStretch(1)
        tops.addWidget(ui_columns.columns_button(self.table))
        self.outer.addLayout(tops)
        body = QHBoxLayout()
        body.setSpacing(GAP)
        body.addWidget(self.table, 1)
        spend_box, lay = panel("Spending by position", "share of the cap")
        spend_box.setFixedWidth(300)
        inner = QWidget()
        inner.setObjectName("feed")
        self.spending = QVBoxLayout(inner)
        self.spending.setContentsMargins(0, 0, 6, 0)
        self.spending.setSpacing(5)
        lay.addWidget(scrolled(inner), 1)
        body.addWidget(spend_box)
        self.outer.addLayout(body, 1)
        row = QHBoxLayout()
        self.note = QLabel("")
        self.note.setObjectName("sub")
        self.note.setWordWrap(True)
        row.addWidget(self.note, 1)
        ext = QPushButton("Re-sign / Extend…")
        ext.setObjectName("primary")
        ext.clicked.connect(self._extend)
        row.addWidget(ext)
        tag = QPushButton("Tag or Tender…")
        tag.setToolTip("In the re-signing window: tag an expiring player, tender one with three seasons or fewer, "
                       "or decide a first-round pick's fifth-year option")
        tag.clicked.connect(self._tag)
        row.addWidget(tag)
        rel = QPushButton("Restructure or Release…")
        rel.setObjectName("danger")
        rel.clicked.connect(self._release)
        row.addWidget(rel)
        self.outer.addLayout(row)

    def _set_filter(self, f):
        self.filter = f
        self.refresh()

    def _tag(self):
        p = self._selected()
        if p is None:
            return
        if not tenders.options(self.lg, self.user, p):
            info(self, "Tag or tender", "Select a player whose contract is expiring, or a first-round pick with one year "
                                        "left, during the re-signing window.")
            return
        from ui_dialogs import KeepDialog
        if KeepDialog(self.main, p).exec():
            self.main.refresh_all()

    def refresh(self):
        lg, team = self.lg, self.user
        cap = lg.salary_cap
        limit = team.cap_limit(cap)
        self.t_cap.set(money(limit), f"Includes {money(team.cap_carry)} rolled over" if team.cap_carry else "")
        self.t_pay.set(money(team.payroll), f"{team.payroll / limit * 100:.0f}% of cap")
        space = team.cap_space(cap)
        self.t_space.set(money(space), color=T("good") if space >= 0 else T("bad"))
        self.t_dead.set(money(team.dead_cap), f"{money(team.dead_next)} more next season" if team.dead_next
                        else "Released players this season")
        nxt = sum(nego.yearly(p.contract, 2)[1] for p in team.roster)
        ahead = capplan.projected_caps(lg, 2)[1]
        self.t_next.set(money(nxt), f"{money(ahead - nxt - team.dead_next)} projected space")
        cols = self.colset.columns("contracts")
        if self.table.columns != cols:
            self.table.set_columns(cols)
        # Columns the user picked himself are never left out for lack of room
        self.table.optional = () if self.colset.chosen("contracts") else (("Morale",), ("Age",), ("Market Value",))
        ctx, own = ui_columns.Context(lg, faces=True), {"Status": self._contract_status}
        rows, keys = [], []
        for p in sorted(team.roster, key=lambda p: -p.salary):
            expiring = p.id in lg.expiring or (p.contract and p.contract["years"] <= 0)
            if self.filter == "expiring" and not expiring:
                continue
            if self.filter == "rookie" and not p.on_rookie_deal:
                continue
            rows.append([ui_columns.make(c, p, ctx, own) for c in cols])
            keys.append(p.id)
        self.table.set_rows(rows, keys)
        self._spending()
        n_exp = sum(1 for p in team.roster if p.id in lg.expiring)
        if lg.phase in ("season_end", "resign"):
            self.note.setText(f"{n_exp} expiring contracts. Re-sign players before continuing past "
                              f"the re-signing window, or they will test free agency.")
        else:
            self.note.setText("Players with one year left can be extended. Value / Cost compares "
                              "market value to salary — above 1.0x is a bargain.")
        self.set_subtitle(f"{len(team.roster)} contracts")

    def _contract_status(self, p, ctx):
        expiring = p.id in ctx.lg.expiring or (p.contract and p.contract["years"] <= 0)
        text = "HOLDOUT" if p.holdout else "EXPIRING" if expiring else \
            tenders.tag_word(p) or ("Option used" if p.contract and p.contract.get("option") == "used" else
                                    "Rookie" if p.on_rookie_deal else "")
        return cell(text, color=T("bad") if p.holdout else T("warn") if expiring else None)

    def _spending(self):
        """Your money by position group against what the average club spends there."""
        clear_layout(self.spending)
        lg = self.lg
        group_of = {pos: g for g, poss in FILTER_POSITIONS.items() for pos in poss}
        mine, league = {}, {}
        for t in lg.teams.values():
            for p in t.roster:
                g = group_of.get(p.position, "ST")
                league[g] = league.get(g, 0) + p.salary
                if t is self.user:
                    mine[g] = mine.get(g, 0) + p.salary
        cap = lg.salary_cap
        top = max([v / cap for v in mine.values()] + [v / cap / len(lg.teams) for v in league.values()] + [0.01])
        for g, title in SPENDING_GROUPS:
            me, avg = mine.get(g, 0) / cap, league.get(g, 0) / cap / len(lg.teams)
            row = QHBoxLayout()
            row.addWidget(label(title, "strong"))
            row.addStretch(1)
            row.addWidget(label(money(mine.get(g, 0)), "strong"))
            row.addWidget(label(f"{me * 100:.0f}%", "muted"))
            self.spending.addLayout(row)
            self.spending.addWidget(_bar(me / top, accent()))
            self.spending.addWidget(_bar(avg / top, T("muted")))
            self.spending.addWidget(label(f"Average club {avg * 100:.0f}%", "muted"))
        self.spending.addStretch(1)

    def _selected(self):
        pid = self.table.selected_key()
        return self.lg.find_player(pid) if pid is not None else None

    def _extend(self):
        p = self._selected()
        if p is None:
            return
        if p.contract and p.contract["years"] > 1 and p.id not in self.lg.expiring and not p.holdout:
            info(self, "Not yet", f"{p.name} still has {p.contract['years']} years left. "
                                  f"Extensions open in the final year of a deal.")
            return
        from ui_dialogs import OfferDialog
        dlg = OfferDialog(self.main, p, resign=True)
        if dlg.exec():
            self.main.refresh_all()

    def _release(self):
        p = self._selected()
        if p is None:
            return
        self._cap_moves(p)


# ── League money ──────────────────────────────────────────────────────────────

class LeagueMoneyScreen(Screen):
    subtitle = "What the league earns, how the clubs share it and the salary cap it pays for."

    def __init__(self, main):
        super().__init__(main)
        tiles = QHBoxLayout()
        tiles.setSpacing(GAP)
        self.t_cap = StatTile("Salary Cap")
        self.t_total = StatTile("League Revenue")
        self.t_tv = StatTile("Television Deal")
        self.t_interest = StatTile("Interest in the League")
        self.t_mine = StatTile("Your Club's Income")
        for t in (self.t_cap, self.t_total, self.t_tv, self.t_interest, self.t_mine):
            tiles.addWidget(t)
        self.outer.addLayout(tiles)
        body = QHBoxLayout()
        body.setSpacing(GAP)
        box, lay = panel("Salary cap by season", "in millions, gray is projected")
        self.chart = LineChart(height=240)
        lay.addWidget(self.chart)
        self.years = DataTable(["Season", "Cap", "Change", "Revenue", "Shared", "Local"], stretch=0)
        self.years.header_tips = {
            "Season": "The season the money was earned in and the cap applied to.", "Cap": "What each club could spend.",
            "Change": "Against the season before.", "Revenue": "Everything the league earned.",
            "Shared": "National money, mostly television, split evenly between the clubs.",
            "Local": "Tickets and stadium money."}
        lay.addWidget(self.years, 1)
        body.addWidget(box, 1)
        box, lay = panel("Income by club", "a season, in millions")
        self.clubs = DataTable(["Club", "Fans", "Shared", "Tickets", "Stadium", "Total", "Rolled over"], stretch=0)
        self.clubs.header_tips = {
            "Club": "Double-click for the club's page.", "Fans": "Fan support, which decides ticket and stadium money.",
            "Shared": "Its even share of the national money.",
            "Tickets": "Two thirds of its home gate, plus its share of what visiting clubs are owed.",
            "Stadium": "Suites, sponsors, parking and food. The home club keeps all of it.",
            "Total": "All of it.", "Rolled over": "Unused cap room carried into this season."}
        self.clubs.on_activate = self.main.open_team
        lay.addWidget(self.clubs, 1)
        body.addWidget(box, 1)
        self.outer.addLayout(body, 1)

    def refresh(self):
        lg, team = self.lg, self.user
        b = revenue.books(lg)
        hist = b["history"]
        lead = lg.cap_year or lg.year
        ahead = {"year": lead, "cap": lg.salary_cap, "national": b["deal"]["pays"], "local": b["local"] * b["interest"]}
        ahead["total"] = ahead["national"] + ahead["local"]
        last = hist[-1] if hist else ahead
        caps = [(h["year"], h["cap"]) for h in hist] + [(lead, lg.salary_cap)]
        up = (caps[-1][1] / caps[-2][1] - 1) * 100 if len(caps) > 1 else None
        self.t_cap.set(money(lg.salary_cap), f"{caps[-1][0]} season" + (f", {up:+.1f}%" if up is not None else ""))
        self.t_total.set(revenue.fmt_big(last["total"]), f"{last['year']} season" + ("" if hist else ", expected"))
        d = b["deal"]
        self.t_tv.set(revenue.fmt_big(d["pays"]), f"a season, through {d['start'] + d['years'] - 1}")
        i = b["interest"]
        self.t_interest.set("High" if i > 1.05 else "Good" if i > 1.01 else "Steady" if i >= 0.97 else "Low",
                            "Close games, scoring, stars")
        income = {a: t.income for a, t in lg.teams.items()}
        if not all(income.values()):                # nothing booked yet: what this season should bring
            income = revenue.split(lg, ahead["national"], ahead["local"])
        ranked = sorted(lg.teams.values(), key=lambda t: -income[t.abbr]["total"])
        self.t_mine.set(money(income[team.abbr]["total"]),
                        f"#{ranked.index(team) + 1} of {len(ranked)}" + ("" if hist else ", expected"))
        coming = [(lead + k, c) for k, c in enumerate(revenue.project(lg, 5))]
        self.chart.set_series([("Cap", accent(), [(y, c / 1e6) for y, c in caps]),
                               ("Projected", T("muted"), [(y, c / 1e6) for y, c in coming])])
        rows = [[cell(f"{lead} (expected)", lead), cell(money(lg.salary_cap), lg.salary_cap),
                 cell("—" if up is None else f"{up:+.1f}%", up or 0)] +
                [cell(revenue.fmt_big(ahead[key]), ahead[key]) for key in ("total", "national", "local")]]
        for k, h in enumerate(hist):
            ch = (h["cap"] / hist[k - 1]["cap"] - 1) * 100 if k else None
            rows.append([h["year"], cell(money(h["cap"]), h["cap"]),
                         cell("—" if ch is None else f"{ch:+.1f}%", ch or 0)] +
                        [cell(revenue.fmt_big(h[key]), h[key]) for key in ("total", "national", "local")])
        self.years.set_rows(rows[:1] + rows[:0:-1])
        rows, keys = [], []
        for t in ranked:
            inc = income[t.abbr]
            rows.append([cell(t.full_name, color=accent() if t is team else None, bold=t is team), int(t.fan_support)] +
                        [cell(f"{inc[k] / 1e6:.0f}", inc[k])
                         for k in ("national", "gate", "venue", "total")] +
                        [cell(f"{t.cap_carry / 1e6:.1f}", t.cap_carry)])
            keys.append(t.abbr)
        self.clubs.set_rows(rows, keys)


# ── Cap planner ───────────────────────────────────────────────────────────────

PLAN_YEARS = 5


class CapPlannerScreen(Screen):
    subtitle = "Committed money, dead money and expiring deals for the next five seasons."

    def __init__(self, main):
        super().__init__(main)
        self.what_if = {}
        top = Card("Cap by Season")
        self.summary = DataTable([""] + [""] * PLAN_YEARS, stretch=0, sortable=False)
        top.add(self.summary)
        self.outer.addWidget(top)

        self.table = DataTable(["Name", "Pos", "Age", "OVR"] + [""] * PLAN_YEARS + ["Cut now"], stretch=0)
        self.table.on_activate = self.main.open_player
        ui_hover.attach(self.table, main)
        self.outer.addWidget(self.table, 1)

        wi = Card("What if I extend him?")
        row = QHBoxLayout()
        row.setSpacing(8)
        self.who = QComboBox()
        self.who.setMinimumWidth(260)
        self.who.currentIndexChanged.connect(lambda _i: self._ask())
        row.addWidget(self.who)
        row.addWidget(QLabel("Years"))
        self.years = QSpinBox()
        self.years.setRange(1, 5)
        row.addWidget(self.years)
        row.addWidget(QLabel("Per year"))
        self.apy = QDoubleSpinBox()
        self.apy.setDecimals(2)
        self.apy.setRange(0.5, 120.0)
        self.apy.setSingleStep(0.25)
        self.apy.setSuffix(" M")
        row.addWidget(self.apy)
        prev = QPushButton("Preview")
        prev.setObjectName("primary")
        prev.clicked.connect(self._preview)
        row.addWidget(prev)
        clr = QPushButton("Clear Previews")
        clr.setObjectName("ghost")
        clr.clicked.connect(self._clear)
        row.addWidget(clr)
        neg = QPushButton("Negotiate…")
        neg.clicked.connect(self._negotiate)
        row.addWidget(neg)
        row.addStretch(1)
        wi.body.addLayout(row)
        self.wi_note = QLabel("")
        self.wi_note.setObjectName("muted")
        self.wi_note.setWordWrap(True)
        wi.add(self.wi_note)
        self.outer.addWidget(wi)

    def refresh(self):
        lg, team = self.lg, self.user
        self.what_if = {pid: v for pid, v in self.what_if.items()
                        if (p := lg.find_player(pid)) is not None and p.team == team.abbr}
        pl = capplan.plan(lg, team, PLAN_YEARS, self.what_if)
        seasons = [str(y) for y in pl["seasons"]]
        self.summary.columns = [""] + seasons
        self.summary.header_tips = {y: f"The {y} season, projected from contracts signed today." for y in seasons}
        self.summary.setHorizontalHeaderLabels(self.summary.columns)
        muted = T("muted")
        rows = [
            [cell("Projected cap", color=muted)] + [cell(money(v), v) for v in pl["caps"]],
            [cell("Committed", color=muted)] + [cell(money(v), v) for v in pl["committed"]],
            [cell("Dead money", color=muted)] + [cell(money(v) if v else "—", v) for v in pl["dead"]],
            [cell("Cap space", bold=True)] + [cell(money(v), v, color=T("good") if v >= 0 else T("bad"), bold=True)
                                              for v in pl["space"]],
            [cell("Players under contract", color=muted)] + list(pl["counts"]),
            [cell("Deals ending after season", color=muted)] + [
                cell(str(len(e)), len(e), tip=", ".join(f"{p.position} {p.name}" for p in e[:12]))
                for e in pl["expiring"]],
        ]
        self.summary.set_rows(rows)
        self.summary.fit_height()

        cols = ["Name", "Pos", "Age", "OVR"] + seasons + ["Cut now"]
        self.table.header_tips = {y: f"His cap hit in {y}. Amber marks the final year of his deal." for y in seasons}
        self.table.columns = cols
        self.table.setHorizontalHeaderLabels(cols)
        prows, keys = [], []
        for r in pl["players"]:
            p = r["player"]
            line = [cell(p.name + ("  (preview)" if r["preview"] else ""), icon=face_icon(p, team),
                         color=accent() if r["preview"] else None),
                    cell(p.position, POSITIONS.index(p.position)), p.age, ovr_cell(p.ovr)]
            for k, h in enumerate(r["hits"]):
                final = h and k == r["last"]
                line.append(cell(money(h) if h else "", h,
                                 color=T("warn") if final else None,
                                 tip="Final year of his deal" if final else None))
            line.append(cell(f"saves {money(r['cut_saves'])}" if r["cut_saves"] > 0 else
                             f"costs {money(-r['cut_saves'])}", r["cut_saves"],
                             tip=f"Releasing him now leaves {money(r['cut_dead'])} of dead money"))
            prows.append(line)
            keys.append(p.id)
        self.table.set_rows(prows, keys)
        self._fill_who()
        self.set_subtitle("Future caps are the league's own estimate · "
                          f"amber = final year of a deal · double-click a player for his profile")

    def _fill_who(self):
        lg, team = self.lg, self.user
        cur = self.who.currentData()
        self.who.blockSignals(True)
        self.who.clear()
        cands = sorted((p for p in team.roster if p.contract and
                        (p.contract["years"] <= 2 or p.id in lg.expiring)),
                       key=lambda p: -p.ovr)
        for p in cands:
            self.who.addItem(f"{p.position} {p.name} ({ovr_text(p.ovr)}, {p.contract['years']} yr left)", p.id)
        idx = self.who.findData(cur) if cur is not None else -1
        self.who.setCurrentIndex(idx if idx >= 0 else (0 if cands else -1))
        self.who.blockSignals(False)
        if cur is None or idx < 0:
            self._ask()

    def _player(self):
        pid = self.who.currentData()
        return self.lg.find_player(pid) if pid is not None else None

    def _ask(self):
        p = self._player()
        if p is None:
            self.wi_note.setText("No one is close to the end of his deal.")
            return
        apy, years = capplan.extension_estimate(self.lg, self.user, p)
        self.years.setValue(years)
        self.apy.setValue(round(apy / 1e6, 2))
        dead = capplan.extension_dead_money(p)
        self.wi_note.setText(f"His agent's opening ask: {money(apy)} a year for {years} years. Market value "
                             f"{money(market_value(p, self.lg.salary_cap))}."
                             + (f" Extending now leaves {money(dead)} of his old bonus as dead money this "
                                f"year." if dead else ""))

    def _preview(self):
        p = self._player()
        if p is None:
            return
        self.what_if[p.id] = (int(self.apy.value() * 1e6), self.years.value())
        self.refresh()

    def _clear(self):
        self.what_if = {}
        self.refresh()

    def _negotiate(self):
        p = self._player()
        if p is None:
            return
        from ui_dialogs import OfferDialog
        if OfferDialog(self.main, p, resign=True).exec():
            self.what_if.pop(p.id, None)
            self.main.refresh_all()
