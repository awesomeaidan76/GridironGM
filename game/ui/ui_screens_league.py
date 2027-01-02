"""
ui_screens_league.py — League screens: Schedule, Game Center, Standings,
Stats, Players, Teams, Playoffs, History and News.
"""
import re
from collections import Counter

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QScrollArea, QSpinBox, QTabWidget, QTextBrowser,
                             QVBoxLayout, QWidget)

import draft_classes
import officials
import records
import ui_columns
import ui_hover
import ui_stats
from glossary import group_tips
import weather
from ui_live import has_live_data
from eras import TREND_KEYS
from ratings import POSITIONS
from season import playoff_pairs, playoff_round_name
from settings import settings
from stats import fantasy_like_value, summary_line, total_tackles
from ui_screens_club import Screen, scrolled, story_row
from ui_theme import GAP, ROW, T, accent, result_color
from ui_art import badge_icon, face_icon
from ui_card import PlayerCard
from ui_menu import ShortLabel, label, panel
from ui_widgets import (ALIGN_CENTER, ALIGN_RIGHT, Card, DataTable, LineChart, TeamBadge, team_cell, cell,
                        clear_layout, filter_chips, h_label, mine_color, money)


# ── Schedule ──────────────────────────────────────────────────────────────────

class ScheduleScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        top = QHBoxLayout()
        top.addWidget(QLabel("Week:"))
        self.week = QComboBox()
        self.week.setMinimumWidth(160)
        self.week.currentIndexChanged.connect(lambda _i: self._fill_week())
        for text, step, tip in (("‹", -1, "The week before"), ("›", 1, "The week after")):
            b = QPushButton(text)
            b.setObjectName("chipbtn")
            b.setToolTip(tip)
            b.setAccessibleName(tip)
            b.clicked.connect(lambda _c=False, d=step: self._turn(d))
            top.addWidget(b)
            if step < 0:
                top.addWidget(self.week)
        self.byes = label("", "muted")
        top.addSpacing(10)
        top.addWidget(self.byes)
        top.addStretch(1)
        self.outer.addLayout(top)
        body = QHBoxLayout()
        body.setSpacing(GAP)
        wk_card = Card("Games")
        self.games = DataTable(["Away", "", "Home", "", "Status", "Notes"], stretch=5, sortable=False)
        self.games.header_tips = {"Status": "Final score, or when the game kicks off."}
        self.games.on_activate = self._open
        wk_card.add(self.games)
        body.addWidget(wk_card, 3)
        my_card = Card("Your Season")
        self.mine = DataTable(["Wk", "Opponent", "Result", "Record"], stretch=1, sortable=False)
        self.mine.on_activate = self._open
        self.mine.optional = (("Record",),)
        my_card.add(self.mine)
        body.addWidget(my_card, 2)
        self.outer.addLayout(body, 1)
        self._game_index = {}

    def refresh(self):
        lg = self.lg
        self.week.blockSignals(True)
        self.week.clear()
        for i in range(len(lg.schedule)):
            self.week.addItem(f"Week {i + 1}", ("W", i))
        for rnd in lg.playoff_results:
            self.week.addItem(rnd, ("P", rnd))
        if lg.phase == "regular":
            target = max(0, min(lg.week - 1, len(lg.schedule) - 1))
        else:
            target = self.week.count() - 1
        self.week.setCurrentIndex(max(0, target))
        self.week.blockSignals(False)
        self._fill_week()
        self._fill_mine()
        self.set_subtitle(f"{lg.year} season · double-click a played game to open the Game Center")

    def _turn(self, step):
        self.week.setCurrentIndex(max(0, min(self.week.count() - 1, self.week.currentIndex() + step)))

    def _club(self, abbr, bold=False, before="", mark=True):
        t, mine = self.lg.teams[abbr], mark and abbr == self.lg.user_abbr
        return cell(before + t.full_name, bold=bold, color=mine_color(mine), icon=badge_icon(t))

    def _fill_week(self):
        lg = self.lg
        self.byes.setText("")
        data = self.week.currentData()
        if data is None:
            self.games.set_rows([])
            return
        kind, key = data
        rows, keys = [], []
        if kind == "W":
            results = {(g.home, g.away): g for g in lg.results.get(key, [])}
            for h, a in lg.schedule[key]:
                g = results.get((h, a))
                if g:
                    self._game_index[id(g)] = g
                    w = g.winner
                    rows.append([self._club(a, w == a),
                                 cell(g.away_score, g.away_score, bold=w == a),
                                 self._club(h, w == h),
                                 cell(g.home_score, g.home_score, bold=w == h),
                                 "Final" + (" (OT)" if g.overtime else ""), _game_note(g)])
                    keys.append(id(g))
                else:
                    rows.append([self._club(a), "",
                                 self._club(h), "",
                                 "Scheduled", f"OVR {lg.team_rating(a)} @ {lg.team_rating(h)}"])
                    keys.append(None)
            playing = {t for pair in lg.schedule[key] for t in pair}
            byes = [t for t in lg.teams if t not in playing]
            if byes:
                self.byes.setText("Off this week: " + ", ".join(sorted(lg.teams[t].name for t in byes)))
        else:
            for g in lg.playoff_results.get(key, []):
                self._game_index[id(g)] = g
                w = g.winner
                rows.append([self._club(g.away, w == g.away),
                             cell(g.away_score, bold=w == g.away),
                             self._club(g.home, w == g.home),
                             cell(g.home_score, bold=w == g.home), "Final" + (" (OT)" if g.overtime else ""),
                             _game_note(g)])
                keys.append(id(g))
        self.games.set_rows(rows, keys)

    def _fill_mine(self):
        lg = self.lg
        me = lg.user_abbr
        rows, keys = [], []
        w = l = t = 0
        for i, wk in enumerate(lg.schedule):
            game = next(((h, a) for h, a in wk if me in (h, a)), None)
            if game is None:
                rows.append([i + 1, cell("BYE", color=T("muted")), "", ""])
                keys.append(None)
                continue
            h, a = game
            opp = a if h == me else h
            res = next((g for g in lg.results.get(i, []) if g.home == h and g.away == a), None)
            club = self._club(opp, before="vs " if h == me else "@ ")
            if res:
                ms, ts = res.score_of(me), res.score_of(opp)
                r = "W" if ms > ts else "L" if ms < ts else "T"
                w += r == "W"
                l += r == "L"
                t += r == "T"
                self._game_index[id(res)] = res
                rows.append([i + 1, club, cell(f"{r} {ms}-{ts}", color=result_color(r), bold=True),
                             f"{w}-{l}" + (f"-{t}" if t else "")])
                keys.append(id(res))
            else:
                rows.append([i + 1, club, "", ""])
                keys.append(None)
        for rnd, games in lg.playoff_results.items():
            for g in games:
                if me in (g.home, g.away):
                    ms, ts = g.score_of(me), g.score_of(g.opponent(me))
                    r = "W" if ms > ts else "L"
                    self._game_index[id(g)] = g
                    rows.append([rnd.split()[0], self._club(g.opponent(me), before="vs " if g.home == me else "@ "),
                                 cell(f"{r} {ms}-{ts}", color=result_color(r), bold=True), "Playoffs"])
                    keys.append(id(g))
        self.mine.set_rows(rows, keys)

    def _open(self, key):
        g = self._game_index.get(key)
        if g is not None:
            self.main.open_game(g)


def _game_note(g):
    best = None
    for pid, line in g.player_stats.items():
        v = fantasy_like_value(line)
        if best is None or v > best[0]:
            best = (v, pid, line)
    if not best:
        return ""
    name, pos, team, _ = g.player_meta[best[1]]
    return f"{name} ({team}): {summary_line(best[2], pos)}"


# ── Game Center ───────────────────────────────────────────────────────────────

BOX_GROUPS = [("Passing", "pass_att"), ("Rushing", "rush_att"), ("Receiving", "targets"),
              ("Defense", None), ("Kicking", "xpa"), ("Punting", "punts"), ("Returns", None),
              ("Snaps", None), ("Grades", None)]


def _amount(value):
    """The size of a stat for its bar: '7/12 (58%)' is 58, '3-25' is 3, '31:04' is minutes."""
    text = str(value)
    if "%" in text:
        return float(text.split("(")[1].split("%")[0])
    if ":" in text:
        minutes, seconds = text.split(":")
        return int(minutes) + int(seconds) / 60
    m = re.match(r"[+-]?\d+(\.\d+)?", text)
    return max(0.0, float(m.group())) if m else 0.0


class CompareRow(QFrame):
    """One team stat for both clubs, with a bar split by their shares; the larger side is brighter."""

    def __init__(self, name, away, away_value, home, home_value):
        super().__init__()
        self.setObjectName("panel")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 5, 12, 7)
        lay.setSpacing(4)
        row = QHBoxLayout()
        a, h = _amount(away_value), _amount(home_value)
        row.addWidget(label(away, "muted"))
        row.addWidget(label(str(away_value), "strong"))
        row.addStretch(1)
        row.addWidget(label(name, "sub"))
        row.addStretch(1)
        row.addWidget(label(str(home_value), "strong"))
        row.addWidget(label(home, "muted"))
        lay.addLayout(row)
        bar = QHBoxLayout()
        bar.setSpacing(2)
        for mine, other in ((a, h), (h, a)):
            piece = QFrame()
            piece.setFixedHeight(5)
            piece.setStyleSheet(f"background: {accent() if mine > other else T('border')}; border: none;")
            bar.addWidget(piece, max(1, round(1000 * mine / (a + h))) if a + h else 1)
        lay.addLayout(bar)


def box_tables(main, g, open_players=True):
    """Both clubs' player box scores side by side. `g` is a GameResult, or anything with its player_stats,
    player_meta, home and away (the match view passes the box score as it stood at a play)."""
    lg = main.lg
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, ROW, 0, 0)
    lay.setSpacing(1)
    for abbr in (g.away, g.home):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 0, 4, 0)
        col.setSpacing(1)
        lines = [(pid, line) for pid, line in g.player_stats.items() if g.player_meta[pid][2] == abbr]
        for group, key in BOX_GROUPS:
            if group == "Defense":
                sel = [(pid, l) for pid, l in lines if total_tackles(l) + l["sacks"] + l["def_int"] + l["pd"] > 0]
                sel.sort(key=lambda x: -(total_tackles(x[1]) + x[1]["sacks"] * 3 + x[1]["def_int"] * 4))
            elif group == "Returns":
                sel = [(pid, l) for pid, l in lines if l["kr"] + l["pr"] > 0]
            elif group == "Grades":
                sel = [(pid, l) for pid, l in lines if l["grade_n"]]
                sel.sort(key=lambda x: -(x[1]["grade_pts"] / x[1]["grade_n"]))
            elif group == "Snaps":
                sel = [(pid, l) for pid, l in lines if l["off_snaps"] + l["def_snaps"] > 0]
                sel.sort(key=lambda x: (POSITIONS.index(g.player_meta[x[0]][1]),
                                        -(x[1]["off_snaps"] + x[1]["def_snaps"])))
            else:
                sel = [(pid, l) for pid, l in lines if l[key] > 0]
                sk = {"Passing": "pass_att", "Rushing": "rush_yds", "Receiving": "rec_yds"}.get(group, key)
                sel.sort(key=lambda x: -x[1][sk])
            if not sel:
                continue
            head = QHBoxLayout()
            head.setContentsMargins(6, 6, 0, 2)
            head.addWidget(label(f"{lg.teams[abbr].name} {group.lower()}", "h3"))
            col.addLayout(head)
            table = DataTable(["Player"] + ui_stats.columns(group), stretch=0)
            table.header_tips = group_tips(group)
            rows, keys = [], []
            for pid, l in sel:
                name, pos, _, num = g.player_meta[pid]
                man = lg.find_player(pid)
                icon = face_icon(man, lg.teams[abbr]) if man else None
                rows.append([cell(f"{name} ({pos})", icon=icon)] + ui_stats.values(group, l))
                keys.append(pid)
            table.set_rows(rows, keys)
            table.fit_height()
            if open_players:
                table.on_activate = main.open_player
            ui_hover.attach(table, main)
            col.addWidget(table)
        col.addStretch(1)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)
    return w


def team_stats_page(g):
    """Both clubs' team totals, row by row."""
    a, h = g.team_stats[g.away], g.team_stats[g.home]
    def pct(n, d):
        return f"{n}/{d}" + (f" ({100 * n / d:.0f}%)" if d else "")

    def top(s):
        v = int(s["top"])
        return f"{v // 60}:{v % 60:02d}"
    rows = [
        ["First downs", a["first_downs"], h["first_downs"]],
        ["Total yards", a["total_yds"], h["total_yds"]],
        ["Passing yards (net)", a["pass_yds"] - a["sack_yds"], h["pass_yds"] - h["sack_yds"]],
        ["Comp / Att", f"{a['pass_cmp']}/{a['pass_att']}", f"{h['pass_cmp']}/{h['pass_att']}"],
        ["Sacks – yards", f"{a['sacked']}-{a['sack_yds']}", f"{h['sacked']}-{h['sack_yds']}"],
        ["Rushing yards", a["rush_yds"], h["rush_yds"]],
        ["Rushing attempts", a["rush_att"], h["rush_att"]],
        ["Yards per play", f"{a['total_yds'] / max(1, a['pass_att'] + a['sacked'] + a['rush_att']):.1f}",
         f"{h['total_yds'] / max(1, h['pass_att'] + h['sacked'] + h['rush_att']):.1f}"],
        ["3rd down", pct(a["third_conv"], a["third_att"]), pct(h["third_conv"], h["third_att"])],
        ["4th down", pct(a["fourth_conv"], a["fourth_att"]), pct(h["fourth_conv"], h["fourth_att"])],
        ["Red zone TD", pct(a["rz_td"], a["rz_trips"]), pct(h["rz_td"], h["rz_trips"])],
        ["Turnovers", a["turnovers"], h["turnovers"]],
        ["Penalties – yards", f"{a['penalties']}-{a['pen_yds']}", f"{h['penalties']}-{h['pen_yds']}"],
        ["Punts", a["punts"], h["punts"]],
        ["Time of possession", top(a), top(h)],
    ]
    if a["epa_plays"] and h["epa_plays"]:
        rows[9:9] = [
            ["EPA per play", f"{a['epa'] / a['epa_plays']:+.2f}", f"{h['epa'] / h['epa_plays']:+.2f}"],
            ["Success rate", pct(a["succ"], a["epa_plays"]), pct(h["succ"], h["epa_plays"])],
            ["Pressured dropbacks", pct(a["pressured"], a["dropbacks"]), pct(h["pressured"], h["dropbacks"])],
        ]
    box = QWidget()
    box.setObjectName("lines")
    grid = QGridLayout(box)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setSpacing(1)
    half = (len(rows) + 1) // 2
    for i, (name, av, hv) in enumerate(rows):
        grid.addWidget(CompareRow(name, g.away, av, g.home, hv), i % half, i // half)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    page = QWidget()
    lay = QVBoxLayout(page)
    lay.setContentsMargins(0, ROW, 0, 0)
    lay.addWidget(box)
    lay.addStretch(1)
    scroll.setWidget(page)
    return scroll


class GameCenterScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        self.outer.setSpacing(1)
        top = QHBoxLayout()
        top.setSpacing(GAP)
        top.addWidget(QLabel("Game:"))
        self.picker = QComboBox()
        self.picker.setMinimumWidth(420)
        self.picker.currentIndexChanged.connect(lambda _i: self._show())
        top.addWidget(self.picker)
        self.only_mine = QCheckBox("Only my games")
        self.only_mine.setChecked(True)
        self.only_mine.toggled.connect(lambda _c: self.refresh())
        top.addWidget(self.only_mine)
        top.addStretch(1)
        self.replay = QPushButton("Watch Replay")
        self.replay.setObjectName("primary")
        self.replay.clicked.connect(lambda _c=False: self.main.watch_game(self.games[self.picker.currentIndex()]))
        top.addWidget(self.replay)
        self.outer.addLayout(top)
        self.outer.addSpacing(GAP)
        self.board = QVBoxLayout()
        self.outer.addLayout(self.board)
        self.tabs = QTabWidget()
        self.outer.addWidget(self.tabs, 1)
        self.games = []
        self.pending = None

    def show_game(self, g):
        self.pending = g

    def refresh(self):
        lg = self.lg
        games = lg.all_results(include_playoffs=True)
        if self.only_mine.isChecked() and lg.user_abbr:
            mine = [g for g in games if lg.user_abbr in (g.home, g.away)]
            if self.pending is None or self.pending in mine:
                games = mine
        self.games = list(reversed(games))
        self.picker.blockSignals(True)
        self.picker.clear()
        for g in self.games:
            self.picker.addItem((g.playoff or f"Week {g.week}") + f":  {g.summary()}")
        idx = 0
        if self.pending is not None and self.pending in self.games:
            idx = self.games.index(self.pending)
        self.pending = None
        if self.games:
            self.picker.setCurrentIndex(idx)
        self.picker.blockSignals(False)
        self._show()

    def _show(self):
        clear_layout(self.board)
        self.tabs.clear()
        i = self.picker.currentIndex()
        if not (0 <= i < len(self.games)):
            lbl = QLabel("No games have been played yet.")
            lbl.setObjectName("muted")
            self.board.addWidget(lbl)
            self.set_subtitle("")
            self.replay.setEnabled(False)
            return
        g = self.games[i]
        self.replay.setEnabled(has_live_data(g))
        self.set_subtitle(f"{g.season} · {g.playoff or 'Week ' + str(g.week)}")
        self.board.addWidget(self._scoreboard(g))
        self.tabs.addTab(self._box(g), "Box Score")
        self.tabs.addTab(self._team_stats(g), "Team Stats")
        self.tabs.addTab(self._scoring(g), "Scoring")
        self.tabs.addTab(self._drives(g), "Drives")
        self.tabs.addTab(self._pbp(g), "Play-by-Play")
        self.tabs.addTab(self._highlights(g), "Highlights")

    def _scoreboard(self, g):
        """Both clubs with the line score between them, in one strip."""
        lg = self.lg
        away, home = lg.teams[g.away], lg.teams[g.home]
        bar = QFrame()
        bar.setObjectName("panel")
        bar.setStyleSheet(f"QFrame#panel {{ border-left: 6px solid {away.colors[0]}; "
                          f"border-right: 6px solid {home.colors[0]}; }}")
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(12)
        for t in (away, home):
            align = ALIGN_RIGHT if t is home else None
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addStretch(1)
            col.addWidget(label(t.full_name, "h2", align=align))
            rec = lg.standings.get(t.abbr)
            col.addWidget(label(rec.wlt() if rec else "", "muted", align=align))
            col.addStretch(1)
            score = label(str(g.score_of(t.abbr)), "matchscore", accent() if g.winner == t.abbr else None)
            if t is away:
                row.addWidget(TeamBadge(t, 48))
                row.addLayout(col)
                row.addStretch(1)
                row.addWidget(score)
                row.addSpacing(GAP)
                row.addLayout(self._line_score(g))
                row.addSpacing(GAP)
            else:
                row.addWidget(score)
                row.addStretch(1)
                row.addLayout(col)
                row.addWidget(TeamBadge(t, 48))
        return bar

    def _line_score(self, g):
        """Points by quarter, with the venue under it."""
        lg = self.lg
        n = max(4, len(g.quarters[g.home]), len(g.quarters[g.away]))
        col = QVBoxLayout()
        col.setSpacing(2)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(0)
        grid.addWidget(label("Final" + (" / OT" if g.overtime else ""), "strong"), 0, 0)
        for q in range(n):
            grid.addWidget(label(str(q + 1) if q < 4 else "OT", "muted", align=ALIGN_CENTER), 0, q + 1)
        for r, abbr in enumerate((g.away, g.home), 1):
            grid.addWidget(label(abbr, "strong"), r, 0)
            for q, pts in enumerate(g.quarters[abbr] + [0] * (n - len(g.quarters[abbr]))):
                grid.addWidget(label(str(pts), align=ALIGN_CENTER), r, q + 1)
        col.addLayout(grid)
        w = getattr(g, "weather", None)
        city = lg.teams[g.home].city
        v = getattr(g, "venue", None)
        if v and v.get("label"):
            city += f" · {v['label']} crowd"
        if getattr(g, "officials", None):
            city += f" · Referee {g.officials['ref']}"
        col.addWidget(label(f"{city} · {weather.describe(w)}" if w else city, "muted", align=ALIGN_CENTER))
        return col

    def _box(self, g):
        return box_tables(self.main, g)

    def _team_stats(self, g):
        return team_stats_page(g)

    def _club(self, abbr):
        """A club's cell: its badge and short name."""
        team = self.lg.teams.get(abbr)
        return cell(abbr, icon=badge_icon(team) if team else None)

    def _scoring(self, g):
        table = DataTable(["Qtr", "Time", "Team", "Play", g.away, g.home], stretch=3, sortable=False)
        table.set_rows([[q, clk, self._club(team), text, aw, hm] for q, clk, team, text, hm, aw in g.scoring])
        return table

    def _drives(self, g):
        table = DataTable(["Team", "Qtr", "Start", "Plays", "Yards", "Result"], stretch=5)
        rows = []
        for abbr in (g.away, g.home):
            for d in g.drives[abbr]:
                start = d["start"]
                rows.append([self._club(abbr), cell(f"Q{d['quarter']}" if d["quarter"] <= 4 else "OT", d["quarter"]),
                             cell(f"Own {start}" if start <= 50 else f"Opp {100 - start}", start),
                             d["plays"], d["yards"],
                             cell(d["result"], color=T("good") if d["result"] in ("Touchdown", "Field goal")
                                  else T("bad") if d["result"] in ("Interception", "Fumble", "Downs",
                                                                  "Turnover TD") else None)])
        table.set_rows(rows)
        return table

    def _pbp(self, g):
        table = DataTable(["Qtr", "Clock", "Team", "Situation", "Play"], stretch=4, sortable=False)
        rows = []
        for q, clk, team, sit, text, kind in g.plays:
            col = None
            up = text.upper()
            if kind == "score":
                col = accent()
            elif "INTERCEPTED" in up or "FUMBLE" in up:
                col = T("bad")
            elif "INJURY" in up:
                col = T("warn")
            elif kind == "note":
                col = T("muted")
            rows.append([q, clk, self._club(team), sit, cell(text, color=col, bold=kind == "score")])
        if not rows:
            rows.append(["", "", "", "", "Play-by-play was not recorded for this game."])
        table.set_rows(rows)
        return table

    def _highlights(self, g):
        lg = self.lg
        box = QTextBrowser()
        parts = []
        winner = g.winner
        if winner:
            loser = g.loser
            margin = abs(g.home_score - g.away_score)
            verb = "edged" if margin <= 3 else "beat" if margin <= 14 else "routed"
            parts.append(f"<h3>{lg.teams[winner].full_name} {verb} the {lg.teams[loser].full_name}, "
                         f"{max(g.home_score, g.away_score)}-{min(g.home_score, g.away_score)}"
                         f"{' in overtime' if g.overtime else ''}.</h3>")
        else:
            parts.append(f"<h3>{g.summary()} — a tie.</h3>")
        perf = sorted(((fantasy_like_value(l), pid, l) for pid, l in g.player_stats.items()),
                      key=lambda x: -x[0])[:6]
        parts.append("<b>Top performers</b><ul>")
        for _, pid, l in perf:
            name, pos, team, _ = g.player_meta[pid]
            parts.append(f"<li><b>{name}</b> ({pos}, {team}) — {summary_line(l, pos)}</li>")
        parts.append("</ul>")
        big = [p for p in g.plays if p[5] == "play" and any(
            k in p[4] for k in ("TOUCHDOWN", "INTERCEPTED", "FUMBLE", "BLOCKED"))]
        long_plays = []
        for p in g.plays:
            if p[5] != "play" or " for " not in p[4]:
                continue
            try:
                yds = int(p[4].split(" for ")[-1].split(" ")[0])
            except ValueError:
                continue
            if yds >= 30:
                long_plays.append(p)
        key_plays = (big + long_plays)[:12]
        if key_plays:
            parts.append("<b>Key plays</b><ul>")
            for q, clk, team, sit, text, _ in key_plays:
                parts.append(f"<li>{q} {clk} · {team}: {text}</li>")
            parts.append("</ul>")
        if g.injuries:
            parts.append("<b>Injuries</b><ul>")
            for pid, name, team, inj, wk in g.injuries:
                parts.append(f"<li>{name} ({team}) — {inj}, {wk} wk</li>")
            parts.append("</ul>")
        if g.inactives:
            parts.append("<b>Inactives</b><ul>")
            for abbr in (g.away, g.home):
                eqb = (g.emergency_qb or {}).get(abbr)
                names = [f"{pos} {name}" for pid, name, pos in g.inactives.get(abbr, []) if pid != eqb]
                line = ", ".join(names) or "none"
                if eqb is not None:
                    who = next((n for pid, n, _p in g.inactives.get(abbr, []) if pid == eqb), "")
                    line += f" · emergency QB {who}"
                parts.append(f"<li>{abbr}: {line}</li>")
            parts.append("</ul>")
        box.setHtml("".join(parts))
        return box


# ── Standings ─────────────────────────────────────────────────────────────────

class StandingsScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        chips, get = filter_chips([("division", "Divisions"), ("conference", "Conference / Seeds"),
                                   ("league", "League")], self._set_mode, state_key="standings")
        self.mode = get()
        self.outer.addWidget(chips)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.inner = QWidget()
        self.inner.setObjectName("screen")
        self.grid = QGridLayout(self.inner)
        self.grid.setHorizontalSpacing(GAP)
        self.grid.setVerticalSpacing(GAP)
        self.grid.setContentsMargins(0, 0, 0, 0)
        scroll.setWidget(self.inner)
        self.outer.addWidget(scroll, 1)

    def _set_mode(self, m):
        self.mode = m
        self.refresh()

    COLS = ["Team", "W", "L", "T", "Pct", "PF", "PA", "Diff", "Div", "Conf", "Home", "Away", "Strk"]

    def _row(self, r, seed=None):
        lg = self.lg
        t = lg.teams[r.abbr]
        mine = r.abbr == lg.user_abbr
        name = (f"{seed}. " if seed else "") + t.full_name
        return [cell(name, bold=mine, color=mine_color(mine), icon=badge_icon(t)), r.w, r.l, r.t,
                cell(f"{r.pct:.3f}".lstrip("0"), r.pct), r.pf, r.pa,
                cell(f"{r.diff:+d}", r.diff, color=T("good") if r.diff > 0 else T("bad") if r.diff < 0 else None),
                f"{r.div_w}-{r.div_l}" + (f"-{r.div_t}" if r.div_t else ""),
                f"{r.conf_w}-{r.conf_l}" + (f"-{r.conf_t}" if r.conf_t else ""),
                f"{r.home_w}-{r.home_l}", f"{r.away_w}-{r.away_l}", r.streak]

    def refresh(self):
        lg = self.lg
        clear_layout(self.grid)
        self.set_subtitle(f"{lg.year} · {lg.week_label}")
        if self.mode == "division":
            i = 0
            for conf, divs in lg.structure.items():
                for div in divs:
                    recs = lg.division_standings(conf, div)
                    self._table(f"{conf} {div}", [self._row(r) for r in recs], [r.abbr for r in recs], i // 2, i % 2)
                    i += 1
            self.grid.setRowStretch(i // 2, 1)
        elif self.mode == "conference":
            n = settings["playoff_teams"]
            for ci, conf in enumerate(lg.structure):
                seeds = lg.playoff_seeds.get(conf) or lg.conference_seeds(conf, n)
                rest = sorted((r for r in (lg.standings[a] for divs in lg.structure[conf].values()
                                           for a in divs) if r.abbr not in seeds),
                              key=lambda r: r.sort_key(), reverse=True)
                rows = [self._row(lg.standings[a], i + 1) for i, a in enumerate(seeds)]
                rows += [self._row(r) for r in rest]
                self._table(f"{conf}: the top {len(seeds)} are in", rows, list(seeds) + [r.abbr for r in rest], 0, ci)
            self.grid.setRowStretch(1, 1)
        else:
            recs = sorted(lg.standings.values(), key=lambda r: r.sort_key(), reverse=True)
            self._table("League", [self._row(r, i + 1) for i, r in enumerate(recs)], [r.abbr for r in recs], 0, 0, True)
            self.grid.setRowStretch(1, 1)

    def _table(self, title, rows, keys, row, column, sortable=False):
        """One group of clubs. Its name stands where the "Team" heading would, which saves a line each."""
        ties = any(r.t for r in self.lg.standings.values())
        keep = [i for i, c in enumerate(self.COLS) if (c != "T" or ties) and (sortable or c not in ("Home", "Away"))]
        t = DataTable([title] + [self.COLS[i] for i in keep[1:]], stretch=0, sortable=sortable)
        t.header_tips = {title: "Double-click a club to open its page."}
        t.spread = True
        t.optional = (("PF", "PA"), ("Conf",), ("Diff",), ("Div",))
        t.set_rows([[r[i] for i in keep] for r in rows], keys)
        t.keep_names(225)
        t.fit_height()
        t.on_activate = self.main.open_team
        self.grid.addWidget(t, row, column)


# ── Stats ─────────────────────────────────────────────────────────────────────

STAT_TABS = [("Passing", "Passing"), ("Rushing", "Rushing"), ("Receiving", "Receiving"),
             ("Defense", "Defense"), ("Kicking", "Kicking"), ("Punting", "Punting"),
             ("Returns", "Returns"), ("AdvPass", "Adv. Passing"), ("AdvRush", "Adv. Rushing"),
             ("AdvRec", "Adv. Receiving"), ("QBDecisions", "QB Decisions"), ("Grades", "Grades"), ("Blocking", "Blocking"), ("PassRush", "Pass Rush"),
             ("RunDef", "Tackling"), ("Coverage", "Coverage"),
             ("TeamOff", "Team Offense"), ("TeamDef", "Team Defense"), ("TeamAdv", "Team Advanced")]


class StatsScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        chips, get = filter_chips(STAT_TABS, self._set_group, "Passing", state_key="stats")
        self.group = get()
        self.outer.addWidget(chips)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Season:"))
        self.season = QComboBox()
        self.season.currentIndexChanged.connect(lambda _i: self._fill())
        bar.addWidget(self.season)
        bar.addWidget(QLabel("Team:"))
        self.team = QComboBox()
        self.team.currentIndexChanged.connect(lambda _i: self._fill())
        bar.addWidget(self.team)
        bar.addWidget(QLabel("Position:"))
        self.pos = QComboBox()
        self.pos.addItem("All", None)
        for p in POSITIONS:
            self.pos.addItem(p, p)
        self.pos.currentIndexChanged.connect(lambda _i: self._fill())
        bar.addWidget(self.pos)
        self.qualified = QCheckBox("Qualified only")
        self.qualified.setChecked(True)
        self.qualified.toggled.connect(lambda _c: self._fill())
        bar.addWidget(self.qualified)
        self.playoffs = QCheckBox("Playoffs")
        self.playoffs.toggled.connect(lambda _c: self._fill())
        bar.addWidget(self.playoffs)
        bar.addStretch(1)
        self.outer.addLayout(bar)
        self.table = DataTable(["Player"], stretch=0)
        self.table.on_activate = self._activate
        ui_hover.attach(self.table, main)
        self.outer.addWidget(self.table, 1)
        self._loading = False

    def _set_group(self, g):
        self.group = g
        self._fill()

    def _activate(self, key):
        if isinstance(key, str):
            self.main.open_team(key)
        else:
            self.main.open_player(key)

    def refresh(self):
        lg = self.lg
        self._loading = True
        cur = self.season.currentData()
        self.season.clear()
        years = []
        if lg.phase in ("regular", "playoffs"):
            years.append(lg.year)
        years += sorted({h["year"] for h in lg.history}, reverse=True)
        for y in years:
            self.season.addItem(str(y), y)
        if cur in years:
            self.season.setCurrentIndex(years.index(cur))
        tcur = self.team.currentData()
        self.team.clear()
        self.team.addItem("All teams", None)
        for t in lg.team_list():
            self.team.addItem(t.full_name, t.abbr)
        if tcur:
            self.team.setCurrentIndex(max(0, self.team.findData(tcur)))
        self._loading = False
        self._fill()

    def _season_lines(self, year, playoffs):
        """[(player, team_abbr, statline)] for a season."""
        lg = self.lg
        out = []
        current = year == lg.year and lg.phase in ("regular", "playoffs")
        seen = set()
        for p in lg.all_players(include_fa=True) + lg.retired:
            if p.id in seen:
                continue
            seen.add(p.id)
            if current:
                s = p.playoff_stats if playoffs else p.season_stats
                if s["gp"]:
                    out.append((p, p.team or "FA", s))
            else:
                c = p.career.get(year)
                if c:
                    s = c.get("playoffs", Counter()) if playoffs else c["stats"]
                    if s["gp"]:
                        out.append((p, c["team"], s))
        return out

    def _fill(self):
        if self._loading:
            return
        lg = self.lg
        year = self.season.currentData()
        if year is None:
            self.table.set_rows([])
            return
        playoffs = self.playoffs.isChecked()
        if self.group in ("TeamOff", "TeamDef", "TeamAdv"):
            self._fill_teams(year)
            return
        title, qual, sort_col = ui_stats.LEADERBOARDS[self.group]
        cols = ["Player", "Team", "Pos", "Age", "GP"] + ui_stats.columns(self.group)
        self.table.header_tips = group_tips(self.group)
        self.table.columns = cols
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        team_f = self.team.currentData()
        pos_f = self.pos.currentData()
        lines = self._season_lines(year, playoffs)
        rows, keys, people = [], [], []
        team_games = max(1, max((s["gp"] for _, _, s in lines), default=1))
        team_tgt = Counter()
        for _, abbr, s in lines:
            team_tgt[abbr] += s["targets"]
        for p, abbr, s in lines:
            if team_f and abbr != team_f:
                continue
            if pos_f and p.position != pos_f:
                continue
            if self.qualified.isChecked() and not qual(s, team_games if not playoffs else 0):
                continue
            if not qual(s, 0):
                continue
            age = p.age - (lg.year - year)
            mine = abbr == lg.user_abbr
            rows.append([cell(p.name, color=mine_color(mine),
                              bold=mine), abbr, cell(p.position, POSITIONS.index(p.position)), age,
                         s["gp"]] + ui_stats.values(self.group, s, {"team_tgt": team_tgt[abbr]}))
            keys.append(p.id)
            people.append((p, abbr))
        few = len(rows) <= 300                  # drawing 1,500 faces takes a second, so long lists go without
        for row, (p, abbr) in zip(rows, people):
            t = lg.teams.get(abbr)
            row[1] = cell(abbr, icon=badge_icon(t) if t else None)
            if few:
                row[0]["icon"] = face_icon(p, t)
        # Default ordering by the group's headline stat
        idx = cols.index(sort_col)

        def sk(r):
            v = r[idx]
            return v["sort"] if isinstance(v, dict) and v["sort"] is not None else (v if isinstance(v, (int, float)) else 0)
        order = sorted(range(len(rows)), key=lambda i: -sk(rows[i]))
        self.table.set_rows([rows[i] for i in order], [keys[i] for i in order])
        self.set_subtitle(f"{year} {'playoffs' if playoffs else 'regular season'} · "
                          f"{len(rows)} players · click a column header to sort")

    def _fill_teams(self, year):
        lg = self.lg
        self.table.header_tips = {}
        if self.group == "TeamAdv":
            return self._fill_team_adv(year)
        defense = self.group == "TeamDef"
        self.table.header_tips = {
            "Pts/G": "Points allowed per game.", "Yds/G": "Yards allowed per game.",
            "Pass/G": "Net passing yards allowed per game (sack yardage taken off).",
            "Rush/G": "Rushing yards allowed per game.", "Y/Play": "Yards allowed per play.",
            "1st Dn": "First downs allowed.", "3rd %": "Third-down conversion rate allowed.",
            "TO": "Takeaways: interceptions plus fumbles recovered.", "Sacks": "Sacks made by the defense.",
            "Pen Yds": "Penalty yards by its opponents."} if defense else {
            "Pass/G": "Net passing yards per game (sack yardage taken off).",
            "Sacks": "Times its quarterbacks were sacked.", "1st Dn": "First downs gained."}
        cols = ["Team", "GP", "Pts/G", "Yds/G", "Pass/G", "Rush/G", "Y/Play", "1st Dn", "3rd %",
                "TO", "Sacks", "Pen Yds"]
        self.table.columns = cols
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        if year == lg.year and lg.phase in ("regular", "playoffs"):
            games = lg.all_results(include_playoffs=False)
        else:
            games = []
        tot = {a: Counter() for a in lg.teams}
        gp = Counter()
        for g in games:
            for abbr in (g.home, g.away):
                src = g.team_stats[g.opponent(abbr)] if defense else g.team_stats[abbr]
                tot[abbr].update(src)
                gp[abbr] += 1
        rows, keys = [], []
        if not games:
            hist = next((h for h in lg.history if h["year"] == year), None)
            for a, t in lg.teams.items():
                if hist and a in hist["standings"]:
                    w, l, ti, pf, pa = hist["standings"][a]
                    n = max(1, w + l + ti)
                    rows.append([cell(t.full_name, icon=badge_icon(t)), n, cell(f"{(pa if defense else pf) / n:.1f}",
                                                      (pa if defense else pf) / n)] + [""] * 9)
                    keys.append(a)
        else:
            for a, s in tot.items():
                n = max(1, gp[a])
                plays = s["pass_att"] + s["sacked"] + s["rush_att"]
                rows.append([cell(lg.teams[a].full_name, icon=badge_icon(lg.teams[a])), gp[a],
                             cell(f"{s['points'] / n:.1f}", s["points"] / n),
                             cell(f"{s['total_yds'] / n:.1f}", s["total_yds"] / n),
                             cell(f"{(s['pass_yds'] - s['sack_yds']) / n:.1f}", (s['pass_yds'] - s['sack_yds']) / n),
                             cell(f"{s['rush_yds'] / n:.1f}", s["rush_yds"] / n),
                             cell(f"{s['total_yds'] / max(1, plays):.2f}", s["total_yds"] / max(1, plays)),
                             s["first_downs"],
                             cell(f"{100 * s['third_conv'] / max(1, s['third_att']):.1f}",
                                  s["third_conv"] / max(1, s["third_att"])),
                             s["turnovers"], s["sacked"], s["pen_yds"]])
                keys.append(a)
        rows_keys = sorted(zip(rows, keys), key=lambda rk: rk[0][2]["sort"] if isinstance(rk[0][2], dict) else 0,
                           reverse=not defense)
        self.table.set_rows([r for r, _ in rows_keys], [k for _, k in rows_keys])
        self.set_subtitle(f"{year} · team {'defense (opponent stats allowed)' if defense else 'offense'}")

    def _fill_team_adv(self, year):
        import advanced as adv
        lg = self.lg
        cols = ["Team", "GP", "Off EPA/Play", "Off Success", "Def EPA/Play", "Def Success",
                "Pass EPA/DB", "Pressure% Allowed", "Pressure% Made", "aDOT", "Net EPA/Play"]
        self.table.columns = cols
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        if not (year == lg.year and lg.phase in ("regular", "playoffs")):
            self.table.set_rows([])
            self.set_subtitle(f"{year} · advanced team stats are kept for the current season only")
            return
        off = {a: Counter() for a in lg.teams}
        dfn = {a: Counter() for a in lg.teams}
        gp = Counter()
        for g in lg.all_results(include_playoffs=False):
            for abbr in (g.home, g.away):
                off[abbr].update(g.team_stats[abbr])
                dfn[abbr].update(g.team_stats[g.opponent(abbr)])
                gp[abbr] += 1
        pass_epa = Counter()
        for p in lg.all_players():
            if p.team and p.season_stats["dropbacks"]:
                pass_epa[p.team] += p.season_stats["pass_epa"]
        rows, keys = [], []
        for a, o in off.items():
            d = dfn[a]
            oe, de_ = adv.team_epa_per_play(o), adv.team_epa_per_play(d)
            pdb = pass_epa[a] / o["dropbacks"] if o["dropbacks"] else 0.0
            pa = 100.0 * o["pressured"] / o["dropbacks"] if o["dropbacks"] else 0.0
            pm = 100.0 * d["pressured"] / d["dropbacks"] if d["dropbacks"] else 0.0
            ad = o["iay"] / o["pass_att"] if o["pass_att"] else 0.0
            rows.append([cell(lg.teams[a].full_name, icon=badge_icon(lg.teams[a])), gp[a],
                         cell(f"{oe:+.3f}", oe, bold=True), cell(f"{adv.team_success(o):.1f}%", adv.team_success(o)),
                         cell(f"{de_:+.3f}", -de_, bold=True), cell(f"{adv.team_success(d):.1f}%", -adv.team_success(d)),
                         cell(f"{pdb:+.3f}", pdb), cell(f"{pa:.1f}%", -pa), cell(f"{pm:.1f}%", pm),
                         cell(f"{ad:.1f}", ad), cell(f"{oe - de_:+.3f}", oe - de_, bold=True)])
            keys.append(a)
        order = sorted(range(len(rows)), key=lambda i: -rows[i][10]["sort"])
        self.table.set_rows([rows[i] for i in order], [keys[i] for i in order])
        self.set_subtitle(f"{year} · EPA = expected points added per play (see the Glossary). "
                          "Defense columns: lower is better")


# ── Players search ────────────────────────────────────────────────────────────

PLAYER_VIEWS = {
    "overview": ["Name", "Pos", "Team", "Age", "OVR", "Your Sch", "POT", "Trend", "Salary", "Yrs"],
    "growth": ["Name", "Pos", "Team", "Age", "OVR", "POT", "Speed", "Trend", "Personality"],
    "fit": ["Name", "Pos", "Team", "Age", "OVR", "Sch OVR", "Your Sch", "Best Role"],
    "contract": ["Name", "Pos", "Team", "Age", "OVR", "Salary", "Yrs", "Market Value", "Rep"],
}


class PlayersScreen(Screen):
    subtitle = "Every player in the league, including free agents."

    def __init__(self, main):
        super().__init__(main)
        bar = QHBoxLayout()
        bar.setSpacing(GAP)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Search by name…")
        self.name.textChanged.connect(lambda _t: self.refresh())
        bar.addWidget(self.name, 1)
        self.pos = QComboBox()
        self.pos.addItem("All positions", None)
        for p in POSITIONS:
            self.pos.addItem(p, p)
        self.pos.currentIndexChanged.connect(lambda _i: self.refresh())
        bar.addWidget(self.pos)
        self.team = QComboBox()
        self.team.currentIndexChanged.connect(lambda _i: self.refresh())
        bar.addWidget(self.team)
        bar.addWidget(QLabel("Age ≤"))
        self.age = QSpinBox()
        self.age.setRange(20, 45)
        self.age.setValue(45)
        self.age.valueChanged.connect(lambda _v: self.refresh())
        bar.addWidget(self.age)
        bar.addWidget(QLabel("OVR ≥"))
        self.min_ca = QSpinBox()
        self.min_ca.setRange(0, 99)
        self.min_ca.setValue(55)
        self.min_ca.valueChanged.connect(lambda _v: self.refresh())
        bar.addWidget(self.min_ca)
        views, get_view = filter_chips([(k, k.capitalize()) for k in PLAYER_VIEWS], self._set_view,
                                       state_key="players_view")
        self.view = get_view()
        bar.addWidget(views)
        self.outer.addLayout(bar)
        body = QHBoxLayout()
        body.setSpacing(1)
        self.colset = ui_columns.ColumnSet("players", PLAYER_VIEWS)
        self.table = DataTable(PLAYER_VIEWS[self.view], stretch=0)
        self.table.on_activate = self.main.open_player
        self.colset.connect(self.table, lambda: self.view, self.refresh)
        ui_hover.attach(self.table, main)
        bar.addWidget(ui_columns.columns_button(self.table))
        body.addWidget(self.table, 1)
        self.card = PlayerCard(main)
        self.card.follow(self.table)
        body.addWidget(self.card)
        self.outer.addLayout(body, 1)
        self._teams_loaded = False

    def _set_view(self, view):
        self.view = view
        self.refresh()

    def refresh(self):
        lg = self.lg
        if not self._teams_loaded:
            self.team.blockSignals(True)
            self.team.addItem("All teams", None)
            self.team.addItem("Free agents", "FA")
            self.team.addItem("My shortlist", "SHORT")
            for t in lg.team_list():
                self.team.addItem(t.full_name, t.abbr)
            self.team.blockSignals(False)
            self._teams_loaded = True
        q = self.name.text().strip().lower()
        pos = self.pos.currentData()
        tf = self.team.currentData()
        cols = self.colset.columns(self.view)
        ctx = ui_columns.Context(lg)
        if self.table.columns != cols:
            self.table.set_columns(cols)
        found = []
        for p in lg.all_players(include_fa=True):
            if q and q not in p.name.lower():
                continue
            if pos and p.position != pos:
                continue
            if tf == "FA" and p.team is not None:
                continue
            if tf == "SHORT" and p.id not in (getattr(lg, "shortlist", None) or []):
                continue
            if tf and tf not in ("FA", "SHORT") and p.team != tf:
                continue
            ovr = ctx.ovr(p)
            if p.age > self.age.value() or ovr < self.min_ca.value():
                continue
            found.append((ovr, p))
        found.sort(key=lambda x: -x[0])
        del found[1500:]
        rows = [[ui_columns.make(c, p, ctx) for c in cols] for _ovr, p in found]
        self.card.fill(rows, [p.id for _ovr, p in found])
        self.set_subtitle(f"{len(rows)} players match · double-click for the full profile")


# ── Teams ─────────────────────────────────────────────────────────────────────

class TeamsScreen(Screen):
    subtitle = "Double-click a team for its roster, coach and history."

    def __init__(self, main):
        super().__init__(main)
        self.tabs = QTabWidget()
        self.table = DataTable(["Team", "Conf", "Div", "Record", "OVR", "OFF", "DEF",
                                "Head Coach", "Offense", "Defense", "Payroll", "Titles"], stretch=0)
        self.table.on_activate = self.main.open_team
        self.tabs.addTab(self.table, "Teams")
        fo_w = QWidget()
        fl = QVBoxLayout(fo_w)
        fl.setContentsMargins(0, ROW, 0, 0)
        self.fo_note = QLabel()
        self.fo_note.setObjectName("sub")
        self.fo_note.setWordWrap(True)
        fl.addWidget(self.fo_note)
        self.fo_table = DataTable(["Team", "Plan", "Coach Seat", "Buy-in", "Coach & GM", "Priorities",
                                   "General Manager", "GM Style", "GM Traits", "GM Record", "Owner", "Power",
                                   "Coach Style"], stretch=8)
        self.fo_table.on_activate = self.main.open_team
        fl.addWidget(self.fo_table, 1)
        self.tabs.addTab(fo_w, "Front Offices")
        crew_w = QWidget()
        cl = QVBoxLayout(crew_w)
        cl.setContentsMargins(0, ROW, 0, 0)
        self.crew_note = QLabel()
        self.crew_note.setObjectName("sub")
        self.crew_note.setWordWrap(True)
        cl.addWidget(self.crew_note)
        self.crew_table = DataTable(["Referee", "Yrs Ref", "Crew G", "Flags/G", "Hold/G", "Cover/G", "Rough/G", "Snap/G",
                                     "This Week", "Known For"], stretch=9)
        cl.addWidget(self.crew_table, 1)
        self.tabs.addTab(crew_w, "Officiating Crews")
        self.outer.addWidget(self.tabs, 1)

    def refresh(self):
        lg = self.lg
        rows, keys = [], []
        sc = lg.unit_scale()
        for t in lg.team_list():
            u = t.unit_ratings()
            r = lg.standings[t.abbr]
            mine = t.abbr == lg.user_abbr
            rows.append([cell(t.full_name, bold=mine, color=mine_color(mine), icon=badge_icon(t)), t.conference,
                         t.division, cell(r.wlt(), r.pct), team_cell(u["OVR"], "OVR", sc),
                         team_cell(u["OFF"], "OFF", sc), team_cell(u["DEF"], "DEF", sc),
                         cell(t.coach.name, icon=face_icon(t.coach, t, coach=True)), t.coach.off_scheme,
                         t.coach.def_scheme, cell(money(t.payroll), t.payroll), t.titles])
            keys.append(t.abbr)
        self.table.set_rows(rows, keys)
        self._front_offices()
        self._crews()

    def _crews(self):
        """Every officiating crew's record over the last seasons, and the game it has next."""
        lg = self.lg
        officials.ensure(lg)
        working = {}
        if lg.phase == "regular" and lg.week < len(lg.schedule):
            for h, a in lg.schedule[lg.week]:
                c = officials.crew_for(lg, h)
                if c:
                    working[c["id"]] = f"{a} at {h}"
        rows, keys = [], []
        for c in sorted(lg.crews, key=lambda c: -officials.record(lg, c)["all"]):
            r = officials.record(lg, c)
            on = working.get(c["id"], "")
            mine = bool(lg.user_abbr) and lg.user_abbr in on.split()
            known = officials.known_for(lg, c)
            rows.append([cell(c["name"], bold=mine, color=mine_color(mine)), lg.year - c["since"] + 1, r["games"]]
                        + [cell(f"{r[k]:.1f}", r[k]) if r["games"] else "" for k in ("all", "holding", "coverage", "rough", "presnap")]
                        + [cell(on, bold=mine, color=mine_color(mine)), cell(known[:1].upper() + known[1:], tip=known or None)])
            keys.append(c["id"])
        self.crew_table.set_rows(rows, keys)
        self.crew_note.setText(f"Regular-season games of the last {officials.MEMORY} seasons, both teams' flags together. A crew that calls "
                               "more only costs more to a team that gives it more to call: discipline matters "
                               "more when a strict one is coming. Every crew lets more go in the playoffs.")

    def _front_offices(self):
        import front_office as fo
        import coaching
        from ui_coaching import mood_color, seat_color
        lg = self.lg
        fo.ensure(lg)
        coaching.ensure(lg)
        rows, keys = [], []
        for t in lg.team_list():
            g = fo.gm_of(t)
            o = fo.owner_traits(t.owner)
            mine = t.abbr == lg.user_abbr
            plan = t.plan or {}
            rows.append([cell(t.full_name, bold=mine, color=mine_color(mine), icon=badge_icon(t)),
                         "—" if mine else fo.plan_of(t),
                         cell(coaching.heat_label(coaching.heat(t)), -coaching.heat(t), color=seat_color(t)),
                         cell(coaching.buy_label(coaching.buy_in(t)), coaching.buy_in(t),
                              color=mood_color(coaching.buy_in(t), 38, 62)),
                         cell(coaching.work_label(coaching.working(t)), coaching.working(t),
                              color=mood_color(coaching.working(t), 45, 75)),
                         ", ".join(plan.get("focus") or []) if not mine else "",
                         "You" if g is None else g.name, "" if g is None else g.archetype,
                         "" if g is None else ", ".join(g.trait_words(3)),
                         "" if g is None else cell(g.record_str, g.win_pct),
                         fo.owner_type(o), t.power or "GM-led", fo.coach_style(t.coach)])
            keys.append(t.abbr)
        self.fo_table.set_rows(rows, keys)
        counts = fo.plan_summary(lg)
        buyers = sum(v for k, v in counts.items() if k in fo.BUYERS)
        sellers = sum(v for k, v in counts.items() if k in fo.SELLERS)
        self.fo_note.setText("Every CPU club has an owner, a general manager with his own personality and a "
                             "plan for the season. Plans: " + ", ".join(f"{k} {v}" for k, v in
                                                                        sorted(counts.items(), key=lambda kv: -kv[1]))
                             + f". {buyers} clubs are buying, {sellers} selling. Double-click a club for "
                               f"its full front-office profile.")


# ── Playoffs ──────────────────────────────────────────────────────────────────

def bracket_rounds(lg, conf, n):
    """The rounds of one conference: [(name, [game, (away, home) or None for one still open], [byes])].
    Changes nothing. Without seeds yet, the first round is the one that would be played today."""
    seeds = lg.playoff_seeds.get(conf) or lg.conference_seeds(conf, n)
    now = None
    if lg.phase == "playoffs" and lg.playoff_seeds and not lg.champion:
        now = playoff_round_name(lg)
    out, left, first = [], len(seeds), True
    while left > 1:
        pow2 = 1 << (left.bit_length() - 1)
        games = left // 2 if left == pow2 else left - pow2
        depth = (left - 1).bit_length()
        name = {1: "Conference Championship", 2: "Divisional Round"}.get(depth, "Wild Card Round")
        played = [g for g in lg.playoff_results.get(name, []) if lg.teams[g.home].conference == conf]
        byes = seeds[:left - 2 * games] if first else []
        if played:
            slots = played
        elif name == now:
            slots = [(a, h) for h, a in playoff_pairs(lg) if lg.teams[h].conference == conf]
        elif first and not lg.playoff_seeds:
            playing = seeds[left - 2 * games:]
            slots = [(playing[-1 - i], playing[i]) for i in range(games)]
        else:
            slots = [None] * games
        out.append((name, slots, byes))
        left, first = left - games, False
    return out


class BracketGame(QFrame):
    """Two clubs and the score. A played game opens in the Game Center."""

    def __init__(self, screen, slot, seeds, final=False):
        super().__init__()
        self.game = slot if slot is not None and not isinstance(slot, tuple) else None
        self.screen = screen
        lg = screen.lg
        pair = (self.game.away, self.game.home) if self.game else slot or (None, None)
        mine = lg.user_abbr in pair
        self.setObjectName("decision")
        edge = accent() if mine else T("border")
        self.setStyleSheet(f"QFrame#decision {{ background: {T('bg2')}; border: 1px solid {edge}; border-radius: 0; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(9, 7, 9, 7)
        lay.setSpacing(5)
        for abbr in pair:
            row = QHBoxLayout()
            row.setSpacing(6)
            if abbr is None:
                row.addWidget(label("To be decided", "muted"))
                row.addSpacing(1)
                lay.addLayout(row)
                continue
            t = lg.teams[abbr]
            lost = self.game is not None and self.game.winner != abbr
            row.addWidget(TeamBadge(t, 34 if final else 24))
            seed = label(str(seeds[abbr]) if abbr in seeds else "", "muted")
            seed.setFixedWidth(12)
            row.addWidget(seed)
            name = ShortLabel(t.full_name if screen.width() > 1080 else t.name, "muted" if lost else "strong")
            row.addWidget(name, 1)
            if self.game is not None:
                row.addWidget(label(str(self.game.score_of(abbr)), "muted" if lost else "strong"))
            else:
                row.addWidget(label(lg.standings[abbr].wlt(), "muted"))
            lay.addLayout(row)
        if self.game is not None:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip("Open the Game Center" + (" (this one went to overtime)" if self.game.overtime else ""))

    def mouseReleaseEvent(self, event):
        if self.game is not None:
            self.screen.main.open_game(self.game)


class PlayoffsScreen(Screen):
    """The bracket: a row for each conference, round by round, and the final at the right."""

    def __init__(self, main):
        super().__init__(main)
        self.inner = QWidget()
        self.inner.setObjectName("feed")
        self.lay = QVBoxLayout(self.inner)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(GAP)
        self.outer.addWidget(self.inner, 1)

    def refresh(self):
        lg = self.lg
        clear_layout(self.lay)
        n = settings["playoff_teams"]
        projected = not lg.playoff_seeds
        text = "Projected field if the season ended today" if projected else f"{lg.year} playoffs"
        if lg.phase == "playoffs" and not lg.champion:
            text += f" · next: {playoff_round_name(lg)}"
        self.set_subtitle(f"{text} · {max(map(len, lg.playoff_seeds.values())) if lg.playoff_seeds else n} clubs from each conference")
        if lg.champion:
            champ = lg.teams[lg.champion]
            box, lay = panel()
            box.setStyleSheet(f"QFrame#panel {{ border: none; border-left: 5px solid {T('gold')}; }}")
            row = QHBoxLayout()
            row.setSpacing(12)
            row.addWidget(TeamBadge(champ, 52))
            words = QVBoxLayout()
            words.setSpacing(0)
            words.addWidget(label(f"{lg.year} champions", "kind", T("gold")))
            words.addWidget(h_label(champ.full_name, "h1"))
            row.addLayout(words, 1)
            lay.addLayout(row)
            self.lay.addWidget(box)
        seeds = {}
        for conf in lg.structure:
            field = lg.playoff_seeds.get(conf) or lg.conference_seeds(conf, n)
            seeds.update({a: i + 1 for i, a in enumerate(field)})
        board = QGridLayout()
        board.setSpacing(GAP)
        rounds = {conf: bracket_rounds(lg, conf, n) for conf in lg.structure}
        last = max(len(r) for r in rounds.values())
        for row, (conf, columns) in enumerate(rounds.items()):
            for k, (name, slots, byes) in enumerate(columns):
                board.addWidget(self._round(f"{conf} · {name}", slots, byes, seeds), row, k)
            board.setRowStretch(row, 1)
        board.addWidget(self._final(seeds), 0, last, len(rounds), 1)
        for k in range(last + 1):
            board.setColumnStretch(k, 1)
        self.lay.addLayout(board, 1)

    def _round(self, title, slots, byes, seeds):
        box, lay = panel()
        lay.setSpacing(ROW)
        lay.addWidget(ShortLabel(title, "h3"))
        for a in byes:
            t = self.lg.teams[a]
            row = QHBoxLayout()
            row.setContentsMargins(9, 0, 9, 0)
            row.setSpacing(6)
            row.addWidget(TeamBadge(t, 22))
            number = label(str(seeds[a]), "muted")
            number.setFixedWidth(12)
            row.addWidget(number)
            row.addWidget(ShortLabel(t.full_name if self.width() > 1080 else t.name, "strong"), 1)
            row.addWidget(label("Bye week", "muted"))
            lay.addLayout(row)
        lay.addStretch(1)
        for slot in slots:
            lay.addWidget(BracketGame(self, slot, seeds))
            lay.addStretch(1)
        return box

    def _final(self, seeds):
        lg = self.lg
        name = "Championship Game"
        slot = next(iter(lg.playoff_results.get(name, [])), None)
        if slot is None and lg.phase == "playoffs" and not lg.champion and playoff_round_name(lg) == name:
            pairs = playoff_pairs(lg)
            slot = (pairs[0][1], pairs[0][0]) if pairs else None
        box, lay = panel()
        lay.addWidget(label(name, "h3", T("gold"), ALIGN_CENTER))
        lay.addStretch(1)
        lay.addWidget(BracketGame(self, slot, seeds, final=True))
        lay.addStretch(1)
        return box


# ── History ───────────────────────────────────────────────────────────────────

AWARD_ORDER = ["MVP", "Offensive Player of the Year", "Defensive Player of the Year",
               "Offensive Rookie of the Year", "Defensive Rookie of the Year", "Coach of the Year"]


class HistoryScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        self.tabs = QTabWidget()
        self.outer.addWidget(self.tabs, 1)
        # Seasons
        self.seasons = DataTable(["Year", "Champion", "Runner-up", "Best Record", "MVP", "Era",
                                  "Pts/G", "Pass %", "Comp %", "Y/A", "Y/C"], stretch=None)
        self.tabs.addTab(self.seasons, "Seasons")
        # Trends
        tw = QWidget()
        tl = QVBoxLayout(tw)
        tl.setContentsMargins(0, ROW, 0, 0)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Metric:"))
        self.metric = QComboBox()
        for k, label in TREND_KEYS:
            self.metric.addItem(label, k)
        self.metric.currentIndexChanged.connect(lambda _i: self._chart())
        bar.addWidget(self.metric)
        bar.addWidget(QLabel("Compare:"))
        self.metric2 = QComboBox()
        self.metric2.addItem("(none)", None)
        for k, label in TREND_KEYS:
            self.metric2.addItem(label, k)
        self.metric2.currentIndexChanged.connect(lambda _i: self._chart())
        bar.addWidget(self.metric2)
        bar.addStretch(1)
        tl.addLayout(bar)
        self.chart = LineChart(height=300)
        tl.addWidget(self.chart, 2)
        self.era_note = QLabel()
        self.era_note.setWordWrap(True)
        self.era_note.setObjectName("sub")
        tl.addWidget(self.era_note)
        self.trend_table = DataTable(["Year", "Era", "Pts/G", "Pass %", "Pass Att", "Comp %", "Y/A",
                                      "INT %", "Sack %", "Rush Att", "Y/C", "FG %", "Top scheme",
                                      "QB pipe", "RB pipe", "WR pipe", "DB pipe"], stretch=None)
        tl.addWidget(self.trend_table, 2)
        self.tabs.addTab(tw, "Eras && Trends")
        # Awards
        self.awards = DataTable(["Year"] + ["MVP", "OPOY", "DPOY", "OROY", "DROY", "Coach", "Comeback",
                                            "Special Teams"], stretch=None)
        self.awards.header_tips = {"Coach": "Coach of the Year.", "Special Teams": "Special Teams Player of the Year."}
        self.tabs.addTab(self.awards, "Awards")
        # Records
        rw = QWidget()
        rl = QVBoxLayout(rw)
        rl.setContentsMargins(0, ROW, 0, 0)
        rbar = QHBoxLayout()
        self.rec_kind = QComboBox()
        self.rec_kind.addItem("Single season", "season")
        self.rec_kind.addItem("Career", "career")
        self.rec_kind.addItem("Single game", "game")
        self.rec_kind.addItem("Team, single game", "team")
        self.rec_kind.currentIndexChanged.connect(lambda _i: self._rec_kind_changed())
        rbar.addWidget(self.rec_kind)
        self.rec_cat = QComboBox()
        self._rec_cats = None
        self._fill_rec_cats("season")
        self.rec_cat.currentIndexChanged.connect(lambda _i: self._records())
        rbar.addWidget(self.rec_cat)
        rbar.addStretch(1)
        rl.addLayout(rbar)
        self.rec_table = DataTable(["#", "Value", "Player", "Pos", "Team / Status", "Season / Yrs"],
                                   stretch=2, sortable=False)
        self.rec_table.header_tips = {"#": "Place in the record book.", "Value": "The record figure."}
        self.rec_table.on_activate = self.main.open_player
        rl.addWidget(self.rec_table, 1)
        self.tabs.addTab(rw, "Record Book")
        # Draft classes
        self.classes = DataTable(["Draft", "Billed as", "Turned out as", "Era", "Pro Bowl level", "Elite",
                                  "Best players", "First pick"], stretch=6)
        self.classes.header_tips = {
            "Draft": "The spring the class was drafted.",
            "Billed as": "What the media called the class before the draft.",
            "Turned out as": f"How the class is remembered, judged once it has played {draft_classes.JUDGE_AFTER} "
                             "seasons and updated as careers go on.",
            "Era": "The stretch of years the class belonged to, once scouts noticed it. Eras grow out of what the "
                   "league rewards, can overlap, and end when their time has passed.",
            "Pro Bowl level": f"Drafted players who have reached {draft_classes.HIT} overall so far.",
            "Elite": f"Drafted players who have reached {draft_classes.STAR} overall so far.",
            "Best players": "The highest peaks so far. Double-click to open the best of them.",
            "First pick": "The first player taken."}
        self.classes.on_activate = self.main.open_player
        self.tabs.addTab(self.classes, "Draft Classes")
        # Hall of fame
        self.hof = DataTable(["Inducted", "Player", "Pos", "Seasons", "Awards", "Career"], stretch=5)
        self.hof.on_activate = self.main.open_player
        self.tabs.addTab(self.hof, "Hall of Fame")
        # Franchise
        self.franchise = DataTable(["Year", "Record", "PF", "PA", "Result", "Coach"], stretch=5)
        self.tabs.addTab(self.franchise, "Your Franchise")
        # Rule changes
        self.rules = DataTable(["Year", "Competition Committee decision"], stretch=1, sortable=False)
        self.tabs.addTab(self.rules, "Rule Changes")

    def refresh(self):
        lg = self.lg
        self.set_subtitle(f"{len(lg.history)} completed seasons · league founded "
                          f"{getattr(lg, 'founded', lg.year - len(lg.history))}")
        rows = []
        for h in reversed(lg.history):
            a = h["averages"] or {}
            mvp = h["awards"].get("MVP") or {}
            br = h["best_record"]
            rows.append([h["year"], self._club(h["champion"]), self._club(h.get("runner_up")),
                         self._club(br[0], f"{br[0]} {br[1]}"),
                         self._club(mvp.get("team"), f"{mvp.get('name', '')} ({mvp.get('pos', '')})") if mvp else "",
                         h["era"],
                         cell(f"{a.get('ppg', 0):.1f}", a.get("ppg", 0)),
                         cell(f"{a.get('pass_rate', 0):.1f}", a.get("pass_rate", 0)),
                         cell(f"{a.get('comp_pct', 0):.1f}", a.get("comp_pct", 0)),
                         cell(f"{a.get('ypa', 0):.2f}", a.get("ypa", 0)),
                         cell(f"{a.get('ypc', 0):.2f}", a.get("ypc", 0))])
        self.seasons.set_rows(rows)
        self._draft_classes()
        trows = []
        for h in reversed(lg.history):
            a = h["averages"] or {}
            sch = h.get("schemes") or {}
            top = max(sch, key=sch.get) if sch else ""
            pipe = h.get("pipeline", {})
            trows.append([h["year"], h["era"], cell(f"{a.get('ppg', 0):.1f}", a.get("ppg", 0)),
                          cell(f"{a.get('pass_rate', 0):.1f}", a.get("pass_rate", 0)),
                          cell(f"{a.get('pass_att', 0):.1f}", a.get("pass_att", 0)),
                          cell(f"{a.get('comp_pct', 0):.1f}", a.get("comp_pct", 0)),
                          cell(f"{a.get('ypa', 0):.2f}", a.get("ypa", 0)),
                          cell(f"{a.get('int_rate', 0):.2f}", a.get("int_rate", 0)),
                          cell(f"{a.get('sack_rate', 0):.2f}", a.get("sack_rate", 0)),
                          cell(f"{a.get('rush_att', 0):.1f}", a.get("rush_att", 0)),
                          cell(f"{a.get('ypc', 0):.2f}", a.get("ypc", 0)),
                          cell(f"{a.get('fg_pct', 0):.1f}", a.get("fg_pct", 0)), top,
                          cell(f"{pipe.get('QB', 0):+.1f}", pipe.get("QB", 0)),
                          cell(f"{pipe.get('RB', 0):+.1f}", pipe.get("RB", 0)),
                          cell(f"{pipe.get('WR', 0):+.1f}", pipe.get("WR", 0)),
                          cell(f"{pipe.get('DB', 0):+.1f}", pipe.get("DB", 0))])
        self.trend_table.set_rows(trows)
        self._chart()
        arows = []
        short = {"MVP": 0, "Offensive Player of the Year": 1, "Defensive Player of the Year": 2,
                 "Offensive Rookie of the Year": 3, "Defensive Rookie of the Year": 4,
                 "Coach of the Year": 5, "Comeback Player of the Year": 6,
                 "Special Teams Player of the Year": 7}
        for h in reversed(lg.history):
            row = [h["year"]] + [""] * 8
            for name, i in short.items():
                a = h["awards"].get(name)
                if a:
                    row[i + 1] = self._club(a["team"], a["name"], tip=f"{a['name']} ({a['team']})")
            arows.append(row)
        self.awards.set_rows(arows)
        self._records()
        hrows, hkeys = [], []
        for yr, p in reversed(lg.hall_of_fame):
            tot = records.career_totals(p)
            aw = Counter(a for _, a in p.awards if a != "Champion")
            hrows.append([yr, cell(p.name, icon=face_icon(p)), p.position, len(p.career),
                          ", ".join(f"{n}× {a}" for a, n in aw.most_common(3)),
                          summary_line(tot, p.position)])
            hkeys.append(p.id)
        self.hof.set_rows(hrows, hkeys)
        team = lg.user_team
        if team:
            rh = getattr(lg, "rule_history", [])
            self.rules.set_rows([[y, text[0].upper() + text[1:]] for y, _k, _s, text in reversed(rh)]
                                or [["—", "No rule changes yet. The committee reacts when scoring "
                                           "dries up or players keep getting hurt."]])
            self.franchise.set_rows([[h["year"], f"{h['w']}-{h['l']}" + (f"-{h['t']}" if h['t'] else ""),
                                      h["pf"], h["pa"], h["result"], h["coach"]]
                                     for h in reversed(team.history)])

    def _draft_classes(self):
        lg = self.lg
        draft_classes.ensure(lg)
        rows, keys = [], []
        for year, rec in sorted(lg.draft_classes.items(), reverse=True):
            drafted = rec.get("first") is not None
            best = rec.get("best") or []
            first = rec.get("first")
            rows.append([year, cell(rec["label"], tip=rec["blurb"]),
                         cell(rec["verdict"] or ("Too early to say" if drafted else "Not drafted yet"),
                              tip=rec.get("verdict_text") or None, bold=bool(rec["verdict"]),
                              color=None if rec["verdict"] else T("muted")),
                         ", ".join(n[4:] for n in draft_classes.era_names(lg, year)),
                         rec.get("hits", 0) if best else "", rec.get("stars", 0) if best else "",
                         ", ".join(f"{n} ({pos})" for _i, n, pos, _o in best[:3]),
                         f"{first[1]} ({first[2]})" if first else ""])
            keys.append(best[0][0] if best else first[0] if first else None)
        self.classes.set_rows(rows, keys)

    def _club(self, abbr, text=None, tip=None):
        """A table cell with a club's badge: its name, or any text about it."""
        t = self.lg.teams.get(abbr)
        if t is None:
            return text or ""
        return cell(text or t.full_name, icon=badge_icon(t), tip=tip)

    def _chart(self):
        lg = self.lg
        k1 = self.metric.currentData()
        k2 = self.metric2.currentData()
        series = []
        for key, color in ((k1, accent()), (k2, T("info"))):
            if not key:
                continue
            pts = [(float(y), float(v.get(key, 0))) for y, v in sorted(lg.season_trends.items()) if v]
            label = dict(TREND_KEYS).get(key, key)
            series.append((label, color, pts))
        self.chart.set_series(series)
        if lg.history:
            labels = [h["era"] for h in lg.history]
            runs = []
            for i, h in enumerate(lg.history):
                if runs and runs[-1][0] == h["era"]:
                    runs[-1][2] = h["year"]
                else:
                    runs.append([h["era"], h["year"], h["year"]])
            text = " → ".join(f"{e} ({a}" + (f"–{b})" if b != a else ")") for e, a, b in runs[-8:])
            self.era_note.setText(f"Eras so far: {text}")
        else:
            self.era_note.setText("Complete a season to start tracking how the league evolves.")

    def _fill_rec_cats(self, kind):
        cats = {"season": records.CATEGORIES, "career": records.CATEGORIES,
                "game": records.GAME_CATEGORIES, "team": records.TEAM_GAME_CATEGORIES}[kind]
        if cats is self._rec_cats:
            return
        self._rec_cats = cats
        self.rec_cat.blockSignals(True)
        self.rec_cat.clear()
        for k, label in cats:
            self.rec_cat.addItem(label, k)
        self.rec_cat.blockSignals(False)

    def _rec_kind_changed(self):
        kind = self.rec_kind.currentData()
        if kind:
            self._fill_rec_cats(kind)
        self._records()

    def _records(self):
        lg = self.lg
        kind = self.rec_kind.currentData()
        cat = self.rec_cat.currentData()
        if kind is None or cat is None:
            return

        def fmt(v):
            return f"{v:.1f}" if isinstance(v, float) and v != int(v) else f"{v:g}"
        if kind == "season":
            data = records.season_records(lg, 25).get(cat, [])
            rows = [[i + 1, cell(fmt(v), v, bold=True), n, pos, self._club(team, team), yr]
                    for i, (v, n, pos, team, yr, pid) in enumerate(data)]
            keys = [d[5] for d in data]
        elif kind == "career":
            data = records.career_leaders(lg, 25).get(cat, [])
            rows = [[i + 1, cell(fmt(v), v, bold=True), n, pos, status, f"{yrs} seasons"]
                    for i, (v, n, pos, status, yrs, pid) in enumerate(data)]
            keys = [d[5] for d in data]
        else:
            data = (getattr(lg, "game_records", None) or {}).get(cat, [])
            rows = [[i + 1, cell(fmt(v), v, bold=True), n, pos or "Team",
                     self._club(team, f"{team} vs {opp}" if pos else team),
                     f"{yr} {wk}"] for i, (v, n, pos, team, opp, yr, wk, pid) in enumerate(data)]
            keys = [d[7] for d in data]
        self.rec_table.set_rows(rows, keys)


# ── News ──────────────────────────────────────────────────────────────────────

class NewsScreen(Screen):

    def __init__(self, main):
        super().__init__(main)
        chips, get = filter_chips([("mine", "My Club"), ("all", "Everything"), ("Injury", "Injuries"),
                                   ("Signing", "Signings"), ("Trade", "Trades"), ("Draft", "Draft"),
                                   ("Coaching", "Coaching"), ("Positions", "Positions"), ("Awards", "Awards"),
                                   ("Performance", "Performances"), ("Rivalry", "Rivalries")], self._set_cat, "mine", state_key="news")
        self.cat = get()
        self.outer.addWidget(chips)
        body = QHBoxLayout()
        body.setSpacing(GAP)
        box, lay = panel("News")
        inner = QWidget()
        inner.setObjectName("feed")
        self.feed = QVBoxLayout(inner)
        self.feed.setContentsMargins(0, 0, 4, 0)
        self.feed.setSpacing(0)
        self.scroll = scrolled(inner)
        lay.addWidget(self.scroll, 1)
        body.addWidget(box, 3)
        box, lay = panel("Transactions")
        self.tx = DataTable(["Season", "When", "Transaction"], stretch=2, sortable=False)
        lay.addWidget(self.tx, 1)
        body.addWidget(box, 2)
        self.outer.addLayout(body, 1)
        self.shown = self.PAGE

    PAGE = 60                      # stories at a time, so the page opens at once

    def _set_cat(self, c):
        self.cat = c
        self.shown = self.PAGE
        self.scroll.verticalScrollBar().setValue(0)
        self.refresh()

    def _more(self):
        self.shown += self.PAGE
        self.refresh()

    def refresh(self):
        lg = self.lg
        items = list(reversed(lg.news))
        if self.cat == "mine":
            items = [n for n in items if n[4] == lg.user_abbr or n[2] in ("League", "Championship")]
        elif self.cat != "all":
            items = [n for n in items if n[2] == self.cat
                     or (self.cat == "Signing" and n[2] in ("Signing", "Release", "Contract"))
                     or (self.cat == "Positions" and n[2] in ("Depth Chart", "Position Change"))]
        clear_layout(self.feed)
        for item in items[:self.shown]:
            self.feed.addWidget(story_row(self.main, item))
        if len(items) > self.shown:
            more = QPushButton(f"Show more ({len(items) - self.shown} older)")
            more.setObjectName("ghost")
            more.clicked.connect(lambda _c=False: self._more())
            self.feed.addWidget(more)
        if not items:
            self.feed.addWidget(label("Nothing yet.", "muted"))
        self.feed.addStretch(1)
        self.tx.set_rows([[y, w, cell(t, tip=t)] for y, w, t in reversed(lg.transactions[-600:])])
        self.set_subtitle(f"{len(items)} stories")


# ── Glossary ──────────────────────────────────────────────────────────────────

class GlossaryScreen(Screen):
    subtitle = "What every rating, attribute, trait, stat, table column, setting and play call means."

    def __init__(self, main):
        super().__init__(main)
        from glossary import ATTRIBUTE_DESC, TRAIT_DESC, RATING_DESC
        from ratings import ATTRIBUTES, ATTRIBUTE_GROUPS, POSITION_WEIGHTS
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Search:"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("e.g. vision, coverage, potential")
        self.search.textChanged.connect(lambda _t: self.refresh())
        bar.addWidget(self.search, 1)
        self.outer.addLayout(bar)
        body = QHBoxLayout()
        body.setSpacing(GAP)
        self.topics = DataTable(["Topic", "Entries"], stretch=0, sortable=False)
        self.topics.header_tips = {"Topic": "Click a topic to read it. Searching looks through all of them.",
                                   "Entries": "How many things it explains."}
        self.topics.setFixedWidth(330)
        self.topics.itemSelectionChanged.connect(self.refresh)
        body.addWidget(self.topics)
        self.text = QTextBrowser()
        body.addWidget(self.text, 1)
        self.outer.addLayout(body, 1)
        # Which positions lean on each attribute most
        uses = {}
        for pos, w in POSITION_WEIGHTS.items():
            tot = sum(w.values())
            for a, v in w.items():
                if v / tot >= 0.06:
                    uses.setdefault(a, []).append(pos)
        self.sections = [("Ratings", [(n, d, "") for n, d in RATING_DESC])]
        for g in ATTRIBUTE_GROUPS:
            rows = [(v[0] + f" ({v[1]})", ATTRIBUTE_DESC.get(k, ""), ", ".join(uses.get(k, [])))
                    for k, v in ATTRIBUTES.items() if v[2] == g]
            self.sections.append((g, rows))
        self.sections.append(("Hidden personality traits",
                               [(k.replace("_", " ").title(), d, "") for k, d in TRAIT_DESC.items()]))
        from glossary import STATS_DESC, PLAYBOOK_DESC, GAMEDAY_DESC
        self.sections.append(("Game day: fatigue, rotation and game plans", [(n, d, "") for n, d in GAMEDAY_DESC]))
        from glossary import LINE_DESC, COACHING_DESC, CONTRACT_DESC
        self.sections.append(("Contracts: tags, tenders and options", [(n, d, "") for n, d in CONTRACT_DESC]))
        self.sections.append(("Line play and grades", [(n, d, "") for n, d in LINE_DESC]))
        self.sections.append(("Coaching decisions and quarterback play", [(n, d, "") for n, d in COACHING_DESC]))
        from glossary import front_office_desc
        self.sections.append(("Front offices, plans and owners", [(n, d, "") for n, d in front_office_desc()]))
        self.sections.append(("Advanced stats", [(n, d, "") for n, d in STATS_DESC]))
        self.sections.append(("Playbooks and calls", [(n, d, "") for n, d in PLAYBOOK_DESC]))
        from glossary import column_entries, setting_entries
        self.sections.append(("Table columns (also shown when you hover over a column header)",
                              [(n, d, "") for n, d in column_entries()]))
        self.sections.append(("Settings (also shown when you hover over a setting)",
                              [(n, d, "") for n, d in setting_entries(main.lg)]))

    def refresh(self):
        if not self.topics.rowCount():
            self.topics.blockSignals(True)
            self.topics.set_rows([["Everything", sum(len(rows) for _, rows in self.sections)]]
                                 + [[cell(title.split(" (")[0], tip=title), len(rows)] for title, rows in self.sections],
                                 [""] + [title for title, _ in self.sections])
            self.topics.selectRow(1)
            self.topics.blockSignals(False)
        q = self.search.text().strip().lower()
        topic = "" if q else self.topics.selected_key()
        html = []
        for title, rows in self.sections:
            if topic and title != topic:
                continue
            keep = [r for r in rows if not q or q in r[0].lower() or q in r[1].lower() or q in title.lower()]
            if not keep:
                continue
            html.append(f"<h3 style='color:{accent()}'>{title}</h3>")
            for name, desc, used in keep:
                key = f" <span style='color:{T('muted')}'>· key for {used}</span>" if used else ""
                html.append(f"<p><b>{name}</b>{key}<br>{desc}</p>")
        self.text.setHtml("".join(html) or "<p>No matches.</p>")
