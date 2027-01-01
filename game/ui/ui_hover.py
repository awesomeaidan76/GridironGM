"""
ui_hover.py — the card that opens when the mouse rests on a player's name in a table: who he is, his season,
his career in a line and his best ratings.

One card per main window, moved to the row under the mouse. It is a tool-tip window with the main window as its
parent (never a window of its own) and takes no clicks, so it can't get in the way of the table.
"""
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QVBoxLayout

import homework
import staff as staff_mod
from contracts import market_value
from ratings import ATTRIBUTES, POSITION_NAMES, key_attributes, ovr_tier
from settings import settings
from stats import total_tackles, total_td
import proficiency
import ui_columns
from ui_art import Face
from ui_card import prospect_view
from ui_menu import ShortLabel, label
from ui_theme import badge_css, overall_color
from ui_widgets import AttrBar, clear_layout, h_label, money, personality

WIDTH = 400


def career_line(p, totals):
    """The one or two totals that say most about a career at his position."""
    pos = p.position
    if pos == "QB":
        bits = [f"{totals['pass_yds']:,} pass yds", f"{totals['pass_td']} TD", f"{totals['pass_int']} INT"]
        if totals["rush_yds"] >= 300:
            bits.append(f"{totals['rush_yds']:,} rush yds")
    elif pos in ("RB", "FB"):
        bits = [f"{totals['rush_yds']:,} rush yds", f"{totals['rec_yds']:,} rec yds", f"{total_td(totals)} TD"]
    elif pos in ("WR", "TE"):
        bits = [f"{totals['rec']} rec", f"{totals['rec_yds']:,} yds", f"{totals['rec_td']} TD"]
    elif pos == "K":
        bits = [f"{totals['fgm']}/{totals['fga']} FG", f"{totals['xpm']}/{totals['xpa']} XP"]
    elif pos == "P":
        bits = [f"{totals['punts']} punts"]
    elif pos in ("OT", "IOL"):
        bits = [f"{totals['gs']} start{'' if totals['gs'] == 1 else 's'}"]
    else:
        bits = [f"{total_tackles(totals)} tkl", f"{totals['sacks']:g} sacks", f"{totals['def_int']} INT"]
    return " · ".join(bits)


def career_words(p):
    """'Drafted 2020 R1 #6 (SDG) · 7 seasons · MVP 2024, 3x All-Pro'"""
    d, n = p.draft, p.years_pro
    out = [f"Drafted {d['year']} R{d['round']} #{d['pick']} ({d['team']})" if d else "Undrafted",
           "rookie" if n == 0 else f"{n} season{'' if n == 1 else 's'} played"]
    years = {}
    for year, name in p.awards:
        years.setdefault(name, []).append(year)
    # Rarest first: single awards, then All-Pro teams and championships
    names = sorted(years, key=lambda k: (k in ("All-Pro", "Champion"), -len(years[k])))
    won = [f"{k} {years[k][0]}" if len(years[k]) == 1 else f"{len(years[k])}x {k}" for k in names[:3]]
    return " · ".join(out + ([", ".join(won)] if won else []))


def best_ratings(p, n=5):
    """His highest ratings among the ones that matter most at his position."""
    keys = key_attributes(p.position, 10)
    return sorted(keys, key=lambda k: -p.skill(k))[:n]


class HoverCard(QFrame):

    def __init__(self, main):
        super().__init__(main, Qt.WindowType.ToolTip)
        self.main = main
        self.setObjectName("hovercard")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedWidth(WIDTH)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(14, 12, 14, 12)
        self.body.setSpacing(3)

    def fill(self, p, rating=None):
        lg = self.main.lg
        club = lg.teams.get(p.team) if p.team else None
        ctx = ui_columns.Context(lg, rating=rating)
        prospect = any(p is x for x in lg.draft_class)
        if prospect:
            ovr, pot, known = prospect_view(lg, lg.user_team, p)
            pot = pot["sort"]
        else:
            ovr, pot = ctx.ovr(p), p.shown_pot(ctx.scouting)
        clear_layout(self.body)
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(Face(p, club, 58))
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addStretch(1)
        names.addWidget(ShortLabel(p.name, "h2"))
        names.addWidget(ShortLabel(f"{POSITION_NAMES.get(p.position, p.position)} · {p.age}", "strong"))
        where = p.college if prospect else club.full_name if club else "Retired" if p.retired else "Free agent"
        names.addWidget(ShortLabel(where, "muted"))
        names.addStretch(1)
        head.addLayout(names, 1)
        self._badge(head, "OVR", ovr)
        if settings["show_pa_number"]:
            self._badge(head, "POT", pot)
        self.body.addLayout(head)
        if prospect:
            self._prospect(p, known)
        else:
            self._pro(p, ctx)

    def _badge(self, row, name, value):
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addStretch(1)
        col.addWidget(label(name, "caps", align=Qt.AlignmentFlag.AlignCenter))
        text = str(value) if settings["show_ca_number"] or name == "POT" else ovr_tier(value)
        badge = label(text, "h2", align=Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(badge_css(overall_color(value)))
        col.addWidget(badge)
        col.addStretch(1)
        row.addLayout(col)

    def _pro(self, p, ctx):
        from ui_profile import season_tiles            # ui_profile's club page opens this card too
        lg = self.main.lg
        status, color = ui_columns.status_of(lg, p)
        if status:
            self._line(status, "sub", color)
        if p.contract and p.team:
            self._line(f"{money(p.salary)} a year, {p.contract_years} year{'' if p.contract_years == 1 else 's'} left · worth "
                       f"{money(market_value(p, lg.salary_cap))}")
        year, season = lg.year, p.season_stats
        if not season["gp"] and p.career:
            year = max(p.career)
            season = p.career[year]["stats"]
        if season["gp"]:
            self._title(f"{year} season")
            grid = QGridLayout()
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(4)
            tiles = season_tiles(p.position, season)
            for i, (name, value) in enumerate(tiles):
                grid.addWidget(label(name, "caps"), 0, i)
                grid.addWidget(label(value, "h3"), 1, i)
                grid.setColumnStretch(i, 1)
            self.body.addLayout(grid)
        self._title("Career")
        self._line(career_words(p))
        totals = ctx.career(p)
        if totals["gp"]:
            first = min(list(p.career) + [lg.year])
            # A veteran of a new league has seasons behind him that were never played here
            since = f"Since {first}: " if len(p.career) < p.years_pro else ""
            self._line(f"{since}{totals['gp']} games · {career_line(p, totals)}")
        if ui_columns.skills_known(p):
            self._title("Top ratings")
            for key in best_ratings(p):
                self.body.addWidget(AttrBar(ATTRIBUTES[key][0], p.skill(key)))
            words = proficiency.summary(p)
            if words:
                self._line(words + ".")

    def _prospect(self, p, known):
        """Only what your scouts believe, as on the draft board."""
        self._title("Scouting report")
        rnd = f"round {p.proj_round}" if p.proj_round and p.proj_round <= 7 else "undrafted"
        self._line(f"Projected {rnd}, #{p.proj_rank} on the board · {known['text']} scouted")
        self._line((f"{p.archetype or 'No clear role'} · " if settings["show_archetype"] else "") + f"{personality(p, homework.seen_traits(self.main.lg, self.main.lg.user_team, p))} · {p.height_str}, {p.weight} lb")
        self._line(f"{staff_mod.college_region(p.college)} region"
                   + (f" · {p.college_honour}" if p.college_honour else ""))

    def _line(self, text, kind="sub", color=None):
        lab = label(text, kind, color)
        lab.setWordWrap(True)
        self.body.addWidget(lab)

    def _title(self, text):
        self.body.addSpacing(6)
        self.body.addWidget(h_label(text, "h3"))

    def show_for(self, pid, point, rating=None):
        p = self.main.lg.find_player(pid)
        if p is None:                      # a draft pick or a club in a table that also holds players
            self.hide()
            return
        self.fill(p, rating)
        self.body.activate()
        self.resize(WIDTH, self.body.heightForWidth(WIDTH) if self.body.hasHeightForWidth()
                    else self.body.sizeHint().height())
        self.move(self._place(point))
        self.show()

    def _place(self, point):
        """Beside the name, so the names below stay in reach of the mouse; always on the screen."""
        screen = QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry() if screen is not None else None
        x, y = point.x() + 6, point.y()
        if area is not None:
            y = max(area.top(), min(y, area.bottom() - self.height()))
            x = max(area.left(), min(x, area.right() - self.width()))
        return QPoint(x, y)


def attach(table, main, rating=None):
    """Open the card when the mouse rests on a name in this table (rows keyed by player id). `rating` gives the
    OVR to show when the screen has its own rule."""
    def hover(key, point):
        card = getattr(main, "_hover_card", None)
        if key is None:
            if card is not None:
                card.hide()
            return
        if card is None:
            card = main._hover_card = HoverCard(main)
        card.show_for(key, point, rating)
    table.on_hover = hover
