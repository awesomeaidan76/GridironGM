"""
ui_tactics.py — Tactics (sliders, projected tendencies, playbook) and the weekly Game Plan.
"""
from collections import Counter

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSlider,
                             QVBoxLayout, QWidget)

import identity
from team import TACTIC_SLIDERS
from ui_art import Face
from ui_menu import ShortLabel, label, panel
from ui_screens_club import Screen
from ui_theme import GAP, T, accent, overall_color
from ui_widgets import ALIGN_RIGHT, DataTable, TeamBadge, cell, clear_layout, ovr_cell


def lines_page():
    """A page of panels edge to edge, that scrolls rather than squash them in a short window."""
    page = QWidget()
    page.setObjectName("lines")
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(page)
    return page, scroll


def number(name, tip=""):
    """A small box with a name and a number: (box, the number's label)."""
    box, lay = panel(margins=(12, 5, 8, 6))
    lay.setSpacing(0)
    lay.addWidget(label(name, "caps"))
    value = ShortLabel("", "h2")
    lay.addWidget(value)
    box.setToolTip(tip)
    return box, value


# ── Tactics ───────────────────────────────────────────────────────────────────

# What the sliders and the coach add up to: (name, what it means)
PROJECTED = [("Pass rate", "How often you throw on neutral downs."),
             ("Deep shots", "Share of passes thrown deep."), ("Screens", "Share of passes that are screens."),
             ("Outside runs", "Share of runs to the outside."),
             ("QB runs", "Share of runs that are called for the quarterback."),
             ("Motion", "Share of snaps with a man moving before the snap."),
             ("Tempo", "How quickly you snap the ball."), ("4th down", "How willing you are to go for it."),
             ("Backfield", "How the carries are shared."),
             ("Blitz rate", "Share of the opponent's dropbacks you blitz."),
             ("Zone", "Share of coverages that are zone rather than man."),
             ("Two-high shells", "Share of snaps with two deep safeties.")]


class TacticsScreen(Screen):
    subtitle = "Sliders shift your team away from the head coach's natural tendencies."

    def __init__(self, main):
        super().__init__(main)
        self.outer.setSpacing(1)
        page, scroll = lines_page()
        left = QVBoxLayout(page)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(1)
        self.coach_text = ShortLabel("", "sub")
        coach, lay = panel("Your coach's way")
        lay.addWidget(self.coach_text)
        left.addWidget(coach)
        tiles = QGridLayout()
        tiles.setSpacing(1)
        self.proj = {}
        for i, (name, tip) in enumerate(PROJECTED):
            box, self.proj[name] = number(name, tip)
            tiles.addWidget(box, i // 6, i % 6)
        for i in range(6):
            tiles.setColumnStretch(i, 1)
        left.addLayout(tiles)
        self.sliders = {}
        grid = QGridLayout()
        grid.setSpacing(1)
        for i, (key, (text, desc)) in enumerate(TACTIC_SLIDERS.items()):
            grid.addWidget(self._slider(key, text, desc), i // 2, i % 2)
            grid.setRowStretch(i // 2, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        left.addLayout(grid, 1)
        foot, lay = panel(margins=(12, 7, 12, 8))
        row = QHBoxLayout()
        row.addWidget(ShortLabel("50 follows the coach. The numbers above change with the sliders.", "muted"), 1)
        reset = QPushButton("Reset to Coach Defaults")
        reset.clicked.connect(self._reset)
        row.addWidget(reset)
        lay.addLayout(row)
        left.addWidget(foot)
        body = QHBoxLayout()
        body.setSpacing(1)
        body.addWidget(scroll, 1)

        self.book, lay = panel("Playbook", margins=(0, 9, 0, 0))
        head = lay.itemAt(0).layout()
        head.setContentsMargins(12, 0, 10, 0)
        self.pb_kind = QComboBox()
        self.pb_kind.addItems(["Pass plays", "Run plays", "Defense", "Special teams"])
        self.pb_kind.currentIndexChanged.connect(lambda _i: self._refresh_playbook())
        head.addWidget(self.pb_kind)
        self.pb_table = DataTable(["Play", "Type", "Coach likes", "Your call"], stretch=0)
        self.pb_table.header_tips = {"Play": "The play or concept. Select it for a description.",
                                     "Type": "What kind of call it is: run, pass, screen, blitz, coverage, "
                                             "kickoff and so on."}
        self.pb_table.optional = (("Type",),)
        self.pb_table.itemSelectionChanged.connect(self._pb_selected)
        lay.addWidget(self.pb_table, 1)
        foot = QVBoxLayout()
        foot.setContentsMargins(12, 4, 12, 10)
        self.pb_desc = QLabel("")
        self.pb_desc.setObjectName("sub")
        self.pb_desc.setWordWrap(True)
        foot.addWidget(self.pb_desc)
        brow = QHBoxLayout()
        for name, val in (("Feature", 2.0), ("Normal", 1.0), ("Remove", 0.0)):
            b = QPushButton(name)
            b.clicked.connect(lambda _c=False, v=val: self._set_pref(v))
            brow.addWidget(b)
        foot.addLayout(brow)
        note = label("Featured calls are made twice as often; removed calls are never made "
                     "(forced situations such as onside kicks still happen). "
                     "Custom plays from the playbooks folder appear under Pass plays.", "muted")
        note.setWordWrap(True)
        foot.addWidget(note)
        lay.addLayout(foot)
        body.addWidget(self.book)
        self.outer.addLayout(body, 1)
        self._loading = False

    def resizeEvent(self, event):
        self.book.setFixedWidth(480 if self.width() > 1100 else 330)
        super().resizeEvent(event)

    def _slider(self, key, text, desc):
        """One choice between two extremes, each named at its end of the slider."""
        low, name, high = (x.strip(" ◄►") for x in text.replace("►", "◄").split("◄"))
        box, lay = panel(margins=(12, 6, 12, 7))
        lay.setSpacing(1)
        box.setToolTip(desc)
        lay.addStretch(1)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(label(name, "h3"))
        row.addWidget(ShortLabel(desc, "muted"), 1)
        val = label("50", "strong", align=ALIGN_RIGHT)
        val.setMinimumWidth(28)
        row.addWidget(val)
        lay.addLayout(row)
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(0, 100)
        s.setSingleStep(5)
        s.setPageStep(10)
        s.valueChanged.connect(lambda v: self._changed(key, v, val))
        row = QHBoxLayout()
        for text, align in ((low, None), (high, ALIGN_RIGHT)):
            end = label(text, "sub", align=align)
            end.setFixedWidth(90)
            row.addWidget(end)
        row.insertWidget(1, s, 1)
        lay.addLayout(row)
        lay.addStretch(1)
        self.sliders[key] = (s, val)
        return box

    def _playbook_entries(self):
        """(key, name, type, coach-like weight, description) for the selected category."""
        import playbook as pb
        import defense as dlib
        import specialteams as stl
        team = self.user
        kind = self.pb_kind.currentIndex() if hasattr(self, "pb_kind") else 0
        out = []
        if kind == 0:
            likes = pb.SCHEME_CONCEPTS.get(team.coach.off_scheme, {})
            for play in pb.PASS_PLAYS:
                if play.get("cls") == "hail":
                    continue
                typ = ("RPO " if play.get("rpo") else "play-action " if play.get("pa") else "") + play["cls"]
                routes = ", ".join(f"{s} {r}" for s, r in play["routes"].items() if r != "block")
                if play.get("forms"):
                    routes += f" · from {'/'.join(play['forms'])}"
                if play.get("motion"):
                    routes += f" · {play['motion']['slot']} in {play['motion']['kind']} motion"
                desc = pb.play_desc(play)
                if play.get("rz"):
                    typ += " · red zone"
                elif play.get("two_min"):
                    typ += " · two-minute"
                out.append((play["name"], play["name"], typ, likes.get(play["name"], 1.0),
                            f"{desc}. Routes: {routes}" if desc else routes))
        elif kind == 1:
            likes = pb.SCHEME_RUNS.get(team.coach.off_scheme, {})
            for name, desc in pb.RUN_CONCEPT_INFO.items():
                out.append(("run:" + name, name.title(), "QB run" if name.startswith("qb ") else
                            "option" if "option" in desc.lower() or
                            name in ("zone read", "inverted veer", "midline") else "run",
                            1.0 + likes.get(name, 0.0), desc))
        elif kind == 2:
            likes = dlib.SCHEME_CALLS.get(team.coach.def_scheme, {})
            for name in dlib.ALL_CALLS:
                typ = ("front" if name in dlib.FRONTS else "pressure" if name in dlib.PRESSURES
                       else "line game" if name.startswith("Stunt") or name in dlib.SIM_PRESSURE
                       else "coverage")
                out.append(("def:" + name, name, typ, likes.get(name, 1.0), dlib.describe(name)))
        else:
            groups = ((stl.KICKOFFS, "kickoff"), (stl.KICK_RETURNS, "kick return"), (stl.PUNTS, "punt"),
                      (stl.PUNT_RETURNS, "punt return"), (stl.FG_DEFENSE, "field goal defence"),
                      (stl.FAKES, "fake"))
            for d, typ in groups:
                for name in d:
                    out.append(("st:" + name, name, typ, 1.0, d[name]))
        return out

    def _refresh_playbook(self):
        team = self.user
        prefs = getattr(team, "play_prefs", None) or {}
        rows, keys = [], []
        self._pb_desc = {}
        for key, name, typ, like, desc in self._playbook_entries():
            v = prefs.get(key, 1.0)
            call = "Featured" if v >= 2 else "Removed" if v <= 0 else "Normal"
            rows.append([name, typ,
                         cell("Favourite" if like >= 2 else "Likes" if like > 1 else
                              "Avoids" if like < 1 else "—", like),
                         cell(call, v, color=T("good") if v >= 2 else T("bad") if v <= 0 else None)])
            keys.append(key)
            self._pb_desc[key] = f"<b>{name}</b> ({typ})" + (f" — {desc}" if desc else "")
        self.pb_table.set_rows(rows, keys)
        self.pb_desc.setText("")

    def _pb_selected(self):
        key = self.pb_table.selected_key()
        self.pb_desc.setText(getattr(self, "_pb_desc", {}).get(key, "") if key else "")

    def _set_pref(self, v):
        name = self.pb_table.selected_key()
        if not name:
            return
        team = self.user
        if not hasattr(team, "play_prefs") or team.play_prefs is None:
            team.play_prefs = {}
        if v == 1.0:
            team.play_prefs.pop(name, None)
        else:
            team.play_prefs[name] = v
        self._refresh_playbook()

    def _changed(self, key, v, shown):
        shown.setText(str(v))
        shown.setStyleSheet(f"color: {accent()};" if v != 50 else "")
        if self._loading:
            return
        team = self.user
        if team.tactics is None:
            from season import default_tactics
            team.tactics = default_tactics()
        team.tactics[key] = v
        self._projection()

    def _reset(self):
        from season import default_tactics
        self.user.tactics = default_tactics()
        self.refresh()

    def _projection(self):
        import playbook as pb
        team = self.user
        plan = team.gameplan()
        rbs = team.lineup("RB", 2)
        carry = _word(1 - plan["committee"], ("Full committee", "Rotation", "Lead back", "Bell-cow"))
        for name, text in (
                ("Pass rate", f"{plan['pass_rate'] * 100:.0f}%"),
                ("Deep shots", f"{max(0, 0.115 + 0.07 * plan['deep']) * 100:.0f}%"),
                ("Screens", f"{(0.025 + 0.09 * plan['screen']) * 100:.0f}%"),
                ("Outside runs", f"{plan['outside'] * 75:.0f}%"),
                ("QB runs", f"{plan['qb_run'] * 16:.0f}%"),
                ("Motion", f"{pb.motion_share(plan['motion']) * 100:.0f}%"),
                ("Tempo", _word(plan["tempo"], ("Methodical", "Steady", "Up-tempo", "Hurry-up"))),
                ("4th down", _word(plan["aggression"], ("Very cautious", "Cautious", "Bold", "Very bold"))),
                ("Backfield", carry),
                ("Blitz rate", f"{plan['blitz'] * 55:.0f}%"), ("Zone", f"{plan['zone'] * 100:.0f}%"),
                ("Two-high shells", f"{plan['two_high'] * 100:.0f}%")):
            self.proj[name].set_text(text)
        if rbs:
            self.proj["Backfield"].setToolTip(f"Lead back {rbs[0].name} (stamina {rbs[0].a('stamina')}).")

    def refresh(self):
        team = self.user
        c = team.coach
        t = c.tendencies
        self._refresh_playbook()
        self.coach_text.set_text(
            f"{c.name} · {c.off_scheme} offense, {c.def_scheme} defense · pass lean {t['pass_lean']:+.2f} · "
            f"deep {t['deep']:+.2f} · blitz {t['blitz']:.2f} · zone {t['zone']:.2f} · "
            f"adaptability {c.ratings['adaptability']}/20")
        self.coach_text.setToolTip("Adaptable coaches lean further into your roster's strengths.")
        self._loading = True
        tac = team.tactics or {}
        for key, (s, val) in self.sliders.items():
            v = int(tac.get(key, 50))
            s.setValue(v)
            self._changed(key, v, val)
        self._loading = False
        self._projection()


def _word(v, words):
    return words[min(len(words) - 1, int(v * len(words)))]


# ── Game plan ─────────────────────────────────────────────────────────────────

class GamePlanScreen(Screen):
    subtitle = "Scout this week's opponent, set your defensive plan, and see which calls are working."

    def __init__(self, main):
        super().__init__(main)
        import defense as dlib
        body = QHBoxLayout()
        body.setSpacing(1)
        page, scroll = lines_page()
        columns = QHBoxLayout(page)
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(1)
        self.scout = QVBoxLayout()                # this week's opponent, rebuilt on every visit
        self.scout.setSpacing(1)
        columns.addLayout(self.scout, 1)
        col = QVBoxLayout()
        col.setSpacing(1)
        plan, lay = panel("Your defensive plan")
        self.plan_controls = {}
        for key, (text, choices) in dlib.GAMEPLAN_OPTIONS.items():
            words = label(text, "strong")
            words.setWordWrap(True)
            lay.addWidget(words)
            box = QComboBox()
            for c in choices:
                box.addItem("Coordinator decides" if c == "auto" else c.capitalize(), c)
            box.currentIndexChanged.connect(lambda _i, k=key: self._plan_changed(k))
            lay.addWidget(box)
            self.plan_controls[key] = box
        col.addWidget(plan)
        staff, lay = panel("What your staff see")
        self.dc_text = QLabel()
        self.dc_text.setTextFormat(Qt.TextFormat.RichText)
        self.dc_text.setWordWrap(True)
        lay.addWidget(self.dc_text)
        lay.addStretch(1)
        col.addWidget(staff, 1)
        columns.addLayout(col, 1)
        body.addWidget(scroll, 6)

        rep, lay = panel("How your calls are working", margins=(0, 9, 0, 0))
        head = lay.itemAt(0).layout()
        head.setContentsMargins(12, 0, 10, 0)
        self.rep_kind = QComboBox()
        self.rep_kind.addItems(["Defense", "Offense"])
        self.rep_kind.currentIndexChanged.connect(lambda _i: self._report())
        head.addWidget(self.rep_kind)
        self.rep_table = DataTable(["Call", "Plays", "EPA / play", "Success", "Total EPA"], stretch=0)
        lay.addWidget(self.rep_table, 1)
        note = label("EPA per play: positive is good for the offense. On defense, look for calls with "
                     "negative EPA and low success rates — and calls the opponent keeps beating.", "muted")
        note.setWordWrap(True)
        note.setContentsMargins(12, 2, 12, 8)
        lay.addWidget(note)
        body.addWidget(rep, 4)
        self.outer.addLayout(body, 1)
        self._loading = False

    def _next_opponent(self):
        lg, team = self.lg, self.user
        if lg.phase != "regular":
            return None, None
        for w in range(lg.week, len(lg.schedule)):
            for h, a in lg.schedule[w]:
                if team.abbr in (h, a):
                    return w + 1, lg.teams[a if h == team.abbr else h]
        return None, None

    def refresh(self):
        import defense as dlib
        import random as _r
        import staff as staff_mod
        lg, team = self.lg, self.user
        self._loading = True
        mine = getattr(team, "def_gameplan", None) or {}
        for key, box in self.plan_controls.items():
            box.setCurrentIndex(max(0, box.findData(mine.get(key, "auto"))))
        self._loading = False
        wk, opp = self._next_opponent()
        clear_layout(self.scout)
        if opp is None:
            box, lay = panel("This week's opponent")
            text = label("No regular-season opponent this week. Your plan settings carry over "
                         "to every game, including the playoffs.", "sub")
            text.setWordWrap(True)
            lay.addWidget(text)
            lay.addStretch(1)
            self.scout.addWidget(box, 1)
            self.dc_text.setText("Nothing to scout yet.")
        else:
            oplan = opp.gameplan()
            games = lg.team_results(opp.abbr)
            tot = Counter()
            for g in games:
                tot.update(g.team_stats[opp.abbr])
            self._opponent(wk, opp)
            self._numbers(tot, len(games), oplan)
            self._key_men(opp)
            self._tendencies(tot, games)
            # The staff's read, from the same film the game itself uses
            import gameday
            import zlib
            seed = zlib.crc32(f"{lg.year}-{wk}-{team.abbr}".encode())
            fx = gameday.NEUTRAL
            film = gameday.film(games, opp.abbr, fx["film"])
            dcall = staff_mod.def_calling(team)
            rd = gameday.read_offense(film, oplan, max(0.0, (20.0 - dcall) / 20.0) * 0.6, rng=_r.Random(seed))
            seen = dict(oplan)
            seen["pass_rate"] = rd["pass_rate"]
            dc = dlib.scout(team, opp, seen, calling=dcall, rng=_r.Random(seed))
            saved = getattr(team, "def_gameplan", None)
            team.def_gameplan = None
            auto = dlib.scout(team, opp, seen, calling=dcall, rng=_r.Random(seed))
            team.def_gameplan = saved
            ogp = gameday.offense_plan(team, opp, film, staff_mod.off_calling(team), team.coach.r("adaptability"),
                                       fx, opp.gameplan(), rng=_r.Random(seed + 1))
            notes = auto["notes"] or ["No special adjustments — play our normal defense."]
            self.dc_text.setText("<b>Your coordinator's read:</b><br>• " + "<br>• ".join(notes) +
                                 f"<br><span style='color:{T('muted')}'>Plan in effect: "
                                 f"{'shadow corner, ' if dc['shadow'] else ''}"
                                 f"{'QB spy, ' if dc['spy'] else ''}"
                                 f"bracket {dc['bracket'] * 100:.0f}% of the time, "
                                 f"box {dc['box']:+.1f}, pressure {dc['blitz']:+.2f}, "
                                 f"two-high {dc['two_high']:+.2f}</span><br><br>"
                                 "<b>Your offensive coordinator's plan:</b><br>• " +
                                 "<br>• ".join(ogp["notes"] or ["No special plan: run our offense."]))
        self._report()

    def _opponent(self, wk, opp):
        box, lay = panel()
        row = QHBoxLayout()
        row.setSpacing(GAP)
        row.addWidget(TeamBadge(opp, 46))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(ShortLabel(opp.full_name, "h2"))
        rec = self.lg.standings.get(opp.abbr)
        col.addWidget(ShortLabel(f"Week {wk}" + (f" · {rec.wlt()}" if rec else ""), "strong"))
        col.addWidget(ShortLabel(f"{opp.coach.off_scheme} offense · {opp.coach.def_scheme} defense", "muted"))
        if identity.known_for(opp):
            col.addWidget(ShortLabel(identity.known_text(opp), "muted"))
        row.addLayout(col, 1)
        lay.addLayout(row)
        self.scout.addWidget(box)

    def _numbers(self, tot, games, plan):
        """What they have done so far (only the expected pass rate before their first game)."""
        plays = max(1, tot["pass_att"] + tot["sacked"] + tot["rush_att"])
        if games:
            items = [("Points a game", f"{tot['points'] / games:.1f}", ""),
                     ("Yards per play", f"{tot['total_yds'] / plays:.1f}", ""),
                     ("EPA per play", f"{tot['epa'] / max(1, tot['epa_plays']):+.2f}", "Expected points added by each play."),
                     ("Pass rate", f"{100 * (tot['pass_att'] + tot['sacked']) / plays:.0f}%", "Share of all snaps.")]
        else:
            items = [("Expected pass rate", f"{plan['pass_rate'] * 100:.0f}%", "Share of all snaps.")]
        items += [("Passing", "Deep shots" if plan["deep"] > 0.3 else "Quick game" if plan["deep"] < -0.3 else "Balanced",
                   "How far down the field they like to throw."),
                  ("Runs and tempo", f"{'Outside' if plan['outside'] > 0.55 else 'Inside'}, "
                   f"{'fast' if plan['tempo'] > 0.6 else 'normal' if plan['tempo'] > 0.35 else 'slow'}",
                   "Where they run, and how quickly they snap the ball.")]
        grid = QGridLayout()
        grid.setSpacing(1)
        for i, (name, text, tip) in enumerate(items):
            box, value = number(name, tip)
            value.set_text(text)
            grid.addWidget(box, i // 2, i % 2)
        for c in range(2):
            grid.setColumnStretch(c, 1)
        self.scout.addLayout(grid)

    def _key_men(self, opp):
        targets = sorted(opp.lineup("WR", 3) + opp.lineup("TE", 1), key=lambda p: -p.ovr)[:3]
        box, lay = panel("Men to stop")
        for p in opp.lineup("QB", 1) + opp.lineup("RB", 1) + targets:
            row = QHBoxLayout()
            row.setSpacing(GAP)
            row.addWidget(Face(p, opp, 28))
            row.addWidget(ShortLabel(p.name, "strong"), 1)
            row.addWidget(label(p.position + (f" · speed {p.attrs.get('speed', 0)}" if p.position == "QB" else ""), "muted"))
            row.addWidget(label(ovr_cell(p.ovr)["text"], "h3", overall_color(p.ovr)))
            lay.addLayout(row)
        self.scout.addWidget(box)

    def _tendencies(self, tot, games):
        """Their play-calling by situation, against the league average."""
        league = Counter()
        for g in self.lg.all_results(include_playoffs=False) if games else ():
            for ab in (g.home, g.away):
                for k, v in g.team_stats[ab].items():
                    if isinstance(k, str) and k.startswith("sit|"):
                        league[k] += v
        rows = []
        for b in ("1st & 2nd down", "3rd/4th & short", "3rd/4th & medium", "3rd/4th & long", "Red zone"):
            n = tot[f"sit|{b}|n"]
            if n >= 8:
                rows.append((b, 100.0 * tot[f"sit|{b}|p"] / n,
                             100.0 * league[f"sit|{b}|p"] / max(1, league[f"sit|{b}|n"])))
        box, lay = panel("How often they pass", "Theirs · league")
        if not rows:
            lay.addWidget(label("Too few plays to judge yet.", "muted"))
        for name, mine, usual in rows:
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(label(name, "sub"))
            row.addStretch(1)
            lean = mine - usual
            if abs(lean) >= 5:
                row.addWidget(label("pass-heavy" if lean > 0 else "run-heavy", "muted", T("warn")))
            row.addWidget(label(f"{mine:.0f}%", "strong"))
            row.addWidget(label(f"{usual:.0f}%", "muted"))
            lay.addLayout(row)
        lay.addStretch(1)
        self.scout.addWidget(box, 1)

    def _plan_changed(self, key):
        if self._loading:
            return
        team = self.user
        plan = dict(getattr(team, "def_gameplan", None) or {})
        val = self.plan_controls[key].currentData()
        if val == "auto":
            plan.pop(key, None)
        else:
            plan[key] = val
        team.def_gameplan = plan or None
        self.refresh()

    def _report(self):
        lg, team = self.lg, self.user
        prefix = "dc|" if self.rep_kind.currentIndex() == 0 else "oc|"
        tot = Counter()
        for g in lg.team_results(team.abbr):
            for k, v in g.team_stats[team.abbr].items():
                if isinstance(k, str) and k.startswith(prefix):
                    tot[k] += v
        calls = sorted({k.split("|")[1] for k in tot})
        rows = []
        for c in calls:
            n = tot[f"{prefix}{c}|n"]
            if not n:
                continue
            e = tot[f"{prefix}{c}|epa"]
            s = tot[f"{prefix}{c}|s"]
            good = (e / n) if prefix == "oc|" else -(e / n)
            rows.append([c, n, cell(f"{e / n:+.2f}", e / n, color=T("good") if good > 0.05 else
                                    T("bad") if good < -0.05 else None, bold=True),
                         cell(f"{100 * s / n:.0f}%", s / n), cell(f"{e:+.1f}", e)])
        rows.sort(key=lambda r: -r[1])
        self.rep_table.set_rows(rows)
