"""
ui_card.py — the card beside a table of players: a summary of the man you click, with the actions for that screen.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

import college
import bidding
import free_agency as fa
import homework
import reputation
import waivers
import season as season_mod
import staff as staff_mod
from contracts import market_value
from ratings import ATTRIBUTES, POSITION_NAMES, key_attributes, ovr_from_ca, ovr_tier
from settings import settings
from stats import summary_line
from ui_art import Face
from ui_menu import ShortLabel, label
from ui_theme import GAP, T, badge_css, overall_color
from ui_widgets import (AttrBar, cell, clear_layout, fit_cell, money, personality, pot_cell, pot_value_cell, speed_cell, trend_cell)

WIDTH = 292


def interest(lg, team, p):
    """(how a free agent feels about joining the club, the number behind it, its color)."""
    appeal = fa.team_appeal(lg, team, p)
    word = "Keen" if appeal >= 1.08 else "Open" if appeal >= 0.95 else "Reluctant"
    return word, appeal, {"Keen": T("good"), "Reluctant": T("warn")}.get(word)


class PlayerCard(QFrame):
    """`extra` holds the screen's own buttons, under the card and always visible."""

    def __init__(self, main, hint="Click a player to see him here."):
        super().__init__()
        self.setObjectName("panel")
        self.setFixedWidth(WIDTH)
        self.main = main
        self.hint = hint
        self.p = None
        self.table = None
        self.pick_first = True          # show the first man until one is clicked
        self._filling = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page = QWidget()
        page.setObjectName("feed")
        self.body = QVBoxLayout(page)
        self.body.setContentsMargins(12, 10, 12, 8)
        self.body.setSpacing(3)
        self.scroll.setWidget(page)
        lay.addWidget(self.scroll, 1)
        self.extra = QVBoxLayout()
        self.extra.setContentsMargins(10, 8, 10, 10)
        self.extra.setSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.open_btn = QPushButton("Open Profile")
        self.open_btn.clicked.connect(lambda _c=False: self.p and self.main.open_player(self.p.id))
        row.addWidget(self.open_btn, 1)
        self.short_btn = QPushButton("Shortlist")
        self.short_btn.clicked.connect(lambda _c=False: self._shortlist())
        row.addWidget(self.short_btn, 1)
        self.extra.addLayout(row)
        lay.addLayout(self.extra)

    def rating(self, p):
        """The OVR to show; a screen whose table shows another one replaces this."""
        user = self.main.lg.user_team
        if user is not None and p.team == user.abbr:
            return p.ovr
        return p.scouted_ovr(user.scouting if user else 10)

    # ── Following a table ──
    def follow(self, table):
        self.table = table
        table.itemSelectionChanged.connect(self._selected)

    def _selected(self):
        if not self._filling:
            key = self.table.selected_key()
            self.show_player(self.main.lg.find_player(key) if key is not None else None)

    def fill(self, rows, keys):
        """Refill the table and keep the same man selected if he is still in it."""
        key = self.table.selected_key()
        if key not in keys:
            key = None
        self._filling = True
        self.table.set_rows(rows, keys)
        self._filling = False
        if key is None and self.pick_first and self.table.rowCount():
            self.table.setCurrentCell(0, 0)
        elif key is not None:
            for r in range(self.table.rowCount()):
                if self.table.key_at(r) == key:
                    self.table.setCurrentCell(r, 0)
                    break
        else:
            self.table.clearSelection()
            self.table.setCurrentCell(-1, -1)
        self._selected()

    # ── Contents ──
    def show_player(self, p):
        self.p = p
        clear_layout(self.body)
        self.open_btn.setEnabled(p is not None)
        self.short_btn.setEnabled(p is not None)
        self.changed(p)
        if p is None:
            self.short_btn.setText("Shortlist")
            note = label(self.hint, "muted")
            note.setWordWrap(True)
            self.body.addWidget(note)
            self.body.addStretch(1)
            return
        lg = self.main.lg
        self.short_btn.setText("On Shortlist" if p.id in (getattr(lg, "shortlist", None) or []) else "Shortlist")
        prospect = p in lg.draft_class
        team = lg.teams.get(p.team) if p.team else None
        head = QHBoxLayout()
        head.setSpacing(GAP)
        head.addWidget(Face(p, team, 64))
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(ShortLabel(p.name, "h2"))
        names.addWidget(ShortLabel(f"{POSITION_NAMES.get(p.position, p.position)} · {p.age}", "strong"))
        names.addWidget(ShortLabel(p.college if prospect else team.full_name if team else "Free agent", "muted"))
        head.addLayout(names, 1)
        self.body.addLayout(head)
        self.body.addSpacing(4)
        self._prospect(p) if prospect else self._pro(p, team)
        self.body.addStretch(1)

    def changed(self, p):
        """For the screen: called when another man is shown."""

    def _shortlist(self):
        if self.p is not None:
            now = season_mod.toggle_shortlist(self.main.lg, self.p.id)
            self.short_btn.setText("On Shortlist" if now else "Shortlist")

    def _ratings(self, items):
        row = QHBoxLayout()
        row.setSpacing(1)
        for name, text, chip, color in items:
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(label(name, "caps"))
            v = label(text, "h2", color)
            if chip:
                v.setStyleSheet(badge_css(chip))
            line = QHBoxLayout()
            line.addWidget(v)
            line.addStretch(1)
            col.addLayout(line)
            row.addLayout(col, 1)
        self.body.addLayout(row)
        self.body.addSpacing(4)

    def _facts(self, rows):
        for name, value, *color in rows:
            line = QHBoxLayout()
            line.addWidget(label(name, "sub"))
            line.addStretch(1)
            line.addWidget(label(str(value), "strong", color[0] if color else None))
            self.body.addLayout(line)

    def _three(self, p, ovr, pot):
        """Rating, fit and potential, side by side."""
        user, show = self.main.lg.user_team, settings["show_ca_number"]
        fit = fit_cell(p, user, ovr, show)
        self._ratings([("Overall", str(ovr) if show else ovr_tier(ovr), overall_color(ovr) if show else None, None),
                       ("Your scheme", fit["text"], None, fit["color"]), ("Potential", pot["text"], None, pot["color"])])

    def _pro(self, p, team):
        lg, user = self.main.lg, self.main.lg.user_team
        ovr = self.rating(p)
        self._three(p, ovr, pot_cell(p, user.scouting if user else 10))
        rookie = p.years_pro == 0 and p.team is None
        if not rookie:
            for key in key_attributes(p.position, 6):
                self.body.addWidget(AttrBar(ATTRIBUTES[key][0], p.skill(key)))
            self.body.addSpacing(4)
        cap = lg.salary_cap
        rows = []
        if p.contract and p.team:
            rows.append(("Contract", f"{money(p.salary)} · {p.contract_years} yr"))
        elif p.waived:
            rows += [("Contract", waivers.contract_text(p)), ("On waivers from", p.waived["from"], T("warn"))]
        elif p in lg.free_agents and user:
            word, _n, color = interest(lg, user, p)
            rows += [("Asking", money(fa.asking(lg, p))), ("Interest in you", word, color)]
            n, about = bidding.interest(lg, p)
            if bidding.is_open(lg):
                rows.append(("Rival offers", f"{n}, best about {money(about)}" if n else "None"))
        rows += [("Market value", money(market_value(p, cap))), ("Personality", personality(p, homework.seen_traits(lg, user, p)))]
        role, rating = p.best_role
        if not rookie:
            rows.append(("Best role", f"{role} {rating}"))
        elif settings["show_archetype"]:
            rows.append(("Archetype", p.archetype or "—"))
        speed, trend = speed_cell(p, user), trend_cell(p, lg.year)
        rows += [("Development", speed["text"], speed["color"]), ("Trend", trend["text"], trend["color"]),
                 (f"Reputation {p.reputation}", reputation.label(p.reputation))]
        if p.injury:
            rows.append(("Injury", f"{p.injury['name']} ({max(0, p.injury['weeks'])}w)", T("bad")))
        self._facts(rows)
        if p.season_stats["gp"]:
            line = label(f"{lg.year}: {summary_line(p.season_stats, p.position)}", "sub")
            line.setWordWrap(True)
            self.body.addSpacing(4)
            self.body.addWidget(line)

    def _prospect(self, p):
        """Only what your scouts believe: his real skills stay hidden until he is in the league."""
        lg, user = self.main.lg, self.main.lg.user_team
        ovr, pot, known = prospect_view(lg, user, p)
        self._three(p, ovr, pot)
        speed = speed_cell(p, user)
        rows = [("Projected", f"Round {p.proj_round}" if p.proj_round and p.proj_round <= 7 else "Undrafted"),
                ("Board rank", f"#{p.proj_rank}"), ("Scouted", known["text"], known["color"]),
                ("Region", staff_mod.college_region(p.college)),
                *([("Archetype", p.archetype or "—")] if settings["show_archetype"] else []),
                ("Development", speed["text"], speed["color"]), ("Hype", f"{p.reputation}")]
        c = homework_cells(lg, user, p)
        rows += [("Character", c["character"]["text"], c["character"]["color"]),
                 ("Medical", c["medical"]["text"], c["medical"]["color"]),
                 ("Your scouts", c["scouts"]["text"], c["scouts"]["color"])]
        rows += college_rows(lg, user, p)
        if p.college_honour and college.season_done(lg, p):
            rows.append(("College honour", p.college_honour.replace("College ", "")))
        c = combine(lg, p)
        if c:
            rows += [("40-yard dash", f"{c.get('forty', 0):.2f} s"), ("Bench press", f"{c.get('bench', 0)} reps"),
                     ("Vertical jump", f"{c.get('vertical', 0):.1f} in")]
        else:
            rows.append(("Combine", "After the playoffs"))
        self._facts(rows)
        if user is not None:                 # what is behind the three words above
            self.body.addSpacing(4)
            for text in homework_lines(lg, user, p):
                line = label(text, "sub")
                line.setWordWrap(True)
                self.body.addWidget(line)
        user_needs = sorted((user.needs() if user else {}).items(), key=lambda kv: -kv[1])[:4]
        if user_needs:
            wanted = [pos for pos, _n in user_needs]
            note = label(f"Your biggest needs: {', '.join(wanted)}", "muted",
                         T("good") if p.position in wanted else None)
            note.setWordWrap(True)
            self.body.addSpacing(4)
            self.body.addWidget(note)


CHARACTER_COLORS = {"Model pro": "good", "High character": "good", "Questions": "warn", "Red flag": "bad"}
MEDICAL_COLORS = {"Cleared": None, "Minor concern": "warn", "Major concern": "bad", "Failed": "bad"}


def homework_cells(lg, user, p):
    """The club's verdicts on a prospect as cells: character, medical, scouts and visit (homework.py)."""
    if user is None:
        return {k: cell("—", 0) for k in ("character", "medical", "scouts", "visit")}
    score, word = homework.read(lg, user, p)
    col = CHARACTER_COLORS.get(word)
    tip = homework.read_text(lg, user, p) + (f" {p.college_trouble[2]}." if p.college_trouble else "")
    out = {"character": cell(word + (" *" if p.college_trouble else ""), score, color=T(col) if col else None, tip=tip)}
    if homework.exam_done(lg):
        risk, word, _c = homework.medical(lg, user, p)
        col = MEDICAL_COLORS[word]
        out["medical"] = cell(word, -risk, color=T(col) if col else None, tip=homework.medical_text(lg, user, p))
    else:
        out["medical"] = cell("—", -99, tip="Doctors examine every prospect at the combine, after the playoffs.")
    word, got = homework.split(lg, user, p)
    gap = got[0][1] - got[-1][1] if got else 0
    out["scouts"] = cell(word, gap, color=T("warn") if word == "Split" else None,
                         tip="The highest each scout thinks he can reach: "
                             + ", ".join(f"{s.name} {v}" for s, v in got) + "." if got else None)
    was = homework.visited(lg, user, p)
    out["visit"] = cell("Visited" if was else "—", int(was), color=T("good") if was else None)
    return out


def homework_lines(lg, user, p):
    """The staff's words behind the verdicts, for the prospect card."""
    out = [homework.read_text(lg, user, p)]
    if p.college_trouble:
        out.append(f"{p.college_trouble[2]}" + (f" ({p.college_trouble[1]})." if p.college_trouble[0] == "suspended" else "."))
    if homework.exam_done(lg) and homework.old_scare(p):
        out.append(homework.medical_text(lg, user, p))
    word, got = homework.split(lg, user, p)
    if word != "Agree":
        (hi, a), (lo, b) = got[0], got[-1]
        out.append(f"{hi.name} thinks he can reach {a}, {lo.name} only {b}.")
    return out


def college_rows(lg, user, p):
    """His school, last college season and your scouts' read of his production, for the prospect card."""
    rows = college.shown_seasons(lg, p)
    if not rows:
        return []
    last = next((r for r in reversed(rows) if r["role"] != "Redshirt" and r["gp"]), rows[-1])
    out = [("College", f"{p.college} ({college.conference(p.college)})"),
           (f"{last['y']} team" + (" so far" if last.get("live") else ""), college.record(last)),
           (f"{last['y']} season", college.line(p.position, last["st"], short=True) if last["st"]
            else last["role"])]
    if college.season_done(lg, p):
        word = college.production_word(p)
        if word:
            out.append(("Production", word))
        read, _d = college.context_read(lg, user, p, staff_mod.estimate(lg, user, p)[0])
        if read:
            out.append(("In context", read, T("good") if read.startswith("Better") else
                        T("bad") if read.startswith("Worse") else None))
    return out


def combine(lg, p):
    """His workout numbers, once the combine has happened."""
    return (p.combine or {}) if lg.phase not in ("regular", "playoffs") else {}


def prospect_view(lg, team, p):
    """(rating estimate, potential cell, how well scouted as a cell) of a prospect, as your scouts see him."""
    est_ca, est_pa, _, err = staff_mod.estimate(lg, team, p)
    known = staff_mod.knowledge(lg, team.abbr, p.id)
    top = ovr_from_ca(max(est_ca, est_pa + err / 2), p.position)          # the highest he could reach
    return (ovr_from_ca(est_ca, p.position), pot_value_cell(top),
            cell(f"{known:.0f}%", known, color=T("good") if known >= 70 else T("warn") if known < 30 else None))
