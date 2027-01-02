"""
ui_screens_moves.py — Draft, Free Agency and Trades.
"""
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                             QPushButton, QVBoxLayout, QWidget)

import draft as draft_mod
import college
import draft_classes
import homework
import roster_rules as rr
import staff as staff_mod
import negotiation as nego
import tenders
import bidding
import free_agency as fa
import front_office
import trades
import waivers
import ui_columns
import ui_hover
from ratings import POSITIONS
from settings import settings
from ui_screens_club import Screen, POS_GROUP_FILTERS, pos_matches
from ui_art import badge_icon, face_icon
from ui_card import PlayerCard, combine, homework_cells, interest, prospect_view
from ui_menu import ShortLabel, label, panel
from ui_theme import GAP, T, accent
from ui_widgets import (DataTable, MeterBar, ovr_cell, fit_cell, speed_cell, cell, confirm, filter_chips, info,
                        money, personality, USER_ROLE)


# ── Draft ─────────────────────────────────────────────────────────────────────

DRAFT_VIEWS = {
    "board": ["Rank", "Name", "Pos", "Age", "Proj", "OVR est", "POT est", "Speed", "Your Sch", "Hype", "Scouted", "College"],
    "combine": ["Rank", "Name", "Pos", "Age", "OVR est", "40yd", "Bench", "Vert", "Archetype", "Personality", "Region"],
    "homework": ["Rank", "Name", "Pos", "Age", "Proj", "OVR est", "POT est", "Character", "Medical", "Scouts", "Visit"],
    "college": ["Rank", "Name", "Pos", "Age", "OVR est", "College", "Conf", "Record", "GP", "Last Season", "Production",
                "In Context"],
}


HOMEWORK_COLS = ("Character", "Medical", "Scouts", "Visit")
COLLEGE_COLS = ("Conf", "Record", "GP", "Last Season", "Production", "In Context")

# Everything your scouts can tell about a prospect, for the column chooser
DRAFT_COLUMNS = [(c, "Board") for c in ("Rank", "Name", "Pos", "Age", "College", "Region", "Proj", "Hype")] + \
                [(c, "Scouting") for c in ("OVR est", "POT est", "Your Sch", "Speed", "Scouted", "Archetype",
                                           "Personality")] + \
                [(c, "Homework") for c in HOMEWORK_COLS] + \
                [(c, "Combine") for c in ("Ht", "Wt", "40yd", "Bench", "Vert")] + \
                [(c, "College") for c in COLLEGE_COLS]

# Left out first when the window is narrow; the card beside the board shows them all
DRAFT_OPTIONAL = {"board": (("College",), ("Scouted",), ("Hype",), ("Speed",), ("Proj",), ("Your Sch",)),
                  "combine": (("Region",), ("Personality",), ("Archetype",)),
                  "homework": (("Proj",), ("Age",), ("Visit",)),
                  "college": (("Record",), ("Conf",), ("GP",), ("In Context",))}


def college_cells(lg, user, p):
    """The college production view's cells for one prospect: what he did, and your scouts' read of it."""
    rows = college.shown_seasons(lg, p)
    last = next((r for r in reversed(rows) if r["role"] != "Redshirt" and r["gp"]), rows[-1] if rows else None)
    if last is None:
        return {k: "—" for k in ("conf", "record", "gp", "last", "prod", "context")}
    tot = college.totals(rows)
    word = college.production_word(p) if college.season_done(lg, p) else None
    pct = p.college_career.get("pct", 0.5)
    est_ca = staff_mod.estimate(lg, user, p)[0]
    read, diff = college.context_read(lg, user, p, est_ca) if college.season_done(lg, p) else (None, 0.0)
    live = " (so far)" if last.get("live") else ""
    return {
        "conf": college.conference(p.college),
        "record": cell(college.record(last), last["w"] - last["l"],
                       tip=("So far this season" if live else last["post"] or None)),
        "gp": cell(f"{tot['gp']} ({tot['gs']} GS)", tot["gp"]),
        "last": cell(college.line(p.position, last["st"], short=True) if last["st"] else last["role"],
                     college.per_game(p.position, last),
                     tip=f"{last['y']}{live}: " + college.line(p.position, last["st"])),
        "prod": cell(word or "—", pct if word else 0, tip=None if word else "Read when his college season ends",
                     color=None if not word else T("good") if pct >= 0.8 else T("bad") if pct < 0.2 else None),
        "context": cell(read or "—", diff, tip=None if read else "Read when his college season ends",
                        color=T("good") if read and read.startswith("Better") else
                        T("bad") if read and read.startswith("Worse") else None),
    }


class DraftScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        tops = QHBoxLayout()
        chips, get = filter_chips(POS_GROUP_FILTERS[:-1], self._set_filter, state_key="draft")
        self.filter = get()
        tops.addWidget(chips)
        tops.addStretch(1)
        views, get_view = filter_chips([("board", "Board"), ("college", "College production"),
                                        ("combine", "Combine"), ("homework", "Interviews and medicals")], self._set_view,
                                       state_key="draft_view")
        self.view = get_view()
        tops.addWidget(views)
        self.outer.addLayout(tops)
        body = QHBoxLayout()
        body.setSpacing(1)
        self.colset = ui_columns.ColumnSet("draft", DRAFT_VIEWS, only=DRAFT_COLUMNS)
        self.table = DataTable(DRAFT_VIEWS[self.view], stretch=1)
        self.table.on_activate = self.main.open_player
        self.colset.connect(self.table, lambda: self.view, self.refresh)
        ui_hover.attach(self.table, main)
        tops.addWidget(ui_columns.columns_button(self.table))
        clock, lay = panel()
        row = QHBoxLayout()
        row.setSpacing(GAP)
        self.clock_lbl = QLabel()
        self.clock_lbl.setTextFormat(Qt.TextFormat.RichText)
        self.clock_lbl.setWordWrap(True)
        row.addWidget(self.clock_lbl, 1)
        self.sim_btn = QPushButton("Sim to My Next Pick")
        self.sim_btn.clicked.connect(self._sim)
        row.addWidget(self.sim_btn)
        self.auto_btn = QPushButton("Auto-Pick (Best Available)")
        self.auto_btn.clicked.connect(self._auto)
        row.addWidget(self.auto_btn)
        lay.addLayout(row)
        self.class_lbl = QLabel()
        self.class_lbl.setTextFormat(Qt.TextFormat.RichText)
        self.class_lbl.setWordWrap(True)
        self.class_lbl.setObjectName("sub")
        lay.addWidget(self.class_lbl)
        self.outer.addWidget(clock)
        self.outer.setSpacing(1)
        body.addWidget(self.table, 1)
        # Your picks and the log only have something to show once the order is set
        self.picks_side = QWidget()
        self.picks_side.setObjectName("lines")
        self.picks_side.setFixedWidth(250)
        side = QVBoxLayout(self.picks_side)
        side.setContentsMargins(0, 0, 0, 0)
        side.setSpacing(1)
        mine, lay = panel("Your picks")
        self.my_picks = DataTable(["Rd", "Pick", "Player"], stretch=2, sortable=False)
        lay.addWidget(self.my_picks, 1)
        side.addWidget(mine, 1)
        self.log_box, lay = panel("Draft log")
        self.log = DataTable(["Pick", "Team", "Player", "Pos"], stretch=2, sortable=False)
        self.log.on_activate = self.main.open_player
        lay.addWidget(self.log, 1)
        side.addWidget(self.log_box, 1)
        body.addWidget(self.picks_side)
        self.card = PlayerCard(main, "Click a prospect to see what your scouts think of him.")
        self.card.changed = self._shown
        self.focus_btn = QPushButton("Add to Scouting Focus")
        self.focus_btn.setToolTip("Your scouts prioritise focus prospects every week (up to 12)")
        self.focus_btn.clicked.connect(self._focus)
        self.card.extra.addWidget(self.focus_btn)
        self.visit_btn = QPushButton("Bring In for a Visit")
        self.visit_btn.setToolTip(f"Interview him and let your doctors look again. {homework.VISITS} visits a year, between the "
                                  "end of the season and the draft. Your scouts use any you leave.")
        self.visit_btn.clicked.connect(self._visit)
        self.card.extra.addWidget(self.visit_btn)
        self.rest_btn = QPushButton("Let Scouts Choose the Rest")
        self.rest_btn.setToolTip("Your scouts fill the visits you have left: men who could be there for your picks, above all "
                                 "those with a question over them.")
        self.rest_btn.clicked.connect(self._visit_rest)
        self.card.extra.addWidget(self.rest_btn)
        self.pick_btn = QPushButton("Draft Selected Player")
        self.pick_btn.setObjectName("primary")
        self.pick_btn.clicked.connect(self._pick)
        self.card.extra.addWidget(self.pick_btn)
        self.card.follow(self.table)
        body.addWidget(self.card)
        self.outer.addLayout(body, 1)

    def _set_view(self, view):
        self.view = view
        self.refresh()

    def _shown(self, p):
        """Name the buttons after the prospect on the card."""
        self.focus_btn.setEnabled(p is not None)
        self.focus_btn.setText("Remove from Scouting Focus" if p is not None and
                               p.id in (getattr(self.user, "scout_focus", None) or []) else "Add to Scouting Focus")
        left = homework.visits_left(self.lg, self.user)
        seen = p is not None and homework.visited(self.lg, self.user, p)
        self.visit_btn.setVisible(homework.is_open(self.lg))
        self.rest_btn.setVisible(homework.is_open(self.lg) and left > 0)
        self.visit_btn.setEnabled(p is not None and not seen and left > 0)
        self.visit_btn.setText("Has Been In for a Visit" if seen else f"Bring In for a Visit ({left} Left)")
        self.pick_btn.setText(f"Draft {p.name}" if p is not None else "Draft Selected Player")
        self.pick_btn.setEnabled(p is not None and self._on_clock())

    def _on_clock(self):
        cur = draft_mod.current_pick(self.lg)
        return self.lg.phase == "draft" and cur is not None and cur[2] == self.lg.user_abbr

    def _set_filter(self, f):
        self.filter = f
        self.refresh()

    def refresh(self):
        lg = self.lg
        user = self.user
        cls = lg.draft_class
        staff_mod.ensure_league(lg)
        college.ensure_class(lg)
        if not cls:
            self.set_subtitle("The next draft class appears when the new season starts.")
        else:
            focus_n = len(getattr(user, "scout_focus", []))
            self.set_subtitle(f"{lg.year + 1} class · {len(cls)} prospects · focus list {focus_n}/"
                              f"{staff_mod.FOCUS_LIMIT} · scouts in {', '.join(s.region for s in user.scouts)}")
        rec = draft_classes.current(lg) if cls else None
        self.class_lbl.setVisible(rec is not None)
        if rec:
            self.class_lbl.setText(f"<b style='color:{T('text')}'>{rec['label']}</b>: {rec['blurb']}"
                                   + "".join(f" Part of {n[0].lower() + n[1:]}."
                                             for n in draft_classes.era_names(lg, lg.year + 1)))
            self.class_lbl.setToolTip("What the media make of this class from their draft board. They can be wrong.")
        # Hidden before the table is filled: the reports need its room
        self.picks_side.setVisible(bool(lg.draft_order) and (lg.phase == "draft" or self.view != "homework"))
        cols = self.colset.columns(self.view)
        if self.table.columns != cols:
            self.table.set_columns(cols)
        self.table.optional = () if self.colset.chosen(self.view) else DRAFT_OPTIONAL[self.view]
        rows, keys = [], []
        focus = set(getattr(user, "scout_focus", []))
        for p in cls:
            if not pos_matches(p, self.filter):
                continue
            ovr, pot, known = prospect_view(lg, user, p)
            c = combine(lg, p)
            on = p.id in focus
            cc = college_cells(lg, user, p) if any(k in COLLEGE_COLS for k in cols) else {}
            hc = homework_cells(lg, user, p) if any(k in HOMEWORK_COLS for k in cols) else {}
            honour = p.college_honour if college.season_done(lg, p) else None
            made = {
                "Rank": lambda: cell(p.proj_rank, p.proj_rank),
                "Name": lambda: cell(p.name, bold=on, color=accent() if on else None, icon=face_icon(p),
                                     tip="On your scouting focus list" if on else None),
                "Pos": lambda: cell(p.position, POSITIONS.index(p.position)), "Age": lambda: p.age,
                "Proj": lambda: cell(f"R{p.proj_round}" if p.proj_round and p.proj_round <= 7 else "UDFA", p.proj_rank),
                "OVR est": lambda: ovr_cell(ovr), "POT est": lambda: pot, "Speed": lambda: speed_cell(p, user),
                "Your Sch": lambda: fit_cell(p, user, ovr), "Scouted": lambda: known, "College": lambda: p.college,
                "Hype": lambda: cell(p.reputation, p.reputation, bold=bool(honour), tip=honour),
                "Region": lambda: staff_mod.college_region(p.college),
                "40yd": lambda: cell(f"{c['forty']:.2f}" if c.get("forty") else "—", c.get("forty", 99)),
                "Bench": lambda: cell(c.get("bench", "—"), c.get("bench", 0)),
                "Vert": lambda: cell(f"{c['vertical']:.1f}" if c.get("vertical") else "—", c.get("vertical", 0)),
                "Archetype": lambda: p.archetype or "", "Personality": lambda: personality(p, homework.seen_traits(lg, user, p)),
                "Character": lambda: hc["character"], "Medical": lambda: hc["medical"], "Scouts": lambda: hc["scouts"],
                "Visit": lambda: hc["visit"],
                "Conf": lambda: cc["conf"], "Record": lambda: cc["record"], "GP": lambda: cc["gp"],
                "Last Season": lambda: cc["last"], "Production": lambda: cc["prod"], "In Context": lambda: cc["context"],
                "Ht": lambda: cell(p.height_str, p.height), "Wt": lambda: p.weight,
            }
            rows.append([made[k]() for k in cols])
            keys.append(p.id)
        if lg.phase == "draft" and self.card.pick_first:  # on draft day only a clicked man can be drafted,
            self.table.clearSelection()                   # not one left on the card from the season
            self.table.setCurrentCell(-1, -1)
        self.card.pick_first = lg.phase != "draft"
        self.card.fill(rows, keys)
        # Clock
        cur = draft_mod.current_pick(lg)
        on_clock = self._on_clock()
        if lg.phase != "draft":
            order = [o for o in lg.draft_order if o[2] == lg.user_abbr]
            txt = ("Draft order is set. Your picks: " + ", ".join(f"R{r} #{pk}" for r, pk, _ in order[:7])
                   if order else "The draft order is set after the playoffs.")
            self.clock_lbl.setText(txt)
        elif cur is None:
            self.clock_lbl.setText("The draft is complete.")
        else:
            rnd, pk, abbr = cur
            nxt = next((i for i, o in enumerate(lg.draft_order[lg.draft_index:]) if o[2] == lg.user_abbr), None)
            t = lg.teams[abbr]
            self.clock_lbl.setText(
                f"<b>Pick {pk}</b> (Round {rnd}) — <b style='color:{accent() if on_clock else T('text')}'>"
                f"{t.full_name}</b>" + (" · <b>You are on the clock!</b> Select a prospect and draft him."
                                        if on_clock else
                                        (f" · Your next pick is in {nxt} selections." if nxt is not None
                                         else " · You have no picks left.")))
        drafting = lg.phase == "draft"
        self.pick_btn.setVisible(drafting)
        self.auto_btn.setVisible(drafting)
        self.sim_btn.setVisible(drafting)
        self.log_box.setVisible(bool(lg.draft_log))
        self.auto_btn.setEnabled(on_clock)
        self.sim_btn.setEnabled(lg.phase == "draft" and cur is not None and not on_clock)
        mine = []
        made = {(r, pk): (name, pos) for r, pk, a, pid, name, pos in lg.draft_log if a == lg.user_abbr}
        origs = getattr(lg, "draft_orig", []) or [a for _, _, a in lg.draft_order]
        comp = getattr(lg, "draft_comp", set())
        for (r, pk, a), o in zip(lg.draft_order, origs):
            if a == lg.user_abbr:
                pl = made.get((r, pk))
                note = " (comp)" if pk in comp else (f" (from {o})" if o != a else "")
                mine.append([r, f"{pk}{note}", f"{pl[0]} ({pl[1]})" if pl else ""])
        self.my_picks.set_rows(mine)
        self.log.set_rows([[pk, cell(a, icon=badge_icon(lg.teams[a])), name, pos]
                           for r, pk, a, pid, name, pos in reversed(lg.draft_log[-80:])],
                          [pid for r, pk, a, pid, name, pos in reversed(lg.draft_log[-80:])])

    def _focus(self):
        pid = self.table.selected_key()
        if pid is None:
            return
        ok, msg = staff_mod.toggle_focus(self.lg, self.user, pid)
        if not ok:
            info(self, "Scouting", msg)
        self.refresh()

    def _visit(self):
        p = next((x for x in self.lg.draft_class if x.id == self.table.selected_key()), None)
        if p is None:
            return
        ok, msg = homework.invite(self.lg, self.user, p)
        if not ok:
            info(self, "Visits", msg)
        self.refresh()

    def _visit_rest(self):
        homework.staff_visits(self.lg, self.user)
        self.refresh()

    def _pick(self):
        lg = self.lg
        pid = self.table.selected_key()
        p = next((x for x in lg.draft_class if x.id == pid), None)
        if p is None:
            info(self, "Draft", "Select a prospect in the table first.")
            return
        cur = draft_mod.current_pick(lg)
        if not cur or cur[2] != lg.user_abbr:
            return
        draft_mod.make_pick(lg, lg.user_abbr, p)
        draft_mod.sim_until_user(lg)
        self.main.refresh_all()

    def _sim(self):
        draft_mod.sim_until_user(self.lg)
        self.main.refresh_all()

    def _auto(self):
        lg = self.lg
        cur = draft_mod.current_pick(lg)
        if cur and cur[2] == lg.user_abbr:
            draft_mod.auto_pick_for_user(lg)
            draft_mod.sim_until_user(lg)
            self.main.refresh_all()


# ── Free agency ───────────────────────────────────────────────────────────────

FA_COLUMNS = ["Name", "Pos", "Age", "OVR", "Your Sch", "POT", "Speed", "Trend", "Asking", "Rivals", "Your Offer",
              "Market Value", "Interest", "Rights", "Personality", "Archetype"]
SIGNED_COLUMNS = ["Name", "Pos", "Age", "OVR", "Signed With", "Deal"]


def _asking(p, ctx):
    if p.waived:
        return cell(waivers.contract_text(p), waivers.claim_salary(p), tip="You take over the contract he has.")
    if p.ps:
        return cell(money(waivers.raid_salary(ctx.lg)), waivers.raid_salary(ctx.lg))
    ask = fa.asking(ctx.lg, p)
    return cell(money(ask), ask)


def _interest(p, ctx):
    if p.waived:
        mine = waivers.claim_of(ctx.lg, p) is not None
        return cell("Claimed" if mine else "—", 2 if mine else 0, color=T("good") if mine else None)
    word, appeal, color = interest(ctx.lg, ctx.user, p)
    return cell(word, appeal, color=color)


def _rights(p, ctx):
    """Free to sign anywhere, or a rival's restricted player and the pick he costs."""
    if p.waived:
        return cell(f"{p.waived['from']} · waivers", 7, color=T("warn"), tip="Claims are settled before the next game: "
                    "the worst club that wants him gets him.")
    if p.ps and p.team:
        return cell(f"{p.team} · practice squad", 6, color=T("warn"),
                    tip="You can sign him to your active roster. His club may promote him to keep him.")
    if p.team is None:
        return cell("Free", 9)
    rnd = tenders.compensation(p)
    return cell(p.team + (f" · Rd {rnd}" if rnd else ""), rnd or 8, color=T("warn"),
                tip="He is a restricted free agent. If he signs your offer sheet, his club can match it and keep him"
                    + (f"; if it doesn't, it gets your next round {rnd} pick." if rnd else ", or lose him for nothing."))


def _rivals(p, ctx):
    """How many CPU clubs have an offer in, and about what the best one pays."""
    n, about = bidding.interest(ctx.lg, p)
    return cell(f"{n} · {money(about)}", about, color=T("warn") if n >= 3 else None) if n else cell("", 0)


def _your_offer(p, ctx):
    b = bidding.user_offer(ctx.lg, p)
    if not b:
        return cell("", 0)
    beat = bidding.beaten(ctx.lg, p)
    return cell(money(b["apy"]) + (" · outbid" if beat else ""), b["apy"], color=T("bad" if beat else "info"),
                tip=f"About {money(beat)} a year would win him." if beat else "He decides when the round ends.")


FA_OWN = {"Asking": _asking, "Rivals": _rivals, "Your Offer": _your_offer, "Interest": _interest, "Rights": _rights}


class FreeAgencyScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        chips, get = filter_chips(POS_GROUP_FILTERS[:-1], self._set_filter, state_key="fa")
        self.filter = get()
        # Free agents, the waiver wire and the other clubs' practice squads share the table; the last two only in season
        self.kinds = QWidget()
        kl = QHBoxLayout(self.kinds)
        kl.setContentsMargins(0, 0, 0, 0)
        kl.setSpacing(6)
        self.kind, self.kind_btns = "free", {}
        for key, name in (("free", "Free Agents"), ("waivers", "Waivers"), ("ps", "Practice Squads")):
            b = QPushButton(name)
            b.setObjectName("chipbtn")
            b.setCheckable(True)
            b.setChecked(key == "free")
            b.clicked.connect(lambda _c=False, k=key: self.show_kind(k))
            kl.addWidget(b)
            self.kind_btns[key] = b
        kl.addStretch(1)
        self.outer.addWidget(self.kinds)
        tops = QHBoxLayout()
        tops.addWidget(chips)
        self.note = ShortLabel("", "muted")
        tops.addWidget(self.note, 1)
        self.wave_btn = QPushButton("End the Round")
        self.wave_btn.clicked.connect(self._wave)
        tops.addWidget(self.wave_btn)
        self.outer.addLayout(tops)
        body = QHBoxLayout()
        body.setSpacing(1)
        self.colset = ui_columns.ColumnSet("fa", {"market": FA_COLUMNS},
                                           extra=[("Asking", "Contract"), ("Rivals", "Contract"),
                                                  ("Your Offer", "Contract"), ("Interest", "Contract"), ("Rights", "Contract")])
        self.table = DataTable(FA_COLUMNS, stretch=0)
        self.colset.connect(self.table, lambda: "market", self.refresh)
        ui_hover.attach(self.table, main, self._rating)
        tops.addWidget(ui_columns.columns_button(self.table))
        self.table.on_activate = self.main.open_player
        left = QVBoxLayout()
        left.setSpacing(1)
        left.addWidget(self.table, 3)
        self.signed_box, lay = panel("Signed in the last round")
        self.signed = DataTable(SIGNED_COLUMNS, stretch=0)
        self.signed.on_activate = self.main.open_player
        lay.addWidget(self.signed)
        left.addWidget(self.signed_box, 1)
        body.addLayout(left, 1)
        self.card = PlayerCard(main, "Click a free agent to see him here.")
        self.card.rating = self._rating
        offer = QPushButton("Make Offer…")
        offer.setObjectName("primary")
        offer.clicked.connect(self._offer)
        self.offer_btn = offer
        self.card.changed = self._card_changed
        self.drop_lbl = label("If he joins, release", "muted")
        self.card.extra.addWidget(self.drop_lbl)
        self.drop = QComboBox()
        self.card.extra.addWidget(self.drop)
        self.card.extra.addWidget(offer)
        self.pull = QPushButton("Withdraw Offer")
        self.pull.clicked.connect(self._withdraw)
        self.card.extra.addWidget(self.pull)
        self.card.follow(self.table)
        body.addWidget(self.card)
        self.outer.addLayout(body, 1)

    def _rating(self, p):
        """An undrafted rookie has no pro film yet: his rating is your scouts' estimate, as in his profile."""
        return p.scouted_ovr(self.user.scouting) if p.years_pro == 0 else p.ovr

    def _set_filter(self, f):
        self.filter = f
        self.refresh()

    def show_kind(self, kind, pid=None):
        """Switch between free agents, waivers and practice squads (and select one player)."""
        self.kind = kind
        self.refresh()
        if pid is not None:
            for r in range(self.table.rowCount()):
                if self.table.key_at(r) == pid:
                    self.table.selectRow(r)
                    break

    def _card_changed(self, p):
        self.offer_btn.setEnabled(p is not None and not (p.waived and p.waived["from"] == self.lg.user_abbr))
        claimed = p is not None and self.kind == "waivers" and waivers.claim_of(self.lg, p) is not None
        mine = p is not None and bidding.user_offer(self.lg, p) is not None
        self.offer_btn.setText({"free": "Change Offer…" if mine else "Make Offer…", "ps": "Sign to Active Roster"}.get(
            self.kind, "Withdraw Claim" if claimed else "Put In a Claim"))
        self.pull.setVisible(mine)

    def _fill_drop(self):
        """Who makes way for a claimed or signed player when the active roster is full: the last men first."""
        full = fa.active_count(self.user) >= settings["roster_size"]
        show = self.kind != "free" and full
        self.drop_lbl.setVisible(show)
        self.drop.setVisible(show)
        if not show:
            return
        old = self.drop.currentData()
        self.drop.clear()
        men = sorted((p for p in self.user.roster if rr.is_active(p) and not waivers.must_stay(self.lg, p)), key=fa.player_value)
        for p in men:
            self.drop.addItem(f"{p.position} {p.name} ({p.ovr})", p.id)
        i = self.drop.findData(old)
        self.drop.setCurrentIndex(max(0, i))

    def _market(self):
        """Everyone the user can go after in this list. Free agents come with rivals' restricted players."""
        if self.kind == "waivers":
            return waivers.wire(self.lg)
        if self.kind == "ps":
            return [p for t in self.lg.teams.values() if t is not self.user for p in rr.practice_squad(t) if not p.waived]
        return fa.pool(self.lg) + [p for p in tenders.restricted_market(self.lg) if p.team != self.lg.user_abbr]

    def refresh(self):
        lg, team = self.lg, self.user
        season = lg.phase in ("preseason", "regular")
        self.kinds.setVisible(season)
        if not season:
            self.kind = "free"
        for k, b in self.kind_btns.items():
            b.setChecked(k == self.kind)
        self._fill_drop()
        rows, keys = [], []
        cols = self.colset.columns("market")
        running = bidding.is_open(lg)
        if not self.colset.chosen("market") and not running:
            cols = [c for c in cols if c not in ("Rivals", "Your Offer")]
        if self.table.columns != cols:
            self.table.set_columns(cols)
        # The card shows these too; columns the user picked himself are never left out for lack of room
        self.table.optional = () if self.colset.chosen("market") else \
            (("Archetype",), ("Personality",), ("Speed", "Trend"), ("Market Value",))
        ctx = ui_columns.Context(lg, faces=True, rating=self._rating)
        market = self._market()
        seen = {p.id: self._rating(p) for p in market}
        for p in sorted(market, key=lambda x: -seen[x.id]):
            if not pos_matches(p, self.filter):
                continue
            rows.append([ui_columns.make(c, p, ctx, FA_OWN) for c in cols])
            keys.append(p.id)
            if len(rows) >= 400:
                break
        self.card.fill(rows, keys)
        self.wave_btn.setVisible(lg.phase == "free_agency")
        self.wave_btn.setEnabled(running)
        self.wave_btn.setText(f"End {bidding.round_name(lg)}" if running else "End the Round")
        if running:
            self.note.set_text("Players choose when the round ends. If you're outbid, you can raise once.")
        elif lg.phase == "free_agency":
            self.note.set_text("The market has gone quiet. The players left will sign for less after the draft.")
        elif self.kind == "waivers":
            self.note.set_text("" if lg.phase == "preseason" else
                               f"Number {waivers.claim_order(lg).index(team.abbr) + 1} in line. Claims are settled before the next game.")
        elif self.kind == "ps":
            self.note.set_text("He must stay on your active roster for three weeks. His club can promote him to keep him.")
        else:
            self.note.set_text("Unsigned free agents can be added at any time to cover injuries.")
        offers = bidding.user_offers(lg)
        wave = f" · {bidding.round_name(lg)}, round {lg.fa_wave + 1} of {bidding.LAST_ROUND}" if running else ""
        if offers:
            wave += f" · {len(offers)} open offer{'s' if len(offers) > 1 else ''} for {money(bidding.promised(lg))} a year"
        self._fill_signed()
        what = {"free": "free agents", "waivers": "players on waivers", "ps": "players on other practice squads"}[self.kind]
        self.set_subtitle(f"{len(market)} {what} · roster {fa.active_count(team)}/{fa.roster_limit(lg)}{wave}")

    def _fill_signed(self):
        lg = self.lg
        log = lg.market_log if lg.phase == "free_agency" else []
        self.signed_box.setVisible(bool(log))
        rows, keys = [], []
        for pid, pos, name, club, apy, years in sorted(log, key=lambda x: -x[4]):
            p = lg.find_player(pid)
            if p is None:
                continue
            ovr = self._rating(p)
            rows.append([name, pos, p.age, ovr_cell(ovr), lg.teams[club].full_name,
                         cell(f"{years} yr, {money(apy)} a year", apy)])
            keys.append(pid)
        self.signed.set_rows(rows, keys)

    def _withdraw(self):
        p = self.lg.find_player(self.table.selected_key())
        if p is not None and bidding.user_offer(self.lg, p):
            bidding.withdraw(self.lg, p)
            self.main.refresh_all()

    def _offer(self):
        pid = self.table.selected_key()
        p = next((x for x in self._market() if x.id == pid), None)
        if p is None:
            info(self, "Free Agency", "Select a player first.")
            return
        if self.kind != "free":
            self._wire_move(p)
            return
        from ui_dialogs import OfferDialog
        if p.team:
            ok, why = tenders.can_sheet(self.lg, self.user, p)
            if not ok:
                info(self, "Free Agency", why)
                return
        dlg = OfferDialog(self.main, p)
        if dlg.exec():
            self.main.refresh_all()

    def _wire_move(self, p):
        """Claim a waived player (or take the claim back), or sign one off another club's practice squad."""
        drop = self.drop.currentData() if fa.active_count(self.user) >= settings["roster_size"] else None
        if self.kind == "waivers":
            if waivers.claim_of(self.lg, p) is not None:
                waivers.withdraw(self.lg, p)
                msg = f"Your claim for {p.name} is withdrawn."
            else:
                _ok, msg = waivers.put_claim(self.lg, p, drop)
        else:
            man = self.lg.find_player(drop) if drop is not None else None
            if not confirm(self, "Practice squad", f"Sign {p.name} off the {self.lg.teams[p.team].name} practice squad for "
                           f"{money(waivers.raid_salary(self.lg))} a year"
                           + (f" and release {man.name}" if man is not None else "") + "?"):
                return
            _ok, msg = waivers.raid(self.lg, self.user, p, drop)
        info(self, "Waivers" if self.kind == "waivers" else "Practice squad", msg)
        self.main.refresh_all()

    def _wave(self):
        n = bidding.next_round(self.lg)
        self.main.status(f"{n} players signed. " + (f"{bidding.round_name(self.lg)} begins." if bidding.is_open(self.lg)
                                                   else "The market has gone quiet until the draft."))
        self.main.refresh_all()


# ── Trades ────────────────────────────────────────────────────────────────────

class TradeScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        bar = QHBoxLayout()
        bar.setSpacing(GAP)
        bar.addWidget(QLabel("Trade partner:"))
        self.partner = QComboBox()
        self.partner.setMinimumWidth(230)
        self.partner.currentIndexChanged.connect(lambda _i: self._partner_changed())
        bar.addWidget(self.partner)
        self.club_lbl = ShortLabel("", "sub")
        bar.addWidget(self.club_lbl, 1)
        self.outer.addLayout(bar)
        self.stance_lbl = label("", "sub")              # a rival, or a GM who holds something against the user
        self.stance_lbl.setWordWrap(True)
        self.outer.addWidget(self.stance_lbl)
        self.stance_lbl.hide()
        body = QHBoxLayout()
        body.setSpacing(1)
        self.mine, left = self._side("Your roster", "Add to Offer  →", lambda: self._add(self.mine, self.give))
        body.addWidget(left, 1)

        mid, lay = panel("The deal")
        self.give_lbl, self.get_lbl = label("You give", "strong"), label("You get", "strong")
        self.give, self.get = asset_list(), asset_list()
        for lab, lw in ((self.give_lbl, self.give), (self.get_lbl, self.get)):
            lay.addWidget(lab)
            lay.addWidget(lw, 1)
        self.meter = MeterBar()
        lay.addWidget(self.meter)
        self.verdict = QLabel("Build a trade, then propose it.")
        self.verdict.setWordWrap(True)
        lay.addWidget(self.verdict)
        self.cap_lbl = label("", "muted")
        self.cap_lbl.setWordWrap(True)
        lay.addWidget(self.cap_lbl)
        self.cap_lbl.hide()
        row = QHBoxLayout()
        rm = QPushButton("Remove Selected")
        rm.clicked.connect(self._remove)
        row.addWidget(rm, 1)
        clear = QPushButton("Clear")
        clear.clicked.connect(lambda _c=False: (self._clear(), self._evaluate()))
        row.addWidget(clear)
        lay.addLayout(row)
        helper = QPushButton("What Would Make This Work?")
        helper.setToolTip("Find the smallest addition from your side that gets them to say yes")
        helper.clicked.connect(self._make_it_work)
        lay.addWidget(helper)
        propose = QPushButton("Propose Trade")
        propose.setObjectName("primary")
        propose.clicked.connect(self._propose)
        lay.addWidget(propose)
        mid.setFixedWidth(300)
        body.addWidget(mid)

        self.theirs, right = self._side("Their roster", "←  Ask For", lambda: self._add(self.theirs, self.get))
        body.addWidget(right, 1)
        self.outer.addLayout(body, 1)
        self.outer.setSpacing(1)
        # Offers take room only while there are some
        self.offers_box, lay = panel("Offers from other clubs")
        orow = QHBoxLayout()
        self.offers = asset_list()
        self.offers.setFixedHeight(84)
        orow.addWidget(self.offers, 1)
        col = QVBoxLayout()
        for text, name, fn in (("Accept Offer", "primary", self._accept_offer), ("Decline", "", self._decline_offer)):
            b = QPushButton(text)
            b.setObjectName(name)
            b.clicked.connect(fn)
            col.addWidget(b)
        col.addStretch(1)
        orow.addLayout(col)
        lay.addLayout(orow)
        self.outer.addWidget(self.offers_box)
        self.no_offers = label("No offers from other clubs right now. They call when they need someone you have.", "muted")
        self.outer.addWidget(self.no_offers)
        self._partners_loaded = False

    def _side(self, title, button, fn):
        """One club's players and picks, with the button that adds the selected one to the deal."""
        box, lay = panel(title, margins=(0, 9, 0, 0))
        lay.itemAt(0).layout().setContentsMargins(12, 0, 12, 0)
        table = asset_table()
        lay.addWidget(table, 1)
        b = QPushButton(button)
        b.clicked.connect(lambda _c=False: fn())
        foot = QHBoxLayout()
        foot.setContentsMargins(10, 4, 10, 10)
        foot.addWidget(b)
        lay.addLayout(foot)
        return table, box

    def set_partner(self, abbr):
        idx = self.partner.findData(abbr)
        if idx >= 0:
            self.partner.setCurrentIndex(idx)

    def preload(self, player):
        self.set_partner(player.team)
        self._clear()
        self._add_asset(self.get, player)
        self._evaluate()

    def refresh(self):
        lg = self.lg
        if not self._partners_loaded:
            self.partner.blockSignals(True)
            for t in lg.team_list():
                if t.abbr != lg.user_abbr:
                    self.partner.addItem(badge_icon(t), t.full_name, t.abbr)
            self.partner.blockSignals(False)
            self._partners_loaded = True
        deadline = settings["trade_deadline_week"]
        closed = (lg.phase == "regular" and lg.week >= deadline) or lg.phase == "playoffs"
        self.set_subtitle("Trades are closed until the season ends." if closed else
                          f"Trade deadline: after week {deadline}. AI teams value ability, age, "
                          f"contract value and their own needs.")
        self._fill_offers()
        self._fill(self.mine, self.user)
        abbr = self.partner.currentData()
        if abbr:
            self._fill(self.theirs, lg.teams[abbr])
            self._describe(lg.teams[abbr])
        self._prune()
        self._evaluate()

    def _describe(self, team):
        """What the other club is trying to do: its record, cap space, plan and priorities."""
        lg = self.lg
        rec = lg.standings.get(team.abbr)
        focus = (getattr(team, "plan", None) or {}).get("focus") or []
        self.club_lbl.set_text(" · ".join(([rec.wlt()] if rec else [])
                                          + [f"{money(team.cap_space(lg.salary_cap))} cap space", front_office.plan_of(team)]
                                          + [f"{f[0].lower()}{f[1:]}" if f in ("Cap is tight", "Window is closing", "On the hot seat")
                                             else f"wants to {f[0].lower()}{f[1:]}" for f in focus[:2]]))
        lines = front_office.stance(lg, team, self.user)
        self.stance_lbl.setText(". ".join(lines) + "." if lines else "")
        self.stance_lbl.setVisible(bool(lines))

    def _fill_offers(self):
        import market
        lg = self.lg
        self.offers.clear()
        lg.trade_offers = [o for o in getattr(lg, "trade_offers", [])
                           if o.get("expires", 0) >= market._clock(lg)]
        for i, o in enumerate(lg.trade_offers):
            give, get = market.offer_assets(lg, o)
            if any(a is None for a in give + get):
                continue
            txt = (f"{lg.teams[o['from']].full_name} offer "
                   f"{', '.join(trades.asset_label(lg, a) for a in give)}  for  "
                   f"{', '.join(trades.asset_label(lg, a) for a in get)}  ({o.get('made', '')})")
            it = QListWidgetItem(txt)
            it.setIcon(badge_icon(lg.teams[o["from"]]))
            it.setData(USER_ROLE, i)
            self.offers.addItem(it)
        self.offers_box.setVisible(self.offers.count() > 0)
        self.no_offers.setVisible(not self.offers.count())

    def _offer_selected(self):
        it = self.offers.currentItem()
        if it is None or it.data(USER_ROLE) is None:
            return None
        i = it.data(USER_ROLE)
        offers = getattr(self.lg, "trade_offers", [])
        return offers[i] if 0 <= i < len(offers) else None

    def _accept_offer(self):
        import market
        o = self._offer_selected()
        if o is None:
            return
        give, get = market.offer_assets(self.lg, o)           # what they send, what they ask for
        if any(a is None for a in give + get):
            info(self, "Trade", "The offer is no longer valid.")
            return self.refresh()
        if not confirm(self, "Accept offer", f"Accept this trade?\n\n{trades.cap_note(self.lg, self.user, give, get)}"):
            return
        ok, msg = market.accept_offer(self.lg, o)
        info(self, "Trade", msg)
        self.main.refresh_all()

    def _decline_offer(self):
        import market
        o = self._offer_selected()
        if o is None:
            return
        market.decline_offer(self.lg, o)
        self.refresh()

    def _fill(self, table, team):
        fill_asset_table(self.main, table, team)

    def _partner_changed(self):
        self.get.clear()
        abbr = self.partner.currentData()
        if abbr:
            self._fill(self.theirs, self.lg.teams[abbr])
            self._describe(self.lg.teams[abbr])
        self._evaluate()

    def _add(self, table, target):
        pid = table.selected_key()
        if pid is None:
            return
        asset = self._resolve(pid)
        if asset is not None:
            self._add_asset(target, asset)
            self._evaluate()

    def _remove(self):
        for lw in (self.give, self.get):
            r = lw.currentRow()
            if r >= 0:
                lw.takeItem(r)
        self._evaluate()

    def _clear(self):
        self.give.clear()
        self.get.clear()

    def _prune(self):
        """Drop players who are no longer on the expected roster."""
        lg = self.lg
        partner = self.partner.currentData()
        for lw, owner in ((self.give, lg.user_abbr), (self.get, partner)):
            for i in reversed(range(lw.count())):
                a = self._resolve(lw.item(i).data(USER_ROLE))
                if a is None:
                    lw.takeItem(i)
                elif trades.is_pick(a):
                    if rr.pick_owner(lg, a[1], a[2], a[3]) != owner:
                        lw.takeItem(i)
                elif a.team != owner:
                    lw.takeItem(i)

    def _resolve(self, key):
        return resolve_key(self.lg, key)

    def _players(self, lw):
        out = []
        for i in range(lw.count()):
            a = self._resolve(lw.item(i).data(USER_ROLE))
            if a is not None:
                out.append(a)
        return out

    def _evaluate(self):
        abbr = self.partner.currentData()
        if not abbr:
            return None
        give, get = self._players(self.give), self._players(self.get)
        if not give and not get:
            self.meter.set_values(0, 0)
            self.verdict.setStyleSheet("")
            self.give_lbl.setText("You give")
            self.get_lbl.setText("You get")
            self.verdict.setText("Build a trade, then propose it.")
            self.cap_lbl.hide()
            return None
        self.cap_lbl.setText(trades.cap_note(self.lg, self.user, get, give))
        self.cap_lbl.show()
        ok, msg, vin, vout = trades.evaluate(self.lg, self.user, self.lg.teams[abbr], give, get)
        self.meter.set_values(vin, vout)
        self.give_lbl.setText(f"You give · value {vin:.0f}")
        self.get_lbl.setText(f"You get · value {vout:.0f}")
        self.verdict.setText(msg)
        self.verdict.setStyleSheet(f"color: {T('good') if ok else T('text2')};")
        return ok

    def _propose(self):
        abbr = self.partner.currentData()
        if not abbr:
            return
        give, get = self._players(self.give), self._players(self.get)
        ok, msg, vin, vout = trades.evaluate(self.lg, self.user, self.lg.teams[abbr], give, get)
        if not ok:
            info(self, "Trade rejected", msg)
            return
        names_out = ", ".join(trades.asset_label(self.lg, a) for a in give) or "nothing"
        names_in = ", ".join(trades.asset_label(self.lg, a) for a in get) or "nothing"
        if not confirm(self, "Confirm trade", f"Send {names_out} for {names_in}?\n\n{trades.cap_note(self.lg, self.user, get, give)}"):
            return
        trades.execute(self.lg, self.user, self.lg.teams[abbr], give, get)
        self._clear()
        info(self, "Trade completed", msg)
        self.main.refresh_all()

    def _add_asset(self, target, asset):
        key = asset_key(asset)
        for i in range(target.count()):
            if target.item(i).data(USER_ROLE) == key:
                return
        target.addItem(asset_item(self.lg, asset))

    def _make_it_work(self):
        import market
        abbr = self.partner.currentData()
        if not abbr:
            return
        give, get = self._players(self.give), self._players(self.get)
        if not get:
            info(self, "What would make this work?", "Ask for a player or pick first.")
            return
        extra, msg = market.make_it_work(self.lg, self.lg.teams[abbr], give, get)
        if extra and confirm(self, "What would make this work?", msg + "\n\nAdd to your side of the deal?"):
            for a in extra:
                self._add_asset(self.give, a)
            self._evaluate()
        elif not extra:
            info(self, "What would make this work?", msg)

    def load_deal(self, abbr, give, get):
        """Open a ready-made deal (from the trading block) for editing."""
        self.set_partner(abbr)
        self._clear()
        for a in give:
            self._add_asset(self.give, a)
        for a in get:
            self._add_asset(self.get, a)
        self._evaluate()


def resolve_key(lg, key):
    if isinstance(key, str) and key.startswith("pick:"):
        _, y, r, o = key.split(":")
        return ("pick", int(y), int(r), o)
    return lg.find_player(key)


def asset_key(asset):
    if trades.is_pick(asset):
        _, y, r, o = asset
        return f"pick:{y}:{r}:{o}"
    return asset.id


def asset_table():
    table = DataTable(["Name", "Pos", "Age", "OVR", "Your Sch", "Salary", "Yrs"], stretch=0)
    table.optional = (("Yrs",), ("Your Sch",), ("Age",))
    return table


def asset_list():
    """A list of players, picks or offers, each with its picture."""
    lw = QListWidget()
    lw.setIconSize(QSize(20, 20))
    lw.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    return lw


def asset_item(lg, asset):
    it = QListWidgetItem(asset_text(lg, asset))
    if trades.is_pick(asset):
        if asset[3] in lg.teams:
            it.setIcon(badge_icon(lg.teams[asset[3]]))
    else:
        it.setIcon(face_icon(asset, lg.teams.get(asset.team)) or QIcon())
    it.setData(USER_ROLE, asset_key(asset))
    return it


def asset_text(lg, asset):
    if trades.is_pick(asset):
        return trades.asset_label(lg, asset)
    return f"{asset.position} {asset.name} · {ovr_cell(asset.ovr)['text']} · {trade_salary(lg, asset)['text']}"


def trade_salary(lg, p):
    """A player's salary as it matters in a trade: what he costs you now, or what he would cost you if you got him."""
    if not p.contract:
        return cell(money(p.salary), p.salary)
    left = nego.bonus_left(p.contract)
    if p.team == lg.user_abbr:
        return cell(money(p.salary), p.salary,
                    tip=f"If you trade him, {money(left)} of his signing bonus stays on your cap as dead money." if left else None)
    sal = nego.salary_elsewhere(p.contract)
    return cell(money(sal), sal, tip=f"What he would cost you. The {money(left)} left of his signing bonus stays with his club."
                if left else None)


def fill_asset_table(main, table, team, block=()):
    """A club's players and tradable picks, one row each (keys from asset_key)."""
    lg = main.lg
    rows, keys = [], []
    for p in sorted(team.roster, key=lambda x: (POSITIONS.index(x.position), -x.ca)):
        tag = " (PS)" if p.ps else " (IR)" if p.ir else ""
        tag += "  ◆" if p.id in block else ""
        rows.append([cell(p.name + tag, icon=face_icon(p, team)), cell(p.position, POSITIONS.index(p.position)), p.age, ovr_cell(p.ovr),
                     fit_cell(p, lg.user_team), trade_salary(lg, p), p.contract_years])
        keys.append(p.id)
    for y, r, o in rr.tradable_picks(lg, team.abbr):
        on = "  ◆" if ["pick", y, r, o] in [list(b) for b in block if isinstance(b, (list, tuple))] else ""
        rows.append([cell(rr.pick_label(lg, y, r, o, team.abbr) + " pick" + on, color=T("gold"),
                          icon=badge_icon(lg.teams.get(o, team))),
                     cell("PICK", 99), "", cell("", 0), cell("", 0), cell("", 0), cell("", 0)])
        keys.append(f"pick:{y}:{r}:{o}")
    table.set_rows(rows, keys)
    table.on_activate = lambda k: None if isinstance(k, str) else main.open_player(k)
    ui_hover.attach(table, main)


# ── Trading block ─────────────────────────────────────────────────────────────

class TradingBlockScreen(Screen):
    subtitle = "Put players and picks on the block and ask every club what they would give."

    def __init__(self, main):
        super().__init__(main)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Offers made of:"))
        self.kind = "any"
        chips, _ = filter_chips([("any", "Anything"), ("players", "Players only"), ("picks", "Picks only")],
                                self._set_kind)
        bar.addWidget(chips)
        bar.addStretch(1)
        ask = QPushButton("Ask Every Club")
        ask.setObjectName("primary")
        ask.clicked.connect(self._ask)
        bar.addWidget(ask)
        self.outer.addLayout(bar)

        body = QHBoxLayout()
        body.setSpacing(1)
        left, lay = panel("Your players and picks", margins=(0, 9, 0, 0))
        lay.itemAt(0).layout().setContentsMargins(12, 0, 12, 0)
        self.mine = asset_table()
        lay.addWidget(self.mine, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(10, 4, 10, 10)
        add = QPushButton("Put on the Block")
        add.clicked.connect(self._add)
        foot.addWidget(add)
        lay.addLayout(foot)
        body.addWidget(left, 5)

        col = QVBoxLayout()
        col.setSpacing(1)
        mid, lay = panel("On the block")
        row = QHBoxLayout()
        self.block = asset_list()
        self.block.setFixedHeight(96)
        row.addWidget(self.block, 1)
        rm = QPushButton("Take off the Block")
        rm.clicked.connect(self._remove)
        row.addWidget(rm)
        lay.addLayout(row)
        col.addWidget(mid)
        right, lay = panel("Offers", margins=(0, 9, 0, 0))
        lay.itemAt(0).layout().setContentsMargins(12, 0, 12, 0)
        self.note = QLabel("Put something on the block, then ask every club.")
        self.note.setObjectName("muted")
        self.note.setWordWrap(True)
        self.note.setContentsMargins(12, 0, 12, 4)
        lay.addWidget(self.note)
        self.offers_table = DataTable(["Club", "Plan", "They offer", "Value"], stretch=2)
        self.offers_table.header_tips = {"Value": "What the offer is worth to your club on your front office's "
                                                  "trade value scale (higher is better)."}
        self.offers_table.on_activate = lambda _k: self._open_in_trades()
        lay.addWidget(self.offers_table, 1)
        row = QHBoxLayout()
        row.setContentsMargins(10, 4, 10, 10)
        row.addStretch(1)
        edit = QPushButton("Open in Trades")
        edit.clicked.connect(self._open_in_trades)
        row.addWidget(edit)
        acc = QPushButton("Accept Offer")
        acc.setObjectName("primary")
        acc.clicked.connect(self._accept)
        row.addWidget(acc)
        lay.addLayout(row)
        col.addWidget(right, 1)
        body.addLayout(col, 6)
        self.outer.addLayout(body, 1)
        self.offers = []

    def refresh(self):
        import market
        lg = self.lg
        assets = market.block_assets(lg)
        fill_asset_table(self.main, self.mine, self.user, lg.trade_block)
        self.block.clear()
        for a in assets:
            self.block.addItem(asset_item(lg, a))
        if not assets:
            self.block.addItem(QListWidgetItem("Nothing on the block."))
        self._show_offers()

    def _set_kind(self, kind):
        self.kind = kind
        self.offers = []
        self._show_offers()

    def _toggle(self, key, on):
        import market
        a = resolve_key(self.lg, key) if key is not None else None
        if a is None:
            return
        refs = [list(r) if isinstance(r, (list, tuple)) else r for r in self.lg.trade_block]
        ref = list(a) if trades.is_pick(a) else a.id
        if (ref in refs) != on:
            market.toggle_block(self.lg, a)
        self.offers = []
        self.refresh()

    def _add(self):
        self._toggle(self.mine.selected_key(), True)

    def _remove(self):
        it = self.block.currentItem()
        if it is not None and it.data(USER_ROLE) is not None:
            self._toggle(it.data(USER_ROLE), False)

    def _ask(self):
        import market
        lg = self.lg
        if not market.block_assets(lg):
            info(self, "Trading block", "Put a player or pick on the block first.")
            return
        deadline = settings["trade_deadline_week"]
        if (lg.phase == "regular" and lg.week >= deadline) or lg.phase == "playoffs":
            info(self, "Trading block", "Trades are closed until the season ends.")
            return
        self.offers = market.block_offers(lg, self.kind)[:12]
        self._show_offers(asked=True)

    def _show_offers(self, asked=False):
        lg = self.lg
        import market
        rows, keys = [], []
        for i, o in enumerate(self.offers):
            give, _ = market.offer_assets(lg, o)
            if any(a is None for a in give):
                continue
            labels = [trades.asset_label(lg, a) for a in give]
            rows.append([cell(lg.teams[o["from"]].name, icon=badge_icon(lg.teams[o["from"]])), o.get("fit", ""),
                         cell(", ".join(labels), tip="\n".join(labels)),
                         cell(f"{o['value']:.0f}", o["value"])])
            keys.append(i)
        self.offers_table.set_rows(rows, keys)
        if asked:
            self.note.setText(f"{len(rows)} clubs made an offer. Value is how much the package is "
                              f"worth to you. Accept one, or open it in Trades to haggle."
                              if rows else "No club wants to pay for that. Try different assets or "
                                           "a different kind of offer.")
        elif not rows:
            self.note.setText("Put something on the block, then ask every club.")

    def _selected_offer(self):
        k = self.offers_table.selected_key()
        if k is None or not (0 <= k < len(self.offers)):
            return None
        return self.offers[k]

    def _accept(self):
        import market
        o = self._selected_offer()
        if o is None:
            return
        give, get = market.offer_assets(self.lg, o)
        if not confirm(self, "Accept offer", f"Send {', '.join(trades.asset_label(self.lg, a) for a in get)} "
                                             f"to the {self.lg.teams[o['from']].full_name} for "
                                             f"{', '.join(trades.asset_label(self.lg, a) for a in give)}?"):
            return
        ok, msg = market.accept_block_offer(self.lg, o)
        info(self, "Trade", msg)
        self.offers = []
        self.main.refresh_all()

    def _open_in_trades(self):
        import market
        o = self._selected_offer()
        if o is None:
            return
        give, get = market.offer_assets(self.lg, o)
        self.main.goto("trades")
        self.main.screens["trades"].load_deal(o["from"], get, give)
