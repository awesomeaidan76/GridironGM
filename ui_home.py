"""
ui_home.py — the Home screen: the next match, the division, the last result, what needs a decision,
injuries, team leaders and news, on one page.
"""
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

import free_agency as fa
import inbox
import menu_summary
from season import PHASE_TITLES, continue_label
from settings import settings
from stats import fantasy_like_value, summary_line, total_tackles
from ui_art import Face, badge_icon
from ui_menu import ShortLabel, headline_rows, label, panel
from ui_screens_club import PRIORITY_COLORS, Screen, run_inbox_action
from ui_shell import next_game
from ui_theme import T, accent, ovr_color, result_color
from ui_widgets import ALIGN_CENTER, ALIGN_RIGHT, DataTable, TeamBadge, cell, clear_layout, money

KIND_NAMES = {"offer": "Trade offer", "holdout": "Holdout", "expiring": "Contract", "extension": "Contract",
              "ir": "Injury", "depth": "Depth chart", "roster": "Roster", "cap": "Salary cap", "draft": "Draft"}
TEAM_STATS = [("total_yds", "Total yards"), (("total_yds", "plays"), "Yards per play"),
              (("third_conv", "third_att"), "3rd down"), ("first_downs", "First downs"),
              ("pass_yds", "Passing yards"), ("rush_yds", "Rushing yards"), ("turnovers", "Turnovers"),
              ("top", "Possession")]
LEADERS = [("Passing", "pass_yds", "yds"), ("Rushing", "rush_yds", "yds"), ("Receiving", "rec_yds", "yds"),
           ("Tackles", None, "tkl"), ("Sacks", "sacks", "sacks")]


def team_stat(st, key):
    """One line of the game comparison, as text."""
    if key == ("total_yds", "plays"):
        return f"{st['total_yds'] / st['plays']:.1f}" if st["plays"] else "—"
    if isinstance(key, tuple):
        return f"{st[key[0]]}/{st[key[1]]}"
    if key == "top":
        sec = int(st["top"])
        return f"{sec // 60}:{sec % 60:02d}"
    return f"{st[key]:g}"


class Versus(QWidget):
    """Two ratings against each other on one bar."""

    def __init__(self, title, mine, theirs):
        super().__init__()
        self.mine, self.theirs = mine, theirs
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 9)
        lay.setSpacing(0)
        row = QHBoxLayout()
        row.addWidget(label(title, "sub"), 1)
        color = T("good") if mine - theirs >= 4 else T("bad") if theirs - mine >= 4 else T("text")
        text = label(f"<b style='color:{color}'>{mine}</b> <span style='color:{T('muted')}'>vs</span> <b>{theirs}</b>")
        text.setTextFormat(Qt.TextFormat.RichText)
        row.addWidget(text)
        lay.addLayout(row)

    def paintEvent(self, event):
        q = QPainter(self)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, y = self.width(), self.height() - 7
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(QBrush(QColor(T("border"))))
        q.drawRoundedRect(QRectF(0, y, w, 5), 2.5, 2.5)
        # A 20-point gap fills or empties the bar, so small edges show without looking decisive
        share = min(0.95, max(0.05, 0.5 + (self.mine - self.theirs) / 40))
        q.setBrush(QBrush(QColor(accent())))
        q.drawRoundedRect(QRectF(0, y, w * share, 5), 2.5, 2.5)
        q.end()


class HomeScreen(Screen):
    def __init__(self, main):
        super().__init__(main)
        self.outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.inner = QWidget()
        self.inner.setObjectName("lines")            # the 1 px gaps between panels show as lines
        self.lay = QGridLayout(self.inner)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(1)
        scroll.setWidget(self.inner)
        self.outer.addWidget(scroll, 1)

    def refresh(self):
        clear_layout(self.lay)
        self.roomy = self.main.height() >= 980          # a tall window has space for more rows
        g = self.lay
        self.played = self.lg.team_results(self.user.abbr)
        g.addWidget(self._top(), 0, 0, 1, 2)
        g.addWidget(self._division(), 1, 0)
        g.addWidget(self._last_result(), 1, 1)
        g.addWidget(self._leaders(), 2, 0, 1, 2)
        side = QWidget()
        side.setObjectName("lines")
        col = QVBoxLayout(side)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(1)
        col.addWidget(self._decisions())
        col.addWidget(self._injuries())
        col.addWidget(self._news(), 1)
        g.addWidget(side, 0, 2, 3, 1)
        for c, share in enumerate((10, 11, 9)):
            g.setColumnStretch(c, share)
        g.setRowStretch(1, 1)
        self.set_subtitle("" if self.lg.phase == "regular" else PHASE_TITLES.get(self.lg.phase, ""))
        # Scroll rather than squash the panels when the window is short
        self.inner.setMinimumHeight(self.inner.sizeHint().height())

    # ── Top: the next match, or what this part of the year is for ────────────

    def _top(self):
        nxt = next_game(self.lg, self.user.abbr)
        if nxt is None:
            return self._guide()
        name, home, away = nxt
        lg, team = self.lg, self.user
        at_home = home == team.abbr
        opp = lg.teams[away if at_home else home]
        box, lay = panel(f"Next match · {name}", "Game plan ›", lambda: self.main.goto("gameplan"))
        row = QHBoxLayout()
        row.setSpacing(22)
        for t in (team, opp):
            col = QVBoxLayout()
            col.setSpacing(1)
            mark = QHBoxLayout()
            mark.addStretch(1)
            mark.addWidget(TeamBadge(t, 58))
            mark.addStretch(1)
            col.addLayout(mark)
            col.addWidget(label(t.name, "strong", align=ALIGN_CENTER))
            col.addWidget(label(f"{lg.standings[t.abbr].wlt()} · OVR {lg.team_rating(t)}", "muted", align=ALIGN_CENTER))
            row.addLayout(col)
            if t is team:
                row.addWidget(label("VS" if at_home else "AT", "h1", T("muted")))
        bars = QVBoxLayout()
        bars.setSpacing(4)
        bars.addWidget(Versus("Your offense vs their defense", lg.team_rating(team, "OFF"), lg.team_rating(opp, "DEF")))
        bars.addWidget(Versus("Your defense vs their offense", lg.team_rating(team, "DEF"), lg.team_rating(opp, "OFF")))
        bars.addWidget(ShortLabel(f"They run {opp.coach.off_scheme} on offense and {opp.coach.def_scheme} on defense.",
                                  "muted"))
        row.addLayout(bars, 1)
        lay.addLayout(row)
        if not self.played:
            tip = label("Before the first game, set your depth chart and tactics. Your scouts are already watching "
                        "next spring's draft class: put prospects on your focus list on the Draft screen.", "muted")
            tip.setWordWrap(True)
            lay.addWidget(tip)
        return box

    def _guide(self):
        """Outside your own match weeks: what to do now, and where."""
        lg, team = self.lg, self.user
        ph = lg.phase
        title, text, to = PHASE_TITLES.get(ph, ""), "", None
        if ph == "playoffs":
            alive = any(team.abbr in v for v in lg.playoff_alive.values())
            text = ("You have a bye this round and play in the next one." if alive else
                    "Your season is over. Scout the draft class while you wait.")
            to = ("playoffs", "Bracket ›") if alive else ("draft", "Draft class ›")
        elif ph == "season_end":
            text = ("Awards are in, see History. Combine results are on the Draft screen, and the owner's verdict is "
                    "on the Staff screen.")
            to = ("history", "Awards ›")
        elif ph == "resign":
            n = sum(1 for p in team.roster if p.id in lg.expiring)
            text = (f"{n} of your players have expiring contracts. Anyone unsigned becomes a free agent when you "
                    f"continue. You may franchise-tag one of them.")
            to = ("finances", "Contracts ›")
        elif ph == "draft":
            mine = [(r, pk) for r, pk, a in lg.draft_order[lg.draft_index:] if a == team.abbr]
            picks = ", ".join(f"R{r} #{pk}" for r, pk in mine[:7]) or "none left"
            text = f"Your remaining picks: {picks}. Continuing drafts any you have not used automatically."
            to = ("draft", "Draft room ›")
        elif ph == "free_agency":
            text = (f"You have {money(team.cap_space(lg.salary_cap))} of cap space. Make offers before rival clubs sign "
                    f"the best players.")
            to = ("fa", "Free agents ›")
        elif ph == "preseason":
            over = fa.active_count(team) - settings["roster_size"]
            text = ("Young players you don't need on the 53 can go to the practice squad. Development happens when the "
                    "new season starts.")
            if over > 0:
                text = (f"You are {over} over the {settings['roster_size']}-man limit. Release players, or the "
                        f"lowest-value ones will be cut automatically. " + text)
            to = ("roster", "Roster ›")
        box, lay = panel(title, to[1] if to else "", (lambda: self.main.goto(to[0])) if to else None)
        msg = QLabel(text)
        msg.setWordWrap(True)
        lay.addWidget(msg)
        lay.addWidget(label(f"Press {continue_label(lg)} at the top right when you are ready.", "muted"))
        return box

    # ── Division and schedule ────────────────────────────────────────────────

    def _division(self):
        lg, me = self.lg, self.user.abbr
        conf, div = lg.division_of(me)
        box, lay = panel(f"{conf} {div}", "Standings ›", lambda: self.main.goto("standings"), margins=(0, 9, 0, 6))
        lay.itemAt(0).layout().setContentsMargins(12, 0, 12, 0)
        table = DataTable(["Team", "W", "L", "T", "PF", "PA", "Strk"], stretch=0, sortable=False)
        rows, keys = [], []
        for r in lg.division_standings(conf, div):
            t = lg.teams[r.abbr]
            mine = r.abbr == me
            rows.append([cell(t.full_name, bold=mine, color=accent() if mine else None, icon=badge_icon(t)),
                         r.w, r.l, r.t, r.pf, r.pa, r.streak])
            keys.append(r.abbr)
        table.optional = (("T",), ("PF", "PA"))
        table.set_rows(rows, keys)
        table.fit_height()
        table.on_activate = self.main.open_team
        lay.addWidget(table)
        ahead = [(w, h, a) for w in range(lg.week, len(lg.schedule)) for h, a in lg.schedule[w] if me in (h, a)] \
            if lg.phase == "regular" else []
        lines = QVBoxLayout()
        lines.setContentsMargins(12, 4, 12, 0)
        lines.setSpacing(0)
        lay.addLayout(lines)
        if ahead:
            lines.addWidget(label("Coming up", "sub"))
            for w, h, a in ahead[:9]:
                opp = lg.teams[a if h == me else h]
                lines.addWidget(self._game_row(f"Wk {w + 1}", h == me, opp, lg.standings[opp.abbr].wlt()))
        elif self.played:
            lines.addWidget(label("Latest results", "sub"))
            for g in self.played[-9:][::-1]:
                opp = lg.teams[g.opponent(me)]
                a, b = g.score_of(me), g.score_of(opp.abbr)
                r = "W" if a > b else "L" if a < b else "T"
                lines.addWidget(self._game_row(f"Wk {g.week}" if not g.playoff else "PO", g.home == me, opp,
                                               f"{r} {a}–{b}", result_color(r), lambda _c=False, g=g:
                                               self.main.open_game(g)))
        lay.addStretch(1)
        return box

    def _game_row(self, when, home, opp, right, color=None, on_click=None):
        b = QPushButton()
        b.setObjectName("clubpick")
        b.setFixedHeight(29)
        b.clicked.connect(on_click or (lambda _c=False: self.main.open_team(opp.abbr)))
        row = QHBoxLayout(b)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(7)
        wk = label(when, "sub")
        wk.setFixedWidth(42)
        row.addWidget(wk)
        at = label("v" if home else "@", "sub", align=ALIGN_CENTER)
        at.setFixedWidth(14)
        row.addWidget(at)
        row.addWidget(TeamBadge(opp, 22))
        row.addWidget(ShortLabel(opp.full_name), 1)
        row.addWidget(label(right, "strong" if color else "sub", color))
        return b

    # ── Last result ──────────────────────────────────────────────────────────

    def _last_result(self):
        lg, me = self.lg, self.user.abbr
        if not self.played:                       # before the first game: who to watch in it
            game = next_game(lg, me)
            box, lay = panel("Players to watch" if game else "Last result")
            if not game:
                lay.addWidget(label("No games played yet this season.", "muted"))
            for team in sorted((lg.teams[a] for a in game[1:]), key=lambda t: t is not self.user) if game else ():
                lay.addWidget(label(team.full_name, "muted"))
                seen = {p.id: p.ovr if team is self.user else p.scouted_ovr(self.user.scouting)
                        for p in team.roster if not p.is_injured}
                best = sorted((p for p in team.roster if p.id in seen), key=lambda p: -seen[p.id])
                for p in best[:6 if self.roomy else 5]:
                    lay.addWidget(self._person_row(p.id, p.name, f"{p.position} · age {p.age}", str(seen[p.id]),
                                                   ovr_color(seen[p.id])))
            lay.addStretch(1)
            return box
        g = self.played[-1]
        opp = g.opponent(me)
        a, b = g.score_of(me), g.score_of(opp)
        r = "W" if a > b else "L" if a < b else "T"
        box, lay = panel(f"Last result · {g.playoff or f'Week {g.week}'}", "Game Center ›",
                         lambda: self.main.open_game(g))
        score = QHBoxLayout()
        big = label(f"<span style='color:{result_color(r)}'>{r}</span> {a} – {b}", "bandvalue")
        big.setTextFormat(Qt.TextFormat.RichText)
        score.addWidget(big)
        score.addWidget(label(f"{'vs' if g.home == me else 'at'} {opp}", "sub"))
        score.addStretch(1)
        if len(self.played) > 2 and a == max(x.score_of(me) for x in self.played) and a > b:
            chip = label("Season high", "chip")
            score.addWidget(chip)
        lay.addLayout(score)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(3)
        parts = max(len(q) for q in g.quarters.values())
        for c in range(parts):
            grid.addWidget(label(str(c + 1) if c < 4 else "OT", "muted", align=ALIGN_RIGHT), 0, c + 2)
        grid.addWidget(label("Final", "muted", align=ALIGN_RIGHT), 0, parts + 2)
        for i, abbr in enumerate((g.away, g.home), 1):
            grid.addWidget(TeamBadge(lg.teams[abbr], 20), i, 0)
            grid.addWidget(label(abbr, "strong" if abbr == me else ""), i, 1)
            for c, v in enumerate(g.quarters[abbr]):
                grid.addWidget(label(str(v), "sub", align=ALIGN_RIGHT), i, c + 2)
            grid.addWidget(label(str(g.score_of(abbr)), "strong", align=ALIGN_RIGHT), i, parts + 2)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        mine, theirs = g.team_stats[me], g.team_stats[opp]
        table = QGridLayout()
        table.setContentsMargins(0, 7, 0, 0)
        table.setVerticalSpacing(5)
        for c, text in ((0, me), (2, opp)):
            table.addWidget(label(text, "muted", align=ALIGN_RIGHT if c else None), 0, c)
        for i, (key, name) in enumerate(TEAM_STATS, 1):
            table.addWidget(label(team_stat(mine, key), "strong"), i, 0)
            table.addWidget(label(name, "sub", align=ALIGN_CENTER), i, 1)
            table.addWidget(label(team_stat(theirs, key), "", align=ALIGN_RIGHT), i, 2)
        table.setColumnStretch(1, 1)
        lay.addLayout(table)
        lay.addSpacing(5)
        lay.addWidget(label("Your best players", "muted"))
        tops = sorted(((fantasy_like_value(line), pid, line) for pid, line in g.player_stats.items()
                       if g.player_meta[pid][2] == me), key=lambda x: -x[0])
        for _v, pid, line in tops[:3]:
            name, pos = g.player_meta[pid][:2]
            lay.addWidget(self._person_row(pid, name, f"{pos} · {summary_line(line, pos)}"))
        lay.addStretch(1)
        return box

    def _person_row(self, pid, name, note, right="", color=None):
        """A clickable line about one player, with his face."""
        p = self.lg.find_player(pid)
        b = QPushButton()
        b.setObjectName("clubpick")
        b.setFixedHeight(31)
        b.clicked.connect(lambda _c=False: self.main.open_player(pid))
        row = QHBoxLayout(b)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        if p is not None:
            row.addWidget(Face(p, self.lg.teams.get(p.team), 27))
        row.addWidget(label(name, "strong"))
        row.addWidget(ShortLabel(note, "sub"), 1)
        if right:
            row.addWidget(label(right, "strong", color))
        return b

    # ── Leaders ──────────────────────────────────────────────────────────────

    def _leaders(self):
        team = self.user
        box, lay = panel("Team leaders", "Stats ›", lambda: self.main.goto("stats"))
        row = QHBoxLayout()
        row.setSpacing(10)
        found = 0
        for name, key, unit in LEADERS:
            def value(p, key=key):
                return total_tackles(p.season_stats) if key is None else p.season_stats[key]
            if not team.roster:
                break
            best = max(team.roster, key=value)
            if value(best):
                found += 1
                row.addWidget(self._leader(best, name, f"{value(best):g}", unit), 1)
        if not found:
            for p in sorted(team.roster, key=lambda p: -p.grade)[:5]:
                row.addWidget(self._leader(p, "Top rated", str(p.ovr), "OVR"), 1)
        lay.addLayout(row)
        return box

    def _leader(self, p, title, value, unit):
        b = QPushButton()
        b.setObjectName("clubpick")
        b.setFixedHeight(62)
        b.clicked.connect(lambda _c=False: self.main.open_player(p.id))
        row = QHBoxLayout(b)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(Face(p, self.user, 54))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addStretch(1)
        col.addWidget(ShortLabel(f"{title} · {p.position}", "muted"))
        col.addWidget(ShortLabel(p.name, "strong"))
        big = label(f"<b style='color:{accent()}; font-size:{settings['font_size'] + 3}px'>{value}</b> "
                    f"<span style='color:{T('muted')}'>{unit}</span>")
        big.setTextFormat(Qt.TextFormat.RichText)
        col.addWidget(big)
        col.addStretch(1)
        row.addLayout(col, 1)
        return b

    # ── Right-hand column ────────────────────────────────────────────────────

    def _decisions(self):
        items = inbox.action_items(self.lg)
        box, lay = panel("Needs a decision", f"Inbox ({len(items)}) ›" if items else "", lambda: self.main.goto("inbox"))
        for it in items[:3 if self.roomy else 2]:
            card = QFrame()
            card.setObjectName("decision")
            color = T(PRIORITY_COLORS[it["priority"]])
            card.setStyleSheet(f"QFrame#decision {{ background: {T('bg2')}; border: none; border-radius: 3px; "
                               f"border-left: 3px solid {color}; }}")
            col = QVBoxLayout(card)
            col.setContentsMargins(10, 6, 8, 7)
            col.setSpacing(1)
            col.addWidget(label(KIND_NAMES.get(it["kind"], "To do"), "kind", color))
            title = label(it["title"], "strong")
            title.setWordWrap(True)
            col.addWidget(title)
            col.addWidget(ShortLabel(it["detail"], "muted"))
            row = QHBoxLayout()
            row.setContentsMargins(0, 4, 0, 0)
            row.setSpacing(5)
            for action, name in it["actions"]:
                b = QPushButton(name)
                b.setObjectName("chipbtn")
                b.clicked.connect(lambda _c=False, a=action, i=it: run_inbox_action(self.main, i, a))
                row.addWidget(b)
            row.addStretch(1)
            col.addLayout(row)
            lay.addWidget(card)
        if not items:
            lay.addWidget(label("Nothing is waiting on you.", "muted"))
        return box

    def _injuries(self):
        hurt = sorted((p for p in self.user.roster if p.is_injured), key=lambda p: -p.grade)
        box, lay = panel("Injury report", f"{len(hurt)} out" if len(hurt) > 5 else "")
        for p in hurt[:5]:
            wk = max(0, p.injury["weeks"])
            lay.addWidget(self._person_row(p.id, p.name, f"{p.position} · {p.injury['name']}",
                                           "Season" if p.injury.get("season_ending") else f"{wk} wk", T("bad")))
        if not hurt:
            lay.addWidget(label("No injuries. Full strength.", "muted"))
        return box

    def _news(self):
        lg = self.lg
        box, lay = panel("League news", "News ›", lambda: self.main.goto("news"))
        d = {"headlines": menu_summary.headlines(lg),
             "teams": {a: {"colors": list(t.colors)} for a, t in lg.teams.items()}}
        for w in headline_rows(d, 6 if self.roomy else 4):
            lay.addWidget(w)
        if not d["headlines"]:
            lay.addWidget(label("Nothing yet.", "muted"))
        lay.addStretch(1)
        return box
