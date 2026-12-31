"""
ui_usage.py — the Usage tab of a player's page: how he is being used this season, play by play (a film-room
view in the spirit of Hudl). Key numbers against his position, the staff's read (underused, misused or
underperforming), game by game with how steady he is, production split by situation, formation, alignment,
route or coverage, and every one of his plays, filtered by the split you click. All the numbers come from
player_usage.py.
"""
from PyQt6.QtWidgets import QGridLayout, QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

import player_usage as pu
from glossary import column_tip
from ui_menu import ShortLabel, label, panel
from ui_theme import GAP, T, accent
from ui_widgets import DataTable, LineChart, StatTile, cell, clear_layout, filter_chips, h_label

VERDICT_TONE = {"Underused": "warn", "Used in the wrong places": "warn", "Underperforming": "bad",
                "Overloaded": "bad", "Being picked on": "bad", "Has a weak spot": "warn", "Quiet": "warn",
                "Held back by the offense": "warn", "Overmatched": "bad", "Productive in his role": "good", "Featured and producing": "good", "Holding up": "good",
                "Disruptive": "good"}
UNIT_WORD = {"pass": "dropbacks", "rush": "carries", "recv": "targets", "cover": "targets", "prush": "wins"}
STAT_GROUP = {"cover": "Coverage"}
FILM_ROWS = 600              # the film room lists at most this many plays (newest last)


def _tip(col, role=None):
    return column_tip(col, STAT_GROUP.get(role))


def _epa_cell(v, n=99, sign=1.0, gap=0.10):
    col = None
    if n >= 8:
        d = sign * v
        col = T("good") if d >= gap else T("bad") if d <= -gap else None
    return cell(f"{v:+.2f}", v, color=col)


class UsageView(QWidget):
    """The Usage tab for one player."""

    def __init__(self, main, p, ovr=None):
        super().__init__()
        self.main, self.p, self.ovr = main, p, ovr      # ovr: his overall as the user sees it
        self.season = pu.plays_for(main.lg, p)
        self.roles = pu.roles_for(p, self.season)
        self.role = self.roles[0] if self.roles else None
        self.dim = "dd"
        self.pick = None                # (dim, label) the film room is filtered by
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        self.lay = QVBoxLayout(page)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(GAP)
        scroll.setWidget(page)
        outer.addWidget(scroll)
        head = QHBoxLayout()
        games = len([g for g in self.season["games"] if g["line"]["gp"]])
        head.addWidget(h_label(f"{main.lg.year} season · {games} game{'s' if games != 1 else ''} on tape", "h3"))
        if len(self.roles) > 1:
            chips, _get = filter_chips([(r, pu.ROLE_NAMES[r]) for r in self.roles], self._set_role, self.role)
            head.addWidget(chips)
        head.addStretch(1)
        head.addWidget(label(f"Compared with every {p.position} in the league this season", "muted"))
        self.lay.addLayout(head)
        self.body = QVBoxLayout()
        self.body.setSpacing(GAP)
        self.lay.addLayout(self.body)
        self.lay.addStretch(1)
        self._build()

    @property
    def lg(self):
        return self.main.lg

    def _peers(self):
        """The players at his position who have a real part in their offense or defense."""
        return [q for t in self.lg.teams.values() for q in t.roster
                if q.position == self.p.position and q.season_stats["gs"] >= 1]

    def _set_role(self, role):
        self.role, self.dim, self.pick = role, "dd", None
        self._build()

    # ── Layout ────────────────────────────────────────────────────────────
    def _build(self):
        clear_layout(self.body)
        role = self.role
        lines = self.season["roles"].get(role, []) if role else []
        if not lines:
            what = "plays" if role is None else UNIT_WORD[role]
            note = ("The usage explorer follows ball carriers, receivers, passers, cover men and pass rushers."
                    if role is None else
                    f"No {what} on tape this season yet. The explorer fills in as he plays: every snap is logged "
                    "with the personnel, formation, where he lined up, his route and the coverage.")
            box, lay = panel("Usage")
            lay.addWidget(label(note, "muted"))
            self.body.addWidget(box)
            return
        self.base = pu.baseline(self.lg, self.p.position, role)
        self.body.addLayout(self._tiles())
        row = QHBoxLayout()
        row.setSpacing(GAP)
        row.addWidget(self._read(), 2)
        row.addWidget(self._games_chart(), 3)
        self.body.addLayout(row)
        self.body.addWidget(self._splits())
        self.body.addWidget(self._game_table())
        self.body.addWidget(self._film())

    def _tiles(self):
        grid = QGridLayout()
        grid.setSpacing(GAP)
        for i, (name, value, sub, tone) in enumerate(pu.key_numbers(self.season, self.role, self.base)):
            t = StatTile(name, value, sub)
            if tone:
                t.sub.setStyleSheet(f"color: {T(tone)};")
            t.setToolTip(TILE_TIPS.get(name) or TILE_TIPS.get(name.split(" / ")[0], ""))
            grid.addWidget(t, 0, i)
        return grid

    def _read(self):
        verdict, lines = pu.staff_read(self.season, self.role, self.base, self.p, self.ovr, self._peers())
        box, lay = panel("Staff read")
        box.setToolTip("Your staff's read of this season's tape: how productive he is a play against players at "
                       "his position, how much the offense goes to him, and whether his plays come where he is at "
                       "his best. An opinion, not a fact.")
        lay.addWidget(label(verdict, "h2", T(VERDICT_TONE.get(verdict, "text"))))
        for text in lines:
            lab = label("• " + text, "sub")
            lab.setWordWrap(True)
            lay.addWidget(lab)
        lay.addStretch(1)
        return box

    def _games_chart(self):
        role = self.role
        rows = [r for r in pu.by_game(self.season, role) if r[0]["line"]["gp"] or r[1]["n"]]
        name = {"pass": "EPA a dropback", "rush": "Scrimmage yards", "recv": "Scrimmage yards",
                "cover": "Yards allowed", "prush": "Pressures + sacks"}[role]
        box, lay = panel(f"Game by game: {name[0].lower() + name[1:] if name != 'EPA a dropback' else name}")
        vals = [pu.production(role, c, g["line"]) for g, c, _s in rows]
        chart = LineChart(height=150)
        if vals:
            mean = sum(vals) / len(vals)
            chart.set_series([(name, accent(), list(enumerate(vals, 1))),
                              ("Season average", T("muted"), [(1, mean), (len(vals), mean)])])
        lay.addWidget(chart, 1)
        lay.addWidget(ShortLabel(self._steadiness(rows, vals), "sub"))
        return box

    def _steadiness(self, rows, vals):
        cons = pu.consistency(vals)
        if cons is None:
            return "Three games are needed to judge how steady he is."
        word, mean, _sd, lo, hi = cons
        fmt = "+.2f" if self.role == "pass" else ".0f"
        touches = [c["n"] for _g, c, _s in rows]
        unit = UNIT_WORD[self.role]
        return (f"{word}: {mean:{fmt}} a game, most games between {lo:{fmt}} and {hi:{fmt}}. "
                f"{unit.capitalize()} a game from {min(touches)} to {max(touches)}.")

    def _splits(self):
        role = self.role
        box, lay = panel("Splits")
        box.setToolTip("His production split one way at a time, with how often his plays fall there (Share) "
                       "against a typical player at his position (Lg Share). Click a row to see those plays below.")
        chips, _get = filter_chips(pu.dimensions_for(role), self._set_dim, self.dim)
        lay.addWidget(chips)
        self.split_table = DataTable(["Split"], stretch=0, sortable=False)
        self.split_table.itemSelectionChanged.connect(self._split_picked)
        lay.addWidget(self.split_table)
        self._fill_splits()
        return box

    def _set_dim(self, dim):
        self.dim, self.pick = dim, None
        self._fill_splits()
        self._fill_film()

    def _fill_splits(self):
        role, table = self.role, self.split_table
        cols = pu.stat_columns(role)
        # Where he lines up also says how often he runs a route from there and gets the ball
        extra = ["Snaps", "Routes", "Tgt/Rt", "Y/Rt"] if (role == "recv" and self.dim == "align") else []
        head = ["Split", "Share", "Lg Share"] + cols + extra + ["Succ%", "EPA/Play", "Lg EPA", "vs Lg"]
        table.set_columns(head)
        table.header_tips = {c: _tip(c, role) for c in head if _tip(c, role)}
        lines = self.season["roles"][role]
        me, b_all = pu.totals(role, lines), self.base["all"]
        spots = {}
        if extra:
            for a in pu.ALIGNMENTS:
                spots[a] = (sum(g["snaps"][a] for g in self.season["games"]),
                            sum(g["snaps"][pu.ROUTE_KEYS[a]] for g in self.season["games"]))
        sign = -1.0 if role == "cover" else 1.0
        groups = pu.splits(role, lines, self.dim, self.base)
        have = {lab for lab, _c, _b in groups}
        for a, (sn, _rt) in spots.items():            # lined up there but never thrown to
            if sn and a not in have:
                groups.append((a, pu.Counter(), self.base["dims"]["align"].get(a)))
        rows, keys = [], []
        for lab, c, b in groups:
            has_b = bool(b and b["n"])
            eff = pu.efficiency(c)
            b_eff = pu.efficiency(b) if has_b else 0.0
            row = [cell(lab, len(rows)), f"{pu.share(c, me):.0f}%", f"{pu.share(b, b_all):.0f}%" if has_b else "—"]
            row += pu.stat_values(role, c)
            if extra:
                sn, rt = spots.get(lab, (0, 0))
                row += [sn, rt, f"{c['n'] / rt * 100:.0f}%" if rt else "—", f"{c['yds'] / rt:.2f}" if rt else "—"]
            if c["n"]:
                row += [f"{pu.success(c):.0f}%", f"{eff:+.2f}", f"{b_eff:+.2f}" if has_b else "—",
                        _epa_cell(eff - b_eff, c["n"], sign) if has_b else "—"]
            else:
                row += ["—", "—", f"{b_eff:+.2f}" if has_b else "—", "—"]
            rows.append(row)
            keys.append(lab)
        table.set_rows(rows, keys)
        table.fit_height()

    def _split_picked(self):
        lab = self.split_table.selected_key()
        self.pick = (self.dim, lab) if lab is not None else None
        self._fill_film()

    def _game_table(self):
        role = self.role
        box, lay = panel("Game log")
        cols = {"recv": ["Snaps", "Routes", "Tgt", "Rec", "Yds", "TD", "aDOT", "RZ Tgt", "3rd Tgt", "Succ%", "EPA"],
                "rush": ["Snaps", "Att", "Yds", "YPC", "TD", "1st", "Stuffed", "10+", "Succ%", "EPA"],
                "pass": ["DB", "Cmp", "Att", "Yds", "TD", "Int", "Sk", "Pressured", "Succ%", "EPA/DB"],
                "cover": ["Snaps", "Tgt", "Cmp", "Yds", "TD", "Int", "EPA"],
                "prush": ["Snaps", "Wins", "Sacks"]}[role]
        head = ["Week", "Opp", "Result"] + cols
        table = DataTable(head, stretch=2, sortable=False)
        table.header_tips = {c: _tip(c, role) for c in head if _tip(c, role)}
        rows = []
        for gi, (g, c, sn) in enumerate(pu.by_game(self.season, role)):
            if not (g["line"]["gp"] or c["n"]):
                continue
            ln = g["line"]
            snaps = ln["def_snaps"] if role in ("cover", "prush") else ln["off_snaps"]
            res = g["result"]
            col = T("good") if res.startswith("W") else T("bad") if res.startswith("L") else T("warn")
            row = [cell(g["wk"], gi), ("vs " if g["home"] else "@ ") + g["opp"], cell(res, color=col, bold=True)]
            mine = [it for it in self.season["roles"][role] if it[0] == gi]
            if role == "recv":
                rz = sum(1 for _i, x in mine if x[pu.YL] >= 80)
                third = sum(1 for _i, x in mine if x[pu.DOWN] >= 3)
                row += [snaps, sn["r"], c["n"], c["cmp"], c["yds"], c["td"],
                        f"{c['air'] / c['thrown']:.1f}" if c["thrown"] else "—", rz, third]
            elif role == "rush":
                row += [snaps, c["n"], c["yds"], f"{c['yds'] / c['n']:.1f}" if c["n"] else "—", c["td"], c["first"],
                        c["stuff"], c["expl"]]
            elif role == "pass":
                row += [c["n"], c["cmp"], c["att"], c["yds"], c["td"], c["int"], c["sk"], c["press"]]
            elif role == "cover":
                row += [snaps, c["n"], c["cmp"], c["yds"], c["td"], c["int"]]
            else:
                row += [snaps, c["n"], f"{c['sk']:g}"]
            if role != "prush":
                row += [f"{pu.success(c):.0f}%" if c["n"] else "—"] if role != "cover" else []
                eff = pu.efficiency(c) if role == "pass" else c["epa"]
                row.append(_epa_cell(eff, 99 if c["n"] else 0, -1.0 if role == "cover" else 1.0,
                                     0.10 if role == "pass" else 2.0) if c["n"] else "—")
            rows.append(row)
        table.set_rows(rows)
        table.fit_height()
        lay.addWidget(table)
        return box

    def _film(self):
        box, lay = panel("Film room")
        box.setToolTip("Every one of his plays this season with how it was set up and what happened. Click a "
                       "row in Splits to see only those plays.")
        top = QHBoxLayout()
        self.film_title = ShortLabel("", "sub")
        top.addWidget(self.film_title, 1)
        self.film_all = QPushButton("Show All Plays")
        self.film_all.clicked.connect(self._film_reset)
        top.addWidget(self.film_all)
        lay.addLayout(top)
        self.film_table = DataTable(["Week", "Opp", "Time", "Situation", "Setup", "Play", "EPA"], stretch=5,
                                    sortable=False)
        self.film_table.header_tips = {
            "Setup": "Personnel, formation, where he lined up, his route (or the run or pass concept), play "
                     "action and the coverage the defense called.",
            "EPA": "Expected points added by the play (see Glossary): how much it changed the offense's "
                   "expected points. For a cover man, a high number is bad for him."}
        lay.addWidget(self.film_table)
        self._fill_film()
        return box

    def _film_reset(self):
        self.pick = None
        self.split_table.clearSelection()
        self._fill_film()

    def _fill_film(self):
        role = self.role
        lines = self.season["roles"][role]
        dim, lab = self.pick or (None, None)
        shown = pu.matching(lines, dim, lab)
        unit = pu.ROLE_UNIT[role]
        if lab is None:
            title = f"All {len(shown)} of his {unit} this season."
        else:
            title = f"{len(shown)} {unit} {pu.where(dim, lab)}." if dim in pu.DIM_BY_KEY else ""
        self.film_title.set_text(title)
        self.film_all.setVisible(lab is not None)
        games = self.season["games"]
        sign = -1.0 if role == "cover" else 1.0
        rows = []
        for gi, ln in shown[-FILM_ROWS:]:
            wk, opp, when, sit, setup, text, epa = pu.film_row(games[gi], ln)
            rows.append([cell(wk, gi), opp, when, sit, setup, cell(text, tip=text), _epa_cell(epa, 99, sign, 0.5)])
        self.film_table.set_rows(rows)
        self.film_table.fit_height(14)


TILE_TIPS = {
    "Targets": "Passes thrown his way this season (for a cover man, at the man he covered).",
    "Target share": "His share of his team's targets in the games he played.",
    "Tgt / route": "Targets per route run: how often the ball comes his way when he goes out on a route.",
    "Yds / route": "Receiving yards per route run: how much he produces for every snap he spends as a receiver.",
    "aDOT": "Average depth of target: how far past the line his targets (or throws) travel. It describes his role "
            "(deep threat or underneath); higher isn't better or worse.",
    "Slot rate": "Share of his snaps lined up in the slot rather than wide, inline or in the backfield.",
    "Red zone": "His plays inside the opponent's 20, and the touchdowns from them.",
    "3rd/4th conv": "Share of his 3rd- and 4th-down plays that gained a first down or a touchdown. For a cover "
                    "man, how often the man he covered converted (lower is better).",
    "EPA": "Expected points added a play. For a cover man it is what he allowed (lower is better).",
    "Carries": "Runs this season.",
    "Run share": "His share of his team's runs in the games he played.",
    "YPC": "Yards per carry.",
    "Success": "Share of his plays with positive EPA.",
    "Stuffed": "Share of his runs stopped at or behind the line (lower is better).",
    "10+ yard runs": "Share of his runs that gained 10 yards or more.",
    "Short yardage": "Runs on 3rd or 4th down with 1-2 yards to go: how many moved the chains.",
    "Dropbacks": "Pass attempts, sacks and scrambles.",
    "Cmp%": "Completion percentage.",
    "Y/A": "Yards per pass attempt.",
    "Pressured": "Share of his dropbacks where the rush got to him (lower is better).",
    "Sack rate": "Sacks per dropback (lower is better).",
    "Cmp% allowed": "Completion percentage on throws at the man he covered (lower is better).",
    "Yds / target": "Yards allowed per throw at the man he covered (lower is better).",
    "TD allowed": "Touchdowns caught by the man he covered.",
    "Deep targets": "Throws 20+ yards downfield at the man he covered.",
    "Pressures + sacks": "Plays where he was the one who got to the quarterback.",
    "Sacks": "Sacks.",
    "On 3rd/4th down": "Pressures and sacks on 3rd and 4th down.",
}
