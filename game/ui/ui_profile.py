"""
ui_profile.py — full pages for one player and one club. They open from any table or from the search
box, and Back returns to where you were. Your own club's pages are the ordinary screens.
"""
from collections import Counter

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                             QScrollArea, QVBoxLayout, QWidget)

import capplan
import college
import coordinators
import crowd
import rivalry
import development as dev
import draft_classes
import free_agency as fa
import front_office as fo
import grades
import homework
import identity
import injuries as inj_mod
import negotiation as nego
import position_fit as fit
import proficiency
import reputation
import scheme_ovr
import skill_scale
import season as season_mod
import tenders
import ui_columns
import ui_hover
import ui_stats
from coach import COACH_RATING_LABELS, COACH_RATINGS
from contracts import asking_salary, market_value
from glossary import RATING_DESC, column_tip, group_label
from ratings import (ATTRIBUTES, ATTRIBUTE_GROUPS, HIDDEN_TRAITS, POSITION_DISPLAY_GROUPS, POSITION_NAMES,
                     POSITION_WEIGHTS, POSITIONS, ovr_tier)
from settings import settings
from stats import merge, passer_rating, punt_avg, summary_line, total_tackles
from ui_card import homework_cells
from ui_dialogs import CapMoveDialog, CompareDialog, KeepDialog, OfferDialog, PositionChangeDialog
from ui_art import Face, badge_icon

NO_FILM = ("No pro film yet: his skills stay hidden until a club signs him, as on the draft board. "
           "The scouting report and his college career say what kind of player he is.")
from ui_menu import ShortLabel, label as text_label, panel
from ui_shell import Band
from ui_theme import GAP, PAGE, T, accent, morale_color, overall_color, team_color
from ui_widgets import (SPEED_COLORS, AttrBar, Card, Chip, DataTable, LineChart, PotentialBar, RadarChart, StatTile,
                        TeamBadge, cell, clear_layout, confirm, h_label, money, ovr_cell, ovr_text, personality, pot_text,
                        speed_word, trait_word)


class DetailPage(QWidget):
    """A page about one player or club: a band with tabs, then the tab that is open. `key` says which one."""

    TABS = []           # [(method name, title)]
    EDGE_TO_EDGE = ()   # tabs made of panels that fill the page

    def __init__(self, main):
        super().__init__()
        self.setObjectName("screen")
        self.main = main
        self.key = None
        self.tab = self.TABS[0][0]
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.band = Band(self.open_tab)
        self.band.tabs.set_tabs(self.TABS)
        lay.addWidget(self.band)
        self.root = QVBoxLayout()
        self.root.setContentsMargins(0, 0, 0, 0)
        self.root.setSpacing(0)
        lay.addLayout(self.root, 1)
        self.body = QVBoxLayout()
        self.foot = QHBoxLayout()
        self.foot.setSpacing(6)
        self.foot.setContentsMargins(PAGE[0], 6, PAGE[2], 6)
        self.root.addLayout(self.body, 1)
        self.root.addLayout(self.foot)
        esc = QShortcut(QKeySequence("Escape"), self)
        esc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        esc.activated.connect(main.go_back)

    @property
    def lg(self):
        return self.main.lg

    @property
    def user(self):
        return self.main.lg.user_team

    def show_for(self, key):
        self.key = key
        self.refresh()

    def find(self):
        """The player or club this page is about, or None if it is gone."""
        raise NotImplementedError

    def fill(self):
        """Draw the band and buttons."""
        raise NotImplementedError

    def refresh(self):
        for lay in (self.band.top, self.body, self.foot):
            clear_layout(lay)
        if self.find() is None:
            self.body.addWidget(h_label("No longer in the league.", "sub"))
            self.body.addStretch(1)
            return
        self.fill()
        self.open_tab(self.tab)

    def open_tab(self, tab):
        self.tab = tab
        self.band.tabs.mark(tab)
        clear_layout(self.body)
        self.body.setContentsMargins(*((0, 0, 0, 0) if tab in self.EDGE_TO_EDGE else PAGE))
        self.body.addWidget(getattr(self, tab)(), 1)


# What a position is judged on, for the season tiles: (label, statistic or function)
TILES = {
    "QB": [("GP", "gp"), ("Yds", "pass_yds"), ("TD", "pass_td"), ("Int", "pass_int"), ("Rate", passer_rating)],
    "RB": [("GP", "gp"), ("Att", "rush_att"), ("Yds", "rush_yds"), ("TD", "rush_td"), ("Rec", "rec")],
    "WR": [("GP", "gp"), ("Tgt", "targets"), ("Rec", "rec"), ("Yds", "rec_yds"), ("TD", "rec_td")],
    "OL": [("GP", "gp"), ("GS", "gs"), ("Off Snaps", "off_snaps"), ("Sacks Allowed", "sacks_allowed"),
           ("Pancakes", "pancakes")],
    "DL": [("GP", "gp"), ("Tkl", total_tackles), ("Sacks", "sacks"), ("TFL", "tfl"), ("QBH", "qb_hits")],
    "DB": [("GP", "gp"), ("Tkl", total_tackles), ("Int", "def_int"), ("PD", "pd"), ("FF", "ff")],
    "K": [("GP", "gp"), ("FGM", "fgm"), ("FGA", "fga"), ("Lng", "fg_long"), ("XPM", "xpm")],
    "P": [("GP", "gp"), ("Punts", "punts"), ("Avg", punt_avg), ("In20", "punts_in20"), ("Lng", "punt_long")],
}
TILES.update({"FB": TILES["RB"], "TE": TILES["WR"], "OT": TILES["OL"], "IOL": TILES["OL"], "DT": TILES["DL"],
              "EDGE": TILES["DL"], "LB": TILES["DL"], "CB": TILES["DB"], "S": TILES["DB"]})


# College stat columns by kind of player: (headers, keys)
COLLEGE_COLUMNS = {
    "pass": (["Cmp", "Att", "Cmp%", "Yds", "TD", "Int", "Rush Yds"],
             ["pass_cmp", "pass_att", "pct", "pass_yds", "pass_td", "pass_int", "rush_yds"]),
    "rush": (["Car", "Rush Yds", "Avg", "Rush TD", "Rec", "Rec Yds"],
             ["rush_att", "rush_yds", "ypc", "rush_td", "rec", "rec_yds"]),
    "rec": (["Tgt", "Rec", "Rec Yds", "Avg", "Rec TD"], ["tgt", "rec", "rec_yds", "ypr", "rec_td"]),
    "line": (["Sacks Allowed"], ["sacks_allowed"]),
    "front": (["Tkl", "TFL", "Sacks", "FF", "Int", "PD"], ["tkl", "tfl", "sacks", "ff", "ints", "pd"]),
    "back": (["Tkl", "Int", "PD", "FF"], ["tkl", "ints", "pd", "ff"]),
    "kick": (["FGM", "FGA", "FG%", "Long"], ["fgm", "fga", "fgpct", "fg_long"]),
    "punt": (["Punts", "Avg"], ["punts", "pavg"]),
}


def college_value(key, st, gp):
    """One college stat as shown (rates worked out from the totals)."""
    def div(a, b, fmt):
        return format(st.get(a, 0) / st[b], fmt) if st.get(b) else "—"
    if not gp:
        return "—"
    if key == "pct":
        return div("pass_cmp", "pass_att", ".1%")
    if key == "ypc":
        return div("rush_yds", "rush_att", ".1f")
    if key == "ypr":
        return div("rec_yds", "rec", ".1f")
    if key == "fgpct":
        return div("fgm", "fga", ".0%")
    if key == "pavg":
        return div("punt_yds", "punts", ".1f")
    v = st.get(key, 0)
    return f"{v:,g}" if isinstance(v, (int, float)) else v


SITUATION_COLORS = {"Specialty": "gold", "Strength": "good", "Solid": None, "Weakness": "bad"}


def situations_card(p):
    """His position's football situations, best first, each as a word read against the rest of his game."""
    from glossary import SITUATION_DESC
    card = Card("Situations")
    card.setToolTip(dict(RATING_DESC)["Situations"])
    for key, name, z, tier, top in proficiency.profile(p):
        line = QHBoxLayout()
        line.setContentsMargins(0, 1, 0, 1)
        line.addWidget(text_label(name, "sub"))
        line.addStretch(1)
        col = SITUATION_COLORS[tier]
        line.addWidget(text_label(tier, "strong", T(col) if col else None))
        w = QWidget()
        w.setLayout(line)
        field = (" On the field he plays a little better (or worse) when it comes up." if
                 proficiency.on_field(p.position, key) else
                 " Shown only: the game already weighs these ratings on those plays.")
        w.setToolTip(f"{name}: {SITUATION_DESC.get(name, '')} Read from "
                     + ", ".join(ATTRIBUTES[a][0].lower() for a in top) + " most of all, against the rest of his game."
                     + field)
        card.add(w)
    card.body.addStretch(1)
    return card


def season_tiles(position, st):
    """[(label, text)]: the six numbers that sum up his season."""
    out = []
    for name, stat in TILES[position]:
        v = st[stat] if isinstance(stat, str) else stat(st)
        out.append((name, f"{v:.1f}" if isinstance(v, float) and v % 1 else f"{v:,.0f}"))
    return out + [("Grade", f"{grades.grade_of(st):.1f}" if st["grade_n"] else "—")]


CLUB_ROSTER_COLUMNS = ["Name", "Pos", "Age", "OVR", "Sch OVR", "POT", "Speed", "Trend", "Archetype", "Salary", "Yrs",
                       "Injury"]


# ── Player ────────────────────────────────────────────────────────────────────

class PlayerPage(DetailPage):
    TABS = [("_overview_tab", "Overview"), ("_attributes_tab", "Attributes"), ("_stats_tab", "Career Stats"), ("_college_tab", "College"),
            ("_log_tab", "Game Log"),
            ("_usage_tab", "Usage"), ("_history_tab", "Development & History"), ("_positions_tab", "Positions")]
    EDGE_TO_EDGE = ("_overview_tab",)

    def __init__(self, main):
        super().__init__(main)
        self.every_attribute = False

    def find(self):
        self.p = self.lg.find_player(self.key)
        return self.p

    @property
    def title(self):
        return self.p.name if self.p is not None else "Player"

    def fill(self):
        self._band()
        self._buttons()

    def _band(self):
        p, lg, user = self.p, self.lg, self.user
        team = lg.teams.get(p.team) if p.team else None
        scouting = user.scouting if user else 10
        band = self.band
        band.set_colors(team.colors if team else None)
        band.top.addWidget(Face(p, team, 78))
        left = QVBoxLayout()
        left.setSpacing(1)
        left.addWidget(h_label(p.name, "bandname"))
        arch = f" · {p.archetype}" if p.archetype and settings["show_archetype"] else ""
        left.addWidget(ShortLabel(f"#{p.jersey} · {POSITION_NAMES[p.position]}{arch} · Age {p.age} · "
                                  f"{p.height_str}, {p.weight} lb", "bandrole"))
        prospect = any(p is x for x in lg.draft_class)
        where = team.full_name if team else "Retired" if p.retired else "Draft prospect" if prospect else "Free agent"
        if p.draft:
            dr = f"Drafted {p.draft['year']} R{p.draft['round']} #{p.draft['pick']} ({p.draft['team']})"
            known = draft_classes.named_after(lg, p.draft["year"])
            dr += f", {known}" if known else ""
        else:
            dr = f"Class of {lg.year + 1}" if prospect else "Undrafted"
        left.addWidget(ShortLabel(f"{where} · {dr} · {p.college} · {p.hometown}", "bandnote"))
        chips = QHBoxLayout()
        chips.setSpacing(5)
        chips.addWidget(Chip(personality(p, homework.seen_traits(lg, user, p))))
        chips.addWidget(Chip(p.development_stage()))
        sp = speed_word(p, user)
        if sp and sp != "Steady":
            col = SPEED_COLORS[sp]
            chips.addWidget(Chip(f"{sp} developer", T(col) if col else None))
        word, _d, way = dev.trend(p, lg.year)
        if way:
            chips.addWidget(Chip(("▲ " if way > 0 else "▼ ") + word, T("good") if way > 0 else T("bad")))
        if p.converted_from:
            chips.addWidget(Chip(fit.conversion_status(p), T("warn")))
        if p.years_to_peak() > 0 and p.dev_profile() != "Normal":
            chips.addWidget(Chip("Raw — hard to project" if p.dev_profile() == "Raw"
                                 else "Polished — easier to project"))
        import injuries as inj_mod
        if p.injury and p.injury.get("play"):
            chips.addWidget(Chip(f"Playing through {p.injury['name'].lower()}", T("warn")))
        elif p.injury:
            q = " — questionable" if p.injury.get("weeks") == 1 and not p.ir else ""
            st = inj_mod.stage(p)
            st = f"{st}: " if st and st != "Questionable" else ""
            chips.addWidget(Chip(f"{st}{p.injury['name']} ({max(0, p.injury['weeks'])} wk){q}",
                                 T("bad")))
        elif p.recovery:
            chips.addWidget(Chip(f"{inj_mod.stage(p)} from {p.recovery['name'].lower()}", T("warn")))
        # A prospect's old injury is only known through the doctors' grade (College tab)
        prone = inj_mod.prone_label(p) if ui_columns.skills_known(p) else ""
        if prone:
            chips.addWidget(Chip(prone, T("warn")))
        import substitutions as sub
        worn = sub.load_label(p.load)
        if worn and not p.injury:
            chips.addWidget(Chip(worn, T("warn")))
        if p.hall_of_fame:
            chips.addWidget(Chip("Hall of Fame", T("gold")))
        for yr, aw in p.awards[-3:]:
            if aw != "Champion":
                chips.addWidget(Chip(f"{yr} {aw}", T("gold")))
        chips.addStretch(1)
        left.addSpacing(3)
        left.addLayout(chips)
        band.top.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(3)
        facts = QHBoxLayout()
        facts.setSpacing(10)
        facts.addStretch(1)
        show = settings["show_ca_number"]
        shown = p.scouted_ovr(scouting) if not p.team or p.team != lg.user_abbr else p.ovr
        band.fact(f"Overall · {p.position}", shown if show else p.tier, overall_color(shown),
                  column_tip("OVR") if p.team == lg.user_abbr else column_tip("OVR est"),
                  under=p.tier if show else "", into=facts)
        clubs = [(team, f"In {team.abbr} {scheme_ovr.scheme_for(team, p.position)}")] if team else []
        if user is not None and user is not team:
            clubs.append((user, f"In your {scheme_ovr.scheme_for(user, p.position)}"))
        for t, name in clubs:
            if not scheme_ovr.scheme_for(t, p.position):
                continue
            v = scheme_ovr.scheme_ovr(p, t, shown)
            d = v - shown
            band.fact(name, v if show else ovr_tier(v), overall_color(v),
                      scheme_ovr.explain(p, t) + " " + column_tip("Sch OVR"),
                      under=(f"{d:+d} fit" if d else "no change") if show else "", into=facts)
        if settings["show_pa_number"]:
            band.fact("Potential", pot_text(p, scouting), overall_color(p.shown_pot(scouting)), column_tip("POT"), under="scouted", into=facts)
        right.addLayout(facts)
        if settings["show_pa_number"] and show:
            bar = PotentialBar(shown, p.shown_pot(scouting))
            bar.setToolTip("Solid: his rating today. Shaded: the highest your scouts think he can reach. "
                           "The marks are a backup (65), an average starter (77), a Pro Bowler (84) and an elite "
                           "player (90).")
            right.addWidget(bar)
        right.addStretch(1)
        band.top.addLayout(right)

    # ── Overview ──────────────────────────────────────────────────────────────

    def _overview_tab(self):
        page = QWidget()
        page.setObjectName("lines")
        grid = QGridLayout(page)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(1)
        # Four groups of skills across the top (the shorter two share a column when there are four)
        columns = self._skill_columns()
        for c, groups in enumerate(columns):
            grid.addWidget(self._skills(groups), 0, c)
        grid.addWidget(self._ratings_history(), 1, 0, 1, 2)
        grid.addWidget(self._this_season(), 1, 2)
        grid.addWidget(self._career(), 2, 0, 1, 3)
        side = QScrollArea()
        side.setWidgetResizable(True)
        side.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side.setWidget(self._facts())
        side.setFixedWidth(max(272, side.widget().minimumSizeHint().width() + 14))    # room for the scroll bar
        grid.addWidget(side, 0, 3, 3, 1)
        for c in range(3):
            grid.setColumnStretch(c, 1)
        grid.setRowStretch(2, 1)
        page.setMinimumHeight(page.sizeHint().height())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        return scroll

    def _skill_columns(self):
        """The position's most important groups of skills in three columns of similar height."""
        columns = [[g] for g in POSITION_DISPLAY_GROUPS[self.p.position][:3]]
        for g in POSITION_DISPLAY_GROUPS[self.p.position][3:4]:
            size = {i: sum(len(self._skill_rows(x)) for x in col) for i, col in enumerate(columns)}
            columns[min(size, key=size.get)].append(g)
        return columns

    def _skill_rows(self, group):
        """[(key, name)] shown on the overview: every skill, but only those a position leans on for Mental."""
        rows = [(k, v[0]) for k, v in ATTRIBUTES.items() if v[2] == group]
        if group == "Mental":
            weights = POSITION_WEIGHTS[self.p.position]
            rows = sorted(rows, key=lambda r: -weights.get(r[0], 0))[:3]
        elif group not in ("Passing", "Physical", POSITION_DISPLAY_GROUPS[self.p.position][0]):
            rows = sorted(rows, key=lambda r: -POSITION_WEIGHTS[self.p.position].get(r[0], 0))[:4]
        return rows[:7]

    def _skills(self, groups):
        from glossary import ATTRIBUTE_DESC
        box, lay = panel()
        lay.setSpacing(0)
        if not ui_columns.skills_known(self.p):
            note = text_label(NO_FILM, "sub")
            note.setWordWrap(True)
            lay.addWidget(note)
            lay.addStretch(1)
            return box
        for i, group in enumerate(groups):
            if i:
                lay.addSpacing(6)
            lay.addWidget(h_label(group, "h3"))
            for key, name in self._skill_rows(group):
                v = self.p.skill(key)
                lay.addWidget(AttrBar(name, v, tip=f"{name} {v} — {ATTRIBUTE_DESC.get(key, '')}"))
        lay.addStretch(1)
        return box

    def _ratings_history(self):
        p = self.p
        box, lay = panel("Ratings history", "Development ›", lambda: self.open_tab("_history_tab"))
        chart = LineChart(height=150)
        past, ahead = self._rating_lines()
        chart.set_series([("OVR", accent(), past)] + ahead)
        lay.addWidget(chart, 1)
        foot = QHBoxLayout()
        foot.addWidget(ShortLabel(self._outlook_text(p).split("\n")[-1], "muted"), 1)
        if ahead:
            key = QLabel("  ".join(f"<span style='color:{col}'>●</span> {name}" for name, col, _ in ahead))
            key.setObjectName("muted")
            foot.addWidget(key)
        lay.addLayout(foot)
        return box

    def _this_season(self):
        p, lg = self.p, self.lg
        live = p.season_stats["gp"] > 0
        st, title = p.season_stats, f"{lg.year} season"
        if not live and p.career:
            year = max(p.career)
            st, title = p.career[year]["stats"], f"{year} season"
        box, lay = panel(title, "Game log ›", lambda: self.open_tab("_log_tab"))
        grid = QGridLayout()
        grid.setSpacing(GAP)
        for i, (name, value) in enumerate(season_tiles(p.position, st)):
            tile = StatTile(name, value)
            tile.sub.hide()
            tile.setToolTip(column_tip(name))
            grid.addWidget(tile, i // 3, i % 3)
        lay.addLayout(grid)
        if p.game_log:
            lay.addSpacing(2)
            for _wk, opp, home, result, line in p.game_log[-3:][::-1]:
                won = T("good") if result.startswith("W") else T("bad") if result.startswith("L") else T("text2")
                row = QHBoxLayout()
                row.setSpacing(6)
                row.addWidget(text_label("▌", color=won))
                row.addWidget(ShortLabel(f"{'vs' if home else 'at'} {opp}: {summary_line(line, p.position)}", "sub"), 1)
                lay.addLayout(row)
        lay.addStretch(1)
        return box

    def _career(self):
        p, lg = self.p, self.lg
        box, lay = panel("Career", "All stats ›", lambda: self.open_tab("_stats_tab"), margins=(0, 9, 0, 4))
        lay.itemAt(0).layout().setContentsMargins(12, 0, 12, 0)
        seasons = sorted(p.career.items(), reverse=True)
        if lg.phase in ("regular", "playoffs") and p.season_stats["gp"]:
            seasons.insert(0, (lg.year, {"team": p.team or "FA", "stats": p.season_stats}))
        if not seasons:
            note = h_label("No regular-season games played yet.", "muted")
            note.setContentsMargins(12, 0, 0, 0)
            lay.addWidget(note)
            lay.addStretch(1)
            return box
        group = ui_stats.POSITION_GROUPS[p.position][0]
        cols = ui_stats.columns(group)
        table = DataTable(["Year", "Team", "GP", "GS"] + cols
                          + ["Grade", "OVR"], stretch=1, sortable=False)
        table.header_tips = {c: column_tip(c, group) for c in cols if column_tip(c, group)}
        from ratings import ovr_from_ca
        rows = []
        for year, s in seasons:
            t, st = lg.teams.get(s["team"]), s["stats"]
            then = p.ca_history.get(year)
            now = year == lg.year
            ovr = (p.ovr if p.team == lg.user_abbr else self._seen_ovr()) if now else \
                ovr_from_ca(then, p.position) if then else None
            rows.append([year, cell(t.full_name if t else s["team"], icon=badge_icon(t) if t else None),
                         st["gp"], st["gs"]] + ui_stats.values(group, st)
                        + [f"{grades.grade_of(st):.1f}" if st["grade_n"] else "—", ovr_cell(ovr) if ovr else "—"])
        table.set_rows(rows)
        table.setMinimumHeight(min(len(rows), 4) * 28 + 32)
        lay.addWidget(table, 1)
        return box

    def _facts(self):
        """The column on the right: his shape, contract and standing at the club."""
        p, lg = self.p, self.lg
        box, lay = panel("Profile", margins=(12, 9, 12, 9))
        known = ui_columns.skills_known(p)
        if known:
            lay.addWidget(RadarChart(self._spokes()))
        rows = []
        if p.contract:
            rows += [("Salary", f"{money(p.salary)} · {p.contract_years} yr", column_tip("Salary")),
                     ("Contract ends", str(capplan.first_season(lg) + max(0, p.contract_years - 1)), "")]
            if p.contract.get("guar_left"):
                rows.append(("Guaranteed left", money(p.contract["guar_left"]), "Owed to him even if you release him."))
            if nego.bonus_left(p.contract):
                rows.append(("Bonus left", money(nego.bonus_left(p.contract)),
                             "Signing bonus still to be charged. It stays on his club's cap as dead money if it releases or trades him."))
        elif not p.retired:
            rows.append(("Asking", money(asking_salary(p, lg.salary_cap)), column_tip("Asking")))
        rows += [("Market value", money(market_value(p, lg.salary_cap)), column_tip("Market Value")),
                 ("Morale", f"{p.morale}", column_tip("Morale")),
                 ("Reputation", f"{p.reputation} · {reputation.label(p.reputation)}", column_tip("Rep")),
                 ("Durability", str(p.attrs["injury_resistance"]) if known else "—",
                  "How well he resists injuries." if known else NO_FILM),
                 ("Condition", inj_mod.conditioning_label(inj_mod.conditioning(p)) if known else "—",
                  "How fit he is to play now." if known else NO_FILM)]
        if p.team and not p.retired:
            yrs = reputation.tenure(p)
            fav = reputation.fan_favourite(p)
            rows.append(("With the club", f"{yrs} season{'s' if yrs != 1 else ''}" + (" · fan favourite" if fav else ""),
                         dict(RATING_DESC)["Fan standing"] + f" His standing with these fans: {reputation.fan_standing(p)}/100."))
            club = lg.teams.get(p.team)
            if club is not None:
                import locker_room as lr
                rows.append(("In the room", lr.role(club, p), dict(RATING_DESC)["Room roles"]))
        role, rv = p.best_role
        rows.append(("Best role", f"{role} {rv}" if known else role, dict(RATING_DESC)["Role ratings"]))
        if ui_columns.skills_known(p):
            good, bad = proficiency.highlights(p)
            if good:
                rows.append(("Best at", good[0][1], "\n".join(r[1] for r in good) + "\n\n"
                             + dict(RATING_DESC)["Situations"]))
            if bad:
                rows.append(("Weakest at", bad[0][1], "\n".join(r[1] for r in bad) + "\n\n"
                             + dict(RATING_DESC)["Situations"]))
        best = sorted(((p.ovr_at(pos), pos) for pos in POSITIONS if pos not in ("K", "P")
                       or pos == p.position), reverse=True)[:3]
        rows.append(("Also plays", ", ".join(f"{pos} {v}" for v, pos in best if pos != p.position), ""))
        honour = p.college_honour if college.season_done(lg, p) else None
        if p.awards or honour:
            lines = ([f"College: {honour}"] if honour else []) + [f"{y} {a}" for y, a in p.awards[-12:]]
            rows.append(("Honours", str(len(p.awards)) if p.awards else honour, "\n".join(lines)))
        colors = {"Morale": morale_color(p.morale)}
        for name, value, tip in rows:
            line = QHBoxLayout()
            line.addWidget(text_label(name, "sub"))
            line.addStretch(1)
            line.addWidget(text_label(value, "strong", colors.get(name)))
            w = QWidget()
            line.setContentsMargins(0, 1, 0, 1)
            w.setLayout(line)
            w.setToolTip(tip)
            lay.addWidget(w)
        lay.addStretch(1)
        return box

    def _spokes(self):
        """Up to six averages for the radar: his position's skills, then speed, power, durability and mind."""
        a = skill_scale.skills(self.p)

        def mean(keys):
            return sum(a[k] for k in keys) / len(keys)
        short = {"Ball Carrying": "Carrying", "Run Defense": "Run D", "Pass Rush": "Rush"}
        groups = [g for g in POSITION_DISPLAY_GROUPS[self.p.position] if g not in ("Physical", "Mental")]
        spokes = [(short.get(g, g), mean([k for k, v in ATTRIBUTES.items() if v[2] == g])) for g in groups[:2]]
        spokes += [("Speed", mean(("speed", "acceleration", "agility"))), ("Power", a["strength"]),
                   ("Durability", mean(("stamina", "injury_resistance"))),
                   ("Mental", mean([k for k, _ in self._skill_rows("Mental")]))]
        return spokes

    def _seen_ovr(self):
        user = self.user
        return self.p.scouted_ovr(user.scouting if user else 10)

    def _rating_lines(self):
        """(rating by season so far, the staff's two projections for a player who can still grow)."""
        from ratings import ovr_from_ca
        p, lg = self.p, self.lg
        past = sorted((float(y), float(ovr_from_ca(v, p.position))) for y, v in p.ca_history.items())
        if not past or past[-1][0] != lg.year:
            past.append((float(lg.year), float(ovr_from_ca(self._seen_ca(p), p.position))))
        ahead = []
        if p.years_to_peak() > 0 and settings["show_pa_number"] and not p.retired:
            sc = self.user.scouting if self.user else 10
            lo, hi = p.scouted_pa_range(sc)
            rate = fo.seen_rate(self.user, p)
            for name, pa, r, col in (("If it goes well", hi, max(1.25, rate * 1.25), T("good")),
                                     ("If it doesn't", lo, rate * 0.6, T("warn"))):
                ahead.append((name, col, [(float(lg.year + a - p.age), float(ovr_from_ca(v, p.position)))
                                          for a, v in dev.projection_path(p, pa, r, self._seen_ca(p))]))
        return past, ahead

    def _buttons(self):
        p, lg, row = self.p, self.lg, self.foot
        if not p.retired:
            on = p.id in (getattr(lg, "shortlist", None) or [])
            self.short_btn = QPushButton("★ On Shortlist" if on else "☆ Add to Shortlist")

            def toggle():
                now = season_mod.toggle_shortlist(lg, p.id)
                self.short_btn.setText("★ On Shortlist" if now else "☆ Add to Shortlist")
            self.short_btn.clicked.connect(toggle)
            row.addWidget(self.short_btn)
            cmp_btn = QPushButton("Compare…")
            cmp_btn.clicked.connect(lambda: CompareDialog(self.main, p).exec())
            row.addWidget(cmp_btn)
        row.addStretch(1)
        if p.team == lg.user_abbr and not p.retired:
            if tenders.options(lg, self.user, p):
                b = QPushButton("Tag or Tender…")
                b.clicked.connect(self._keep)
                row.addWidget(b)
            if p.contract and (p.contract_years <= 1 or p.id in lg.expiring or p.holdout):
                b = QPushButton("Extend Contract…")
                b.clicked.connect(self._extend)
                row.addWidget(b)
            b = QPushButton("Change Position…")
            b.setToolTip("Move him to a new position for good. He keeps learning it, and his contract "
                         "value follows it.")
            b.clicked.connect(lambda: self._change_position())
            row.addWidget(b)
            b = QPushButton("Restructure or Release…")
            b.setObjectName("danger")
            b.clicked.connect(self._release)
            row.addWidget(b)
        elif lg.phase == "regular" and lg.user_abbr and (p.waived or p.ps):
            b = QPushButton("On Waivers…" if p.waived else "Sign off Practice Squad…")
            b.setObjectName("primary")
            b.clicked.connect(self._wire)
            row.addWidget(b)
        elif (p.team is None and not p.retired and not p.waived and p in lg.free_agents) or tenders.open_to_offers(lg, p):
            b = QPushButton("Offer Sheet…" if p.team else "Offer Contract…")
            b.setObjectName("primary")
            b.clicked.connect(self._offer)
            row.addWidget(b)
        if p.team and p.team != lg.user_abbr and lg.user_abbr:
            b = QPushButton("Trade For…")
            b.clicked.connect(self._trade)
            row.addWidget(b)

    def _attributes_tab(self):
        p = self.p
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)
        show_all = QCheckBox("Show every attribute")
        outer.addWidget(show_all)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setSpacing(GAP)
        grid.setContentsMargins(0, 0, 0, 0)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        def fill(all_groups):
            clear_layout(grid)
            groups = list(POSITION_DISPLAY_GROUPS[p.position])
            if all_groups:
                groups += [g for g in ATTRIBUTE_GROUPS if g not in groups]
            cols = 3
            known = ui_columns.skills_known(p)
            if not known:
                card = Card("Skills")
                note = text_label(NO_FILM, "sub")
                note.setWordWrap(True)
                card.add(note)
                card.body.addStretch(1)
                grid.addWidget(card, 0, 0)
                groups = ["_no_film"]
            for i, g in enumerate(groups if known else []):
                card = Card(g)
                for key, (label, abbr, group) in ATTRIBUTES.items():
                    if group == g:
                        from glossary import ATTRIBUTE_DESC
                        card.add(AttrBar(label, p.skill(key),
                                         tip=f"{label} ({abbr}) {p.skill(key)} — {ATTRIBUTE_DESC.get(key, '')}"))
                card.body.addStretch(1)
                grid.addWidget(card, i // cols, i % cols)
            # Role ratings
            card = Card("Role Ratings")
            for role, rv in (p.roles if known else []):
                desc = ""
                from player import ARCHETYPES
                spec = ARCHETYPES.get(p.position, {}).get(role)
                if spec:
                    desc = spec[2]
                card.add(AttrBar(role + ("  ◆" if role == p.archetype else ""), rv, tip=desc))
            card.body.addStretch(1)
            n0 = len(groups)
            grid.addWidget(card, n0 // cols, n0 % cols)
            groups = groups + ["_roles"]
            # Situations: what kind of player he is, read from these ratings (proficiency.py)
            if ui_columns.skills_known(p) and proficiency.SITUATIONS.get(p.position):
                card = situations_card(p)
                n1 = len(groups)
                grid.addWidget(card, n1 // cols, n1 % cols)
                groups = groups + ["_situations"]
            # Personality
            card = Card("Personality")
            seen = homework.seen_traits(self.lg, self.lg.user_team, p)
            for trait, desc in HIDDEN_TRAITS.items():
                v = int(seen.get(trait, 50))
                label = trait.replace("_", " ").title()
                if settings["show_hidden_stats"]:
                    card.add(AttrBar(label, v, tip=desc))
                else:
                    lbl = QLabel(f"{label}: <b>{trait_word(v)}</b>")
                    lbl.setToolTip(desc)
                    card.add(lbl)
            card.body.addStretch(1)
            n = len(groups)
            grid.addWidget(card, n // cols, n % cols)

        show_all.setChecked(self.every_attribute)
        show_all.toggled.connect(lambda on: (setattr(self, "every_attribute", on), fill(on)))
        fill(self.every_attribute)
        return w

    def _stats_tab(self):
        p = self.p
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        groups = ui_stats.groups_for(p)
        seasons = sorted(p.career.items())
        current = None
        if self.lg.phase in ("regular", "playoffs") and p.season_stats["gp"]:
            current = (self.lg.year, {"team": p.team or "FA", "stats": p.season_stats})
        rows_src = seasons + ([current] if current else [])
        if not groups:
            groups = []
        # Stat groups side by side: shared labels get the group's prefix ("Rec Yds"), and a column
        # another group already shows (the advanced tables repeat Att, Yds, Tgt...) is shown once
        cols = ["Year", "Team", "GP", "GS"]
        keep, tips = [], {}
        for g in groups:
            idx = []
            for i, c in enumerate(ui_stats.columns(g)):
                label = group_label(g, c)
                if label in cols:
                    continue
                cols.append(label)
                idx.append(i)
                tip = column_tip(c, g)
                if tip:
                    tips[label] = tip
            keep.append(idx)
        table = DataTable(cols, stretch=None)
        table.header_tips = tips

        def stat_row(st):
            out = []
            for g, idx in zip(groups, keep):
                vals = ui_stats.values(g, st)
                out += [vals[i] for i in idx]
            return out
        rows = []
        total = Counter()
        for yr, s in rows_src:
            st = s["stats"]
            total = merge(total, st)
            rows.append([cell(yr, yr), s["team"], st["gp"], st["gs"]] + stat_row(st))
        if rows:
            rows.append([cell("Career", 99999, bold=True), "", total["gp"], total["gs"]] + stat_row(total))
        table.set_rows(rows)
        lay.addWidget(table, 1)
        po = Counter()
        for _, s in seasons:
            merge(po, s.get("playoffs", Counter()))
        if self.lg.phase == "playoffs":
            merge(po, p.playoff_stats)
        if po["gp"]:
            lbl = QLabel(f"Playoff career: {po['gp']} games — {summary_line(po, p.position)}")
            lbl.setObjectName("sub")
            lay.addWidget(lbl)
        if not rows:
            lbl = QLabel("No regular-season games played yet.")
            lbl.setObjectName("muted")
            lay.addWidget(lbl)
        return w

    def _college_tab(self):
        """Where he played, season by season, and what the numbers say once you know the context."""
        p, lg, user = self.p, self.lg, self.user
        rows = college.shown_seasons(lg, p)
        w = QWidget()
        w.setObjectName("lines")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(1)
        box, blay = panel(f"College career · {p.college} ({college.conference(p.college)})")
        cols, keys = COLLEGE_COLUMNS[college.GROUP[p.position]]
        table = DataTable(["Year", "School", "Conf", "Record", "Finish", "SOS", "Role", "GP", "GS"] + cols,
                          stretch=4, sortable=False)
        table.header_tips = {"Conf": "His school's conference that season.", "Record": "His team's record.",
                             "Role": "Starter, Rotation (shared the job), Backup, or Redshirt (practised, played "
                                     "four games at most and kept a year of eligibility)."}

        def stat_cells(st, gp):
            return [college_value(k, st, gp) for k in keys]
        out = []
        for r in rows:
            school = r["c"] + (f" (from {r['from']})" if r.get("from") else "")
            fin = "Season under way" if r.get("live") else (r["post"] or "—")
            rank = f" · #{r['rank']}" if r["rank"] else ""
            out.append([r["y"], school, r["conf"], college.record(r) + rank, fin, r["sos"], r["role"], r["gp"],
                        r["gs"]] + stat_cells(r["st"], r["gp"]))
        if rows:
            tot = college.totals(rows)
            out.append([cell("Career", bold=True), "", "", "", "", "", "", tot["gp"], tot["gs"]]
                       + stat_cells(tot, tot["gp"]))
        table.set_rows(out)
        table.setFixedHeight(min(len(out), 8) * 28 + 36)
        blay.addWidget(table)
        lay.addWidget(box)
        bottom = QHBoxLayout()
        bottom.setSpacing(1)
        read, rlay = panel("Your scouts' read")
        facts = []
        done = college.season_done(lg, p)
        word = college.production_word(p) if done else None
        if word:
            facts.append(("Production", f"{word}, against every {p.position} in his class", column_tip("Production")))
        prospect = any(p is x for x in lg.draft_class)
        if prospect and done and user is not None:
            import staff as staff_mod
            ctx, _d = college.context_read(lg, user, p, staff_mod.estimate(lg, user, p)[0])
            if ctx:
                facts.append(("In context", ctx, column_tip("In Context")))
        elif not prospect:
            facts.append(("Since then", "His pro career says more than his college numbers now", ""))
        if not done:
            facts.append(("This season", "Under way: the read comes when his college season ends", ""))
        missed = college.games_missed(p)
        cc = p.college_career or {}
        hurt = "; ".join(f"{n} ({y}, {g} games)" for y, n, g in cc.get("injuries", []))
        facts.append(("Games missed", f"{missed}" + (f": {hurt}" if hurt else ""), "Games he missed with injuries in college."))
        if p.college_honour and done:
            facts.append(("Honour", p.college_honour, ""))
        if p.college_trouble:
            facts.append(("Trouble", p.college_trouble[2], column_tip("Character")))
        if prospect and user is not None:
            c = homework_cells(lg, user, p)
            facts.append(("Character", f"{homework.read(lg, user, p)[1]}. {homework.read_text(lg, user, p)}", column_tip("Character")))
            if homework.exam_done(lg):
                facts.append(("Medical", homework.medical_text(lg, user, p), column_tip("Medical")))
            facts.append(("Your scouts", f"{c['scouts']['text']}. {c['scouts']['tip'] or ''}", column_tip("Scouts")))
        elif p.draft_report:
            facts.append((f"On draft day {p.draft_report['year']}", homework.report_text(p.draft_report), "What your staff believed when you drafted him."))
        grid = QGridLayout()
        grid.setHorizontalSpacing(GAP * 2)
        grid.setColumnStretch(1, 1)
        for i, (name, value, tip) in enumerate(facts):
            k, v = text_label(name, "sub"), text_label(value, "strong")
            v.setWordWrap(True)
            k.setToolTip(tip)
            v.setToolTip(tip)
            grid.addWidget(k, i, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(v, i, 1)
        rlay.addLayout(grid)
        rlay.addStretch(1)
        bottom.addWidget(read, 1)
        ctxbox, clay = panel("Around his numbers")
        notes = college.notes(lg, p)
        for n in notes or ["Nothing unusual about where or how he played."]:
            lbl = text_label("• " + n)
            lbl.setWordWrap(True)
            clay.addWidget(lbl)
        clay.addStretch(1)
        bottom.addWidget(ctxbox, 1)
        lay.addLayout(bottom, 1)
        return w

    def _log_tab(self):
        p = self.p
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        table = DataTable(["Week", "Opp", "Result", "Line"], stretch=3, sortable=False)
        rows = []
        for wk, opp, home, result, line in p.game_log:
            col = T("good") if result.startswith("W") else T("bad") if result.startswith("L") else T("warn")
            rows.append([wk, ("vs " if home else "@ ") + opp, cell(result, color=col, bold=True),
                         summary_line(line, p.position)])
        table.set_rows(rows)
        lay.addWidget(table)
        return w

    def _usage_tab(self):
        from ui_usage import UsageView
        ovr = self.p.ovr if self.p.team == self.lg.user_abbr else self._seen_ovr()
        return UsageView(self.main, self.p, ovr)

    def _seen_ca(self, p):
        """His ability as your club sees it (only an estimate for prospects)."""
        if p.team and p.team == self.lg.user_abbr:
            return p.ca
        return p.scouted_ca(self.lg.user_team.scouting if self.lg.user_team else 10)

    def _outlook_text(self, p):
        """One or two plain sentences: stage, speed, trend and the peak the staff expect."""
        lg, user = self.lg, self.lg.user_team
        if p.retired:
            return "Retired."
        word, d, _ = dev.trend(p, lg.year)
        out = p.development_stage()
        if p.years_to_peak() > 0:
            peak = p.age + p.years_to_peak()
            out += f" · {speed_word(p, user).lower()} development · peaks around {round(peak)}"
        out += f" · trend: {word.lower()}" + (f" ({d:+.1f} OVR a year)" if word != "New" else "")
        if p.years_to_peak() > 0 and settings["show_pa_number"] and settings["show_ca_number"]:
            from ratings import ovr_from_ca
            sc = user.scouting if user else 10
            v = ovr_from_ca(dev.projected_peak(p, pa=sum(p.scouted_pa_range(sc)) / 2.0,
                                               rate=fo.seen_rate(user, p), ca=self._seen_ca(p)), p.position)
            out += f"\nOn his current course your staff expect him to peak near {v}."
        return out

    def _history_tab(self):
        p = self.p
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        left = Card("Ability over time")
        chart = LineChart(height=240)
        past, ahead = self._rating_lines()
        series = [("OVR", accent(), past)] + ahead
        left.body.addWidget(QLabel(self._outlook_text(p)))
        if ahead:                    # where your scouts and staff see him going
            key = QLabel(f"<span style='color:{accent()}'>● so far</span> &nbsp; "
                         f"<span style='color:{T('good')}'>● if it goes well</span> &nbsp; "
                         f"<span style='color:{T('warn')}'>● if it doesn't</span>")
            key.setTextFormat(Qt.TextFormat.RichText)
            left.add(key)
        chart.set_series(series)
        left.body.addWidget(chart, 1)
        # Training focus (your players only)
        if p.team == self.lg.user_abbr:
            row = QHBoxLayout()
            row.addWidget(QLabel("Training focus:"))
            focus = QComboBox()
            groups = ["Balanced"] + list(POSITION_DISPLAY_GROUPS[p.position])
            for g in ("Physical", "Mental"):
                if g not in groups:
                    groups.append(g)
            for g in groups:
                focus.addItem(g, None if g == "Balanced" else g)
            cur = getattr(p, "training_focus", None)
            idx = focus.findData(cur) if cur else 0
            focus.setCurrentIndex(max(0, idx))
            focus.setToolTip("Growth goes mostly into this group of attributes; in decline it fades slower.")

            def set_focus(_i, cb=focus, player=p):
                player.training_focus = cb.currentData()
            focus.currentIndexChanged.connect(set_focus)
            row.addWidget(focus, 1)
            left.body.addLayout(row)
        lay.addWidget(left, 3)
        mid = Card("Staff Development Report")
        reps = getattr(p, "dev_reports", None) or []
        ms = getattr(p, "midseason_change", None)
        if ms and ms[0] == self.lg.year and ms[1]:
            mid.add(QLabel(f"<b>{self.lg.year} mid-season:</b> "
                           f"{'stepped forward' if ms[1] > 0 else 'regressed'} ({ms[1]:+d} ability)"))
        if not reps:
            mid.add(QLabel("No offseason report yet."))
        for r in reversed(reps[-3:]):
            head = QLabel(f"<b>{r['year']} offseason: {r['ovr_change']:+d} OVR</b>"
                          + (f"  ·  {r['note']}" if r.get("note") else ""))
            head.setTextFormat(Qt.TextFormat.RichText)
            mid.add(head)
            q = QLabel(f"<i>“{r['text']}”</i> — {r['coach']}")
            q.setTextFormat(Qt.TextFormat.RichText)
            q.setWordWrap(True)
            mid.add(q)
            if r.get("pot") and settings["show_pa_number"]:
                a, b = (max(x) for x in r["pot"])
                if a != b:
                    up = b - a
                    pl = QLabel(f"Scouted potential: {a} → {b}")
                    pl.setStyleSheet(f"color: {T('good') if up > 0 else T('bad') if up < 0 else T('muted')};")
                    mid.add(pl)
            for label, v in r["factors"]:
                word = ("big boost" if v >= 2.5 else "helped" if v >= 0.8 else "slight lift" if v > 0
                        else "big drag" if v <= -2.5 else "held him back" if v <= -0.8 else "slight drag")
                fl = QLabel(f"{'▲' if v > 0 else '▼'} {label}: {word} (about {v:+.0f})")
                fl.setStyleSheet(f"color: {T('good') if v > 0 else T('bad')};")
                mid.add(fl)
            acc = r.get("accuracy", 10)
            note = QLabel("Your staff's read is " + ("sharp." if acc >= 15 else "reasonable." if acc >= 10
                                                       else "rough — take it with a grain of salt."))
            note.setObjectName("muted")
            mid.add(note)
        mid.body.addStretch(1)
        lay.addWidget(mid, 3)
        right = QVBoxLayout()
        aw = Card("Awards & Honours")
        if p.awards:
            for yr, a in sorted(p.awards, reverse=True)[:14]:
                aw.add(QLabel(f"{yr}  ·  {a}"))
        if getattr(p, "potw", 0):
            aw.add(QLabel(f"Player of the Week  ×{p.potw}"))
        if not p.awards and not getattr(p, "potw", 0):
            aw.add(QLabel("None yet."))
        aw.body.addStretch(1)
        right.addWidget(aw)
        inj = Card("Injury History")
        inj.add(QLabel(f"Conditioning: {inj_mod.conditioning_label(inj_mod.conditioning(p))}"))
        if p.recovery and p.recovery.get("pen"):
            names = ", ".join(a.replace("_", " ") for a in p.recovery["pen"])
            inj.add(QLabel(f"Still coming back: {names} "
                           f"({p.recovery['left']} game{'s' if p.recovery['left'] != 1 else ''} to go)"))
        if p.injury_history:
            for yr, nm, wk in p.injury_history[-10:][::-1]:
                tier = inj_mod.TIER_LABEL.get(inj_mod.tier_of(nm, wk), "")
                inj.add(QLabel(f"{yr}  ·  {nm}  ({wk} wk, {tier.lower()})"))
        else:
            inj.add(QLabel("Clean bill of health."))
        for yr, nm, ch in (getattr(p, "lasting", None) or [])[-3:]:
            lost = ", ".join(f"{a.replace('_', ' ')} {v}" for a, v in ch)
            inj.add(QLabel(f"Lasting damage ({yr} {nm.lower() if nm else 'injury'}): {lost}"))
        inj.body.addStretch(1)
        right.addWidget(inj)
        lay.addLayout(right, 2)
        return w

    def _positions_tab(self):
        """The staff's view of him at other positions, his position history and second-position training."""
        p = self.p
        lg = self.lg
        mine = p.team == lg.user_abbr and not p.retired
        staff_team = self.user
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        rep = Card("Staff Position Report" if mine else "Your Staff's View")
        rows = fit.staff_report(p, staff_team, lg.year, n=6)
        table = DataTable(["Position", "Today", "Once Learned", "Potential", "Knows It", "Weeks", "Size",
                           "Staff View"], stretch=7, sortable=False)
        table.header_tips = {
            "Today": "The staff's estimate of his rating there now (Slot OVR): his attributes on that "
                     "position's formula, less the familiarity and size penalties.",
            "Once Learned": "His rating there once he knows the position and has been conditioned to its build.",
            "Potential": "What he could become there (Slot POT).",
            "Knows It": "Familiarity: how well he knows the position, 0-100.",
            "Weeks": "About how many weeks of practice it would take him to learn it.",
            "Size": "Whether he is light or heavy for the position (see Size fit).",
            "Staff View": "Your position coaches' verdict, from Natural fit down to Not suited. "
                          "Better coaches judge it more accurately."}
        trs = []
        for r in rows:
            weeks = "—" if r["familiarity"] >= 90 else str(r["weeks"])
            trs.append([cell(f"{r['slot']} · {POSITION_NAMES[r['slot']]}"), ovr_cell(r["now"]),
                        ovr_cell(r["learned"]), ovr_cell(r["pot"]),
                        cell(f"{r['label']} {r['familiarity']:.0f}", r["familiarity"]),
                        cell(weeks, r["weeks"]), cell(r["size"] or "Fine", tip=r["size"] or None),
                        cell(r["verdict"])])
        table.set_rows(trs, [r["slot"] for r in rows])
        if mine:
            table.on_activate = lambda slot: self._change_position(slot)
        rep.add(table, 1)
        acc = min((r["accuracy"] for r in rows), default=10)
        read = "sharp." if acc >= 15 else "reasonable." if acc >= 10 else "rough — take it with a grain of salt."
        note = QLabel("Their best guesses at the positions he could play, with what carries over from his own. "
                      + ("Double-click a position to move him there. " if mine else "")
                      + "Your position coaches' read is " + read)
        note.setObjectName("muted")
        note.setWordWrap(True)
        rep.add(note)
        lay.addWidget(rep, 3)

        side = Card("Position")
        side.add(QLabel(f"Listed at <b>{POSITION_NAMES[p.position]}</b>: {ovr_text(p.ovr)}"))
        if p.converted_from:
            st = QLabel(fit.conversion_status(p))
            st.setWordWrap(True)
            st.setStyleSheet(f"color: {T('warn')};")
            side.add(st)
            lab = QLabel("He is still being judged with a penalty at his new position until he has learned "
                         "it (and is the right size for it). His old position stays familiar.")
            lab.setObjectName("muted")
            lab.setWordWrap(True)
            side.add(lab)
        for yr, old, new in (p.position_history or [])[-6:][::-1]:
            side.add(QLabel(f"{yr or '—'}  ·  moved from {old} to {new}"))
        if mine:
            side.body.addSpacing(6)
            side.add(QLabel("Second position in practice:"))
            combo = QComboBox()
            combo.addItem("None", None)
            for s in POSITIONS:
                if s != p.position:
                    combo.addItem(f"{s} · {POSITION_NAMES[s]}", s)
            combo.setCurrentIndex(max(0, combo.findData(p.train_pos)) if p.train_pos else 0)
            combo.setToolTip("He takes extra reps at this position in practice, so he learns it even when he is "
                             "not on its depth chart, and part of his offseason growth goes into its skills. "
                             "It costs him a little development at his own position.")

            def set_train(_i, cb=combo, player=p):
                player.train_pos = cb.currentData()
            combo.currentIndexChanged.connect(set_train)
            self.train_combo = combo
            side.add(combo)
            if p.train_pos:
                f = fit.familiarity(p, p.train_pos)
                side.add(QLabel(f"Knows {p.train_pos}: {fit.familiarity_label(f)} {f:.0f}/100"))
            b = QPushButton("Change Position…")
            b.clicked.connect(lambda: self._change_position())
            side.add(b)
        side.body.addStretch(1)
        lay.addWidget(side, 2)
        return w

    def _change_position(self, slot=None):
        dlg = PositionChangeDialog(self.main, self.p, slot)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.main.refresh_all()

    # Actions: the page stays open and shows where he stands now
    def _release(self):
        p = self.p
        if CapMoveDialog(self.main, p).exec() == QDialog.DialogCode.Accepted:
            self.main.refresh_all()

    def _wire(self):
        """To the waiver wire or the other clubs' practice squads, with him selected."""
        kind = "waivers" if self.p.waived else "ps"
        pid = self.p.id
        self.main.goto("fa")
        self.main.screens["fa"].show_kind(kind, pid)

    def _offer(self):
        if self.p.team:
            ok, why = tenders.can_sheet(self.lg, self.user, self.p)
            if not ok:
                info(self, "Offer sheet", why)
                return
        if OfferDialog(self.main, self.p).exec() == QDialog.DialogCode.Accepted:
            self.main.refresh_all()

    def _keep(self):
        if KeepDialog(self.main, self.p).exec() == QDialog.DialogCode.Accepted:
            self.main.refresh_all()

    def _extend(self):
        if OfferDialog(self.main, self.p, resign=True).exec() == QDialog.DialogCode.Accepted:
            self.main.refresh_all()

    def _trade(self):
        self.main.trade_for(self.p)


# ── Club ──────────────────────────────────────────────────────────────────────

def _owner_words(o):
    def word(v, lo, mid, hi):
        return lo if v <= 6 else hi if v >= 15 else mid
    return (f"{word(o.patience, 'impatient', 'reasonably patient', 'very patient')}, "
            f"{word(o.ambition, 'modest goals', 'expects to compete', 'expects titles')}, "
            f"{word(o.spending, 'tight budget', 'normal budget', 'spends freely')}, "
            f"{word(o.meddling, 'hands-off', 'occasionally involved', 'meddles constantly')}")


def front_office_html(lg, team):
    """Owner, GM, plan and coach for a club, as rich text (Team view and Teams screen)."""
    import front_office as fo
    fo.ensure(lg)
    o = fo.owner_traits(team.owner)
    otype = fo.owner_type(o)
    power = team.power or "GM-led"
    parts = [f"<h3>Owner: {o.name}</h3>"
             f"<b>{otype}</b> — {fo.OWNER_TYPES[otype]}<br>"
             f"<span style='color:{T('muted')}'>{_owner_words(o)}</span><br>"
             f"Power structure: <b>{power}</b> — {fo.POWER_TYPES[power]}"]
    g = fo.gm_of(team)
    if g is None:
        parts.append("<h3>General Manager: you</h3>The owner judges you against his goal for the "
                     "season (see Staff → Owner).")
    else:
        desc = fo.GM_ARCHETYPES[g.archetype][0]
        judge = ("Sharp evaluator" if g.judgement >= 15 else "Solid evaluator" if g.judgement >= 10
                 else "Erratic evaluator")
        parts.append(
            f"<h3>General Manager: {g.name} (age {g.age})</h3>"
            f"<b>{g.archetype}</b> — {desc}<br>"
            f"Traits: <b>{', '.join(g.trait_words(5)) or 'balanced'}</b> · {judge}<br>"
            f"With the club since {g.hired} ({g.seasons} seasons, {g.club_record}) · career {g.record_str}"
            f" · {g.playoffs} playoff trips · {g.titles} titles"
            + (f" · came from the front office of {g.mentor}" if g.mentor else "") + "<br>"
            f"Draft record: {fo.draft_record(g)}")
        plan = team.plan or {}
        mode = fo.plan_of(team)
        focus = plan.get("focus") or []
        hist = plan.get("history") or []
        parts.append(
            f"<h3>Plan: {mode}</h3>{fo.PLANS[mode]['desc']}<br>"
            f"<span style='color:{T('muted')}'>Why: {plan.get('reason', '—')}</span><br>"
            + ("Priorities:<br>" + "".join(f"&nbsp;&nbsp;• <b>{f}</b> — {fo.FOCUS_EFFECTS.get(f, '')}<br>"
                                            for f in focus) if focus else "")
            + f"On this plan since {plan.get('since', lg.year)}"
            + (" · earlier: " + ", ".join(f"{m} (until {y})" for y, m in hist[-5:][::-1]) if hist else ""))
        held = [(w, why, t) for t in lg.teams.values() for w, why, _y in fo.grudges(lg, team, t) if w >= fo.GRUDGE_MIN]
        if held:
            parts.append("<h3>He hasn't forgotten</h3>" + "".join(
                f"&nbsp;&nbsp;• <b>{t.name}</b>: {why}<br>" for _w, why, t in sorted(held, key=lambda x: -x[0])[:5])
                + f"<span style='color:{T('muted')}'>He asks more of these clubs in trades, and deals with them less.</span>")
    c = team.coach
    parts.append(f"<h3>Head Coach: {c.name}</h3><b>{fo.coach_style(c)}</b> · "
                 f"{c.off_scheme} / {c.def_scheme} · record {c.record_str}")
    return "".join(parts)


class TeamPage(DetailPage):
    TABS = [("_roster_tab", "Roster"), ("_units_tab", "Unit Ratings"), ("_coach_tab", "Head Coach"),
            ("_office_tab", "Front Office"), ("_room_tab", "Locker Room"),
            ("_identity_tab", "Identity"), ("_rivals_tab", "Rivals"), ("_past_tab", "History")]

    def find(self):
        self.team = self.lg.teams.get(self.key)
        return self.team

    @property
    def title(self):
        return self.team.full_name if self.team is not None else "Club"

    def fill(self):
        lg, team, band = self.lg, self.team, self.band
        band.set_colors(team.colors)
        band.top.addWidget(TeamBadge(team, 46))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(h_label(team.full_name, "bandname"))
        rec = lg.standings.get(team.abbr)
        col.addWidget(ShortLabel(f"{team.conference} {team.division} · Head coach {team.coach.name} · "
                                 f"{team.coach.off_scheme} offense · {team.coach.def_scheme} defense", "bandrole"))
        band.top.addLayout(col, 1)
        if rec:
            band.fact("Record", rec.wlt())
        for k, name in (("OFF", "Offense"), ("DEF", "Defense"), ("OVR", "Overall")):
            v = lg.team_rating(team, k)
            band.fact(name, v, team_color(v))
        band.fact("Home crowd", crowd.label(crowd.rating(lg, team)))
        band.fact("Cap space", money(team.cap_space(lg.salary_cap)))
        if lg.user_abbr and team.abbr != lg.user_abbr:
            tb = QPushButton("Propose Trade…")
            tb.clicked.connect(lambda: self.main.trade_with(team.abbr))
            band.top.addSpacing(8)
            band.top.addWidget(tb)
        band.note.set_text(f"Titles {team.titles} · Conference titles {team.conf_titles} · "
                           f"Division titles {team.division_titles} · Playoff appearances {team.playoff_apps}")

    def _roster_tab(self):
        lg, team = self.lg, self.team
        colset = ui_columns.ColumnSet("club", {"roster": CLUB_ROSTER_COLUMNS})
        roster = DataTable(colset.columns("roster"), stretch=0)
        players = sorted(team.roster, key=lambda x: (POSITIONS.index(x.position), -x.ca))

        def fill():
            cols, ctx = colset.columns("roster"), ui_columns.Context(lg)
            if roster.columns != cols:
                roster.set_columns(cols)
            roster.set_rows([[ui_columns.make(c, p, ctx) for c in cols] for p in players], [p.id for p in players])
        roster.remember("club.roster")
        colset.connect(roster, lambda: "roster", fill)
        ui_hover.attach(roster, self.main)
        fill()
        roster.on_activate = self.main.open_player
        return roster

    def _units_tab(self):
        lg, team = self.lg, self.team
        units = QWidget()
        ul = QVBoxLayout(units)
        for k, label in (("QB", "Quarterback"), ("RB", "Running Back"), ("WR", "Receivers"),
                         ("TE", "Tight End"), ("OL", "Offensive Line"), ("DL", "Defensive Line"),
                         ("LB", "Linebackers"), ("DB", "Secondary"), ("ST", "Special Teams")):
            ul.addWidget(AttrBar(label, lg.team_rating(team, k), maximum=99))
        ul.addStretch(1)
        return units

    def _coach_tab(self):
        team = self.team
        cw = QWidget()
        cl = QVBoxLayout(cw)
        c = team.coach
        head = QHBoxLayout()
        head.addWidget(Face(c, team, 64, coach=True))
        words = QVBoxLayout()
        words.setSpacing(2)
        words.addWidget(h_label(f"{c.name}  ·  Age {c.age}", "h3"))
        meta = QLabel(f"Record {c.record_str} ({c.win_pct:.3f}) · {c.seasons} seasons · "
                      f"{c.titles} titles · Reputation {c.reputation}"
                      + (f" · Coaching tree: {c.mentor} ({c.tree_origin})" if c.mentor else ""))
        meta.setObjectName("sub")
        meta.setWordWrap(True)
        words.addWidget(meta)
        head.addLayout(words, 1)
        cl.addLayout(head)
        body = QHBoxLayout()
        body.setSpacing(24)
        rate = QVBoxLayout()
        for r in COACH_RATINGS:
            rate.addWidget(AttrBar(COACH_RATING_LABELS[r], c.ratings[r] * 5, rating=False))
        left = QWidget()
        left.setLayout(rate)
        rate.setContentsMargins(0, 0, 0, 0)
        rate.setSpacing(4)
        body.addWidget(left, 1, Qt.AlignmentFlag.AlignTop)
        side = QVBoxLayout()
        side.setSpacing(4)
        for unit, key in (("Offense", "off"), ("Defense", "def")):
            who = QLabel(f"{unit}: {coordinators.who_text(team, key)}.")
            who.setObjectName("sub")
            who.setWordWrap(True)
            side.addWidget(who)
        from ui_coaching import standing
        standing(side, self.lg, team)
        side.addStretch(1)
        body.addLayout(side, 1)
        cl.addLayout(body, 1)
        return cw

    def _office_tab(self):
        lg, team = self.lg, self.team
        fo_w = QScrollArea()
        fo_w.setWidgetResizable(True)
        fo_inner = QWidget()
        fl = QVBoxLayout(fo_inner)
        fo_lbl = QLabel(front_office_html(lg, team))
        fo_lbl.setTextFormat(Qt.TextFormat.RichText)
        fo_lbl.setWordWrap(True)
        fl.addWidget(fo_lbl)
        fl.addStretch(1)
        fo_w.setWidget(fo_inner)
        return fo_w

    def _room_tab(self):
        from ui_locker import LockerRoomView
        return LockerRoomView(self.main, self.team, editable=self.team.abbr == self.lg.user_abbr)

    def _identity_tab(self):
        """What this club is known for, what it has been this season, and how that changed."""
        lg, team = self.lg, self.team
        w = QWidget()
        lay = QVBoxLayout(w)

        def line(text, style="sub"):
            t = QLabel(text)
            t.setObjectName(style)
            t.setWordWrap(True)
            lay.addWidget(t)
        line(identity.known_text(team) or "Not known for one style yet. A club makes its name by playing the same way "
                                          "for about three seasons.", "h3")
        now = identity.league_identities(lg).get(team.abbr) if lg.phase in ("regular", "playoffs") else None
        if now:
            for unit, name in zip(("Offense", "Defense"), now):
                line(f"{unit} this season so far: {name}. {identity.describe(name)}")
        elif lg.phase == "regular":
            line(f"This season's identity shows after {identity.MIN_GAMES} games.", "muted")
        moves = [e for e in reversed(team.coach.system_log or [])][:4]
        for year, abbr, side, old, new, why in moves:
            line(f"{year}: the {abbr} {'offense' if side == 'off' else 'defense'} moved from {old} to {new} {why}.",
                 "muted")
        table = DataTable(["Year", "Offense Identity", "Defense Identity", "Systems", "Coach", "Record"], stretch=3)
        rec = {h["year"]: f"{h['w']}-{h['l']}" + (f"-{h['t']}" if h["t"] else "") for h in team.history}
        table.set_rows([[h["year"], h["off"], h["def"], f"{h['off_scheme']} / {h['def_scheme']}", h["coach"],
                         rec.get(h["year"], "")] for h in reversed(team.identity_history or [])])
        lay.addWidget(table, 1)
        return w

    def _rivals_tab(self):
        """Every club this one has history with, the fiercest first."""
        lg, team = self.lg, self.team
        w = QWidget()
        lay = QVBoxLayout(w)
        note = QLabel(f"Records since {lg.rival_since or lg.year}. Rivalries grow from close games, races for the division and above "
                      "all playoff meetings, and cool when the games stop mattering. They change how clubs trade with each "
                      "other, not how they play.")
        note.setObjectName("sub")
        note.setWordWrap(True)
        lay.addWidget(note)
        table = DataTable(["Club", "Rivalry", "Heat", "Series", "Playoff Series", "Last Meeting", "Streak"], stretch=5)
        rows, keys = [], []
        for abbr, r in rivalry.rivals_of(lg, team.abbr):
            won, lost = r["w"][team.abbr], r["w"][abbr]
            if not (won + lost + r["t"]) and not rivalry.same_division(lg, team.abbr, abbr):
                continue
            opp, po = lg.teams[abbr], r["po"]
            run = r["streak"]
            rows.append([cell(opp.full_name, icon=badge_icon(opp)), cell(rivalry.word(lg, team.abbr, abbr), r["heat"]),
                         round(r["heat"]),
                         cell(f"{won}-{lost}" + (f"-{r['t']}" if r["t"] else ""), won - lost),
                         cell(f"{po[team.abbr]}-{po[abbr]}", po[team.abbr] + po[abbr]) if sum(po.values()) else "",
                         rivalry.last_text(lg, team.abbr, abbr),
                         cell(f"{'Won' if run[0] == team.abbr else 'Lost'} {run[1]}", run[1] * (1 if run[0] == team.abbr else -1))
                         if run else ""])
            keys.append(abbr)
        table.set_rows(rows, keys)
        table.on_activate = self.main.open_team
        lay.addWidget(table, 1)
        return w

    def _past_tab(self):
        team = self.team
        hist = DataTable(["Year", "Record", "PF", "PA", "Result", "Coach"], stretch=5)
        hist.set_rows([[h["year"], f"{h['w']}-{h['l']}" + (f"-{h['t']}" if h['t'] else ""),
                        h["pf"], h["pa"], h["result"], h["coach"]] for h in reversed(team.history)])
        return hist
