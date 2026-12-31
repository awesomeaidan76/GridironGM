"""
ui_dialogs.py — contract offers, position changes, player comparison, settings
and job offers. The player and club pages are in ui_profile.py; the main menu,
New Career and Load Game are in ui_menu.py.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout,
                             QHBoxLayout, QLabel, QPushButton, QScrollArea, QSlider,
                             QSpinBox, QTabWidget, QVBoxLayout, QWidget)

import development as dev
import bidding
import free_agency as fa
import position_fit as fit
from contracts import market_value, POSITION_MAX_SHARE
from ratings import (ATTRIBUTES, POSITIONS, POSITION_NAMES)
from glossary import SETTING_DESC, league_readings, setting_reading
from settings import settings, SPEC, GROUPS as SETTING_GROUPS, SECTIONS as SETTING_SECTIONS, value_text
from stats import summary_line
from ui_theme import PAGE, ROW, T, accent
from ui_widgets import (DataTable, team_ovr_cell, cell, h_label, info, money, ovr_text, personality, set_window_mode,
                        speed_word)


class BaseDialog(QDialog):
    def __init__(self, main, title, w=980, h=720):
        super().__init__(main if isinstance(main, QWidget) else None)
        self.main = main
        self.setWindowTitle(title)
        self.resize(w, h)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(*PAGE)
        self.root.setSpacing(ROW)


# ── Permanent position change ─────────────────────────────────────────────────

class PositionChangeDialog(BaseDialog):
    """Move one of your players to a new position for good, with the staff's view and his reaction."""

    def __init__(self, main, player, slot=None):
        super().__init__(main, f"Change Position — {player.name}", 620, 470)
        self.p = player
        self.lg = main.lg
        self.team = self.lg.teams.get(player.team) if player.team else None
        p = player
        title = QLabel(f"{p.name} · {POSITION_NAMES[p.position]} · {ovr_text(p.ovr)} · Age {p.age}")
        title.setObjectName("h2")
        self.root.addWidget(title)
        row = QHBoxLayout()
        row.addWidget(QLabel("Move him to:"))
        self.combo = QComboBox()
        report = {r["slot"]: r for r in fit.staff_report(p, self.team, self.lg.year,
                                                          slots=[s for s in POSITIONS if s != p.position])}
        self.report = report
        for s in POSITIONS:
            if s == p.position:
                continue
            r = report[s]
            self.combo.addItem(f"{s} · {POSITION_NAMES[s]}  ({r['learned']} once learned, "
                               f"{r['verdict'].lower()})", s)
        if slot is None:
            slot = max(report, key=lambda k: report[k]["learned"]) if report else None
        self.combo.setCurrentIndex(max(0, self.combo.findData(slot)))
        self.combo.currentIndexChanged.connect(lambda _i: self._update())
        row.addWidget(self.combo, 1)
        self.root.addLayout(row)
        self.detail = QLabel()
        self.detail.setTextFormat(Qt.TextFormat.RichText)
        self.detail.setWordWrap(True)
        self.root.addWidget(self.detail, 1)
        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        btns.addWidget(cancel)
        self.ok = QPushButton("Move Him")
        self.ok.setObjectName("primary")
        self.ok.clicked.connect(self._apply)
        btns.addWidget(self.ok)
        self.root.addLayout(btns)
        self._update()

    def slot(self):
        return self.combo.currentData()

    def _update(self):
        p, slot = self.p, self.slot()
        if slot is None:
            return
        r = self.report[slot]
        lines = [f"<b>At {POSITION_NAMES[slot].lower()} today:</b> {r['now']}  ·  <b>once learned:</b> "
                 f"{r['learned']}  ·  <b>potential there:</b> {r['pot']}"]
        if slot == p.converted_from:
            lines.append(f"This is the position he came from: he goes back to being a natural {slot}.")
        elif r["familiarity"] >= 90:
            lines.append(f"He already knows the position ({r['label'].lower()}, {r['familiarity']:.0f}/100).")
        else:
            lines.append(f"He knows it {r['label'].lower()} ({r['familiarity']:.0f}/100): about {r['weeks']} weeks "
                         "of practice and game reps to learn it, faster with good position coaches. "
                         "Training camp counts.")
        if r["size"] and slot != p.converted_from:
            goal = r["weight"]
            more = (f" A conditioning program would take him to about {goal} lb over the next offseasons"
                    + (", costing a little speed and quickness." if goal > p.weight else
                       ", costing a little strength but adding some quickness." if goal < p.weight else "."))
            lines.append(f"He is {r['size']}.{more if goal != p.weight else ''}")
        lines.append(f"<b>Staff view:</b> {r['verdict']}.")
        pay = POSITION_MAX_SHARE.get(slot, 0.06) / POSITION_MAX_SHARE.get(p.position, 0.06)
        word = "more than" if pay > 1.08 else "less than" if pay < 0.92 else "about the same as"
        lines.append(f"His contract value follows his listed position: {POSITION_NAMES[slot].lower()}s are paid "
                     f"{word} {POSITION_NAMES[p.position].lower()}s.")
        team = self.team
        from position_fit import STARTERS
        before = team is not None and p in team.depth(p.position)[:STARTERS.get(p.position, 1)]
        after = fit.would_start(team, p, slot)
        d, reaction = fit.move_mood(p, slot, before, after)
        role = "would start there once he has learned it" if after else "would be a backup there"
        lines.append(f"He {role}. He would be <b>{reaction}</b> ({d:+d} morale).")
        self.detail.setText("<br><br>".join(lines))
        self.ok.setText(f"Move Him to {slot}")

    def _apply(self):
        p, slot = self.p, self.slot()
        if slot is None or self.team is None:
            return
        old = p.position
        d, word = fit.change_position(self.lg, self.team, p, slot)
        if word:
            self.lg.add_news("Position Change", f"The {self.team.name} moved {old} {p.name} to "
                                                f"{POSITION_NAMES[slot].lower()}. He is {word}.", self.team.abbr)
        self.accept()


# ── Contract offers ───────────────────────────────────────────────────────────

class OfferDialog(BaseDialog):
    """Contract talks: salary, years, signing bonus and guarantees, in rounds with the agent."""

    def __init__(self, main, player, resign=False):
        super().__init__(main, ("Extend " if resign else "Negotiate with ") + player.name, 640, 600)
        import negotiation as nego
        self.p = player
        self.lg = main.lg
        self.resign = resign
        self.sheet = not resign and player.team is not None      # a rival's restricted free agent
        self.counter = None
        team = self.lg.user_team
        cap = self.lg.salary_cap
        self.mood = 1.0 if resign else fa.mood(self.lg)
        dem = nego.demands(self.lg, team, player, resign, self.mood)
        ag = dem["agent"]
        self.root.addWidget(h_label(player.name, "h2"))
        info_lbl = QLabel(f"{player.position} · Age {player.age} · {ovr_text(player.ovr)} · "
                          f"{personality(player)}" + ("  ·  HOLDING OUT" if player.holdout else ""))
        info_lbl.setObjectName("sub")
        self.root.addWidget(info_lbl)
        top = sorted(dem["prio"].items(), key=lambda kv: -kv[1])
        names = {"money": "getting paid", "security": "guaranteed money and years", "winning": "a contender",
                 "role": "a starting role", "loyalty": "staying with his team"}
        ag_lbl = QLabel(f"Agent: <b>{ag['name']}</b> — {ag['style']} ({ag['desc'].lower()}).<br>"
                        f"{player.name.split()[-1]} cares most about {names[top[0][0]]}, "
                        f"then {names[top[1][0]]}.")
        ag_lbl.setTextFormat(Qt.TextFormat.RichText)
        ag_lbl.setWordWrap(True)
        self.root.addWidget(ag_lbl)
        grid = QFormLayout()
        grid.addRow("He's asking for:", QLabel(
            f"<b>{money(dem['apy'])}</b> per year · {dem['years']} yr · "
            f"~{dem['guar'] * 100:.0f}% guaranteed"))
        grid.addRow("Market value:", QLabel(money(market_value(player, cap))))
        self.contested = not resign and not self.sheet and bidding.is_open(self.lg)
        if self.contested:
            grid.addRow("Rival clubs:", QLabel(self._rivals()))
        held = bidding.promised(self.lg, but=player)
        space = team.cap_space(cap) + (player.salary if resign else 0) - held
        grid.addRow("Your cap space:", QLabel(money(space) + (f" ({money(held)} more is in your open offers)" if held
                                                              else "")))
        self.salary = QDoubleSpinBox()
        self.salary.setDecimals(2)
        self.salary.setRange(round(fa.min_salary(cap) / 1e6, 2), 120.0)
        self.salary.setSingleStep(0.25)
        self.salary.setSuffix(" M / yr")
        self.salary.setValue(round(dem["apy"] * 0.9 / 1e6, 2))
        grid.addRow("Average per year (cap hit):", self.salary)
        self.years = QSpinBox()
        self.years.setRange(1, 5)
        self.years.setValue(dem["years"])
        grid.addRow("Years:", self.years)
        self.bonus = QDoubleSpinBox()
        self.bonus.setDecimals(2)
        self.bonus.setRange(0.0, 600.0)
        self.bonus.setSingleStep(0.5)
        self.bonus.setSuffix(" M total")
        grid.addRow("Signing bonus:", self.bonus)
        self.guar = QDoubleSpinBox()
        self.guar.setDecimals(2)
        self.guar.setRange(0.0, 600.0)
        self.guar.setSingleStep(0.5)
        self.guar.setSuffix(" M total")
        grid.addRow("Guaranteed (incl. bonus):", self.guar)
        tot = dem["apy"] * 0.9 * dem["years"]
        self.guar.setValue(round(tot * dem["guar"] * 0.8 / 1e6, 2))
        self.bonus.setValue(round(tot * dem["bonus"] * 0.8 / 1e6, 2))
        mine = bidding.user_offer(self.lg, player)
        if mine:
            self._fill(mine)
        self.root.addLayout(grid)
        self.summary = QLabel("")
        self.summary.setObjectName("muted")
        self.summary.setWordWrap(True)
        self.root.addWidget(self.summary)
        if self.sheet:
            import tenders
            rnd = tenders.compensation(player)
            self.root.addWidget(note_label(
                f"Restricted free agent. If he signs your offer sheet, the {self.lg.teams[player.team].name} can match it "
                "and keep him. " + (f"If they don't, you give up your next round {rnd} pick." if rnd
                                    else "If they don't, he costs you no pick.")))
        self.hint = QLabel("Make an offer. Each lowball costs patience; the agent will counter.")
        self.hint.setWordWrap(True)
        self.root.addWidget(self.hint)
        for w in (self.salary, self.years, self.bonus, self.guar):
            w.valueChanged.connect(self._update)
        self.root.addStretch(1)
        row = QHBoxLayout()
        self.use_counter = QPushButton("Use Their Counter")
        self.use_counter.setEnabled(False)
        self.use_counter.clicked.connect(self._apply_counter)
        row.addWidget(self.use_counter)
        row.addStretch(1)
        cancel = QPushButton("Close")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        ok = QPushButton("Make Offer")
        ok.setObjectName("primary")
        ok.clicked.connect(self._submit)
        row.addWidget(ok)
        self.root.addLayout(row)
        self._update()

    def _rivals(self):
        """What the agent lets on about the other clubs, and where the user's own offer stands."""
        n, about = bidding.interest(self.lg, self.p)
        mine, beat = bidding.user_offer(self.lg, self.p), bidding.beaten(self.lg, self.p)
        if beat:
            rival = bidding.best_rival(self.lg, self.p)[0]
            return (f"the {self.lg.teams[rival['club']].name} offer {money(rival['apy'])} a year for {rival['years']} yr. "
                    f"About <b>{money(beat)}</b> beats it")
        text = f"{n} in, the best at about {money(about)} a year" if n else "nobody else is in on him"
        return text + (f" · your offer: {money(mine['apy'])}" if mine else "")

    def _fill(self, terms):
        self.salary.setValue(round(terms["apy"] / 1e6, 2))
        self.years.setValue(terms["years"])
        self.bonus.setValue(round(terms["bonus"] / 1e6, 2))
        self.guar.setValue(round(terms["guaranteed"] / 1e6, 2))

    def _values(self):
        sal = int(self.salary.value() * 1e6)
        yrs = self.years.value()
        bonus = int(self.bonus.value() * 1e6)
        guar = max(bonus, int(self.guar.value() * 1e6))
        return sal, yrs, bonus, guar

    def _update(self, *_):
        sal, yrs, bonus, guar = self._values()
        total = sal * yrs
        dead = bonus + max(0, guar - bonus)
        self.summary.setText(f"Total value {money(total)} · {guar / max(1, total) * 100:.0f}% guaranteed · "
                             f"cap hit {money(sal)} a year · releasing him next year would leave about "
                             f"{money(int(bonus / yrs * (yrs - 1) + max(0, guar - bonus - (sal - bonus / yrs))))} "
                             f"of dead money.")

    def _apply_counter(self):
        if self.counter:
            self._fill(self.counter)

    def _submit(self):
        import negotiation as nego
        sal, yrs, bonus, guar = self._values()
        team = self.lg.user_team
        cap = self.lg.salary_cap
        space = team.cap_space(cap) + (self.p.salary if self.resign else 0) - bidding.promised(self.lg, but=self.p)
        if settings["hard_cap"] and sal > space:
            self.hint.setText(f"✖ Not enough cap space ({money(space)} available).")
            self.hint.setStyleSheet(f"color: {T('warn')};")
            return
        others = sum(p is not self.p for p, _b in bidding.user_offers(self.lg))
        if not self.resign and fa.active_count(team) + others >= fa.roster_limit(self.lg):
            self.hint.setText(f"✖ Your roster is full ({fa.roster_limit(self.lg)} max). Release someone first.")
            self.hint.setStyleSheet(f"color: {T('warn')};")
            return
        result, msg, counter = nego.respond(self.lg, team, self.p, sal, yrs, bonus, guar, self.resign, self.mood)
        self.counter = counter
        self.use_counter.setEnabled(counter is not None)
        if result == "accept":
            if self.resign:
                fa.resign(self.lg, team, self.p, sal, yrs, bonus, guar)
            elif self.sheet:
                import tenders
                msg = tenders.offer_sheet(self.lg, team, self.p, sal, yrs, bonus, guar)[1]
            elif self.contested:
                signed, msg = bidding.submit(self.lg, self.p, sal, yrs, bonus, guar)
                info(self, "Deal done" if signed else "Offer made", msg)
                self.accept()
                return
            else:
                fa.sign(self.lg, team, self.p, sal, yrs, bonus=bonus, guaranteed=guar)
            info(self, "Deal done", msg)
            self.accept()
            return
        self.hint.setText(("✖ " if result == "walk" else "↔ ") + msg)
        self.hint.setStyleSheet(f"color: {T('bad') if result == 'walk' else T('warn')};")


class KeepDialog(BaseDialog):
    """Ways to keep a player short of a new deal: tags, tenders and the fifth-year option, with their prices."""

    def __init__(self, main, player, title="Keep "):
        super().__init__(main, title + player.name, 660, 420)
        self.p, self.lg = player, main.lg
        self.rules = self._rules()
        team = self.lg.user_team
        self.root.addWidget(h_label(player.name, "h2"))
        sub = QLabel(f"{player.position} · Age {player.age} · {ovr_text(player.ovr)} · {player.years_pro} seasons · "
                     f"now {money(player.salary)} · market value {money(market_value(player, self.lg.salary_cap))}")
        sub.setObjectName("sub")
        self.root.addWidget(sub)
        self.buttons = {}
        for o in self.rules[0](self.lg, team, player):
            row = QHBoxLayout()
            col = QVBoxLayout()
            col.addWidget(label(o["label"] + (f"  ·  {money(o['price'])}" if o["price"] else ""), "strong"))
            text = label(o["text"] if o["ok"] else o["why"], "sub")
            text.setWordWrap(True)
            col.addWidget(text)
            row.addLayout(col, 1)
            b = QPushButton("Choose")
            b.setEnabled(o["ok"])
            b.clicked.connect(lambda _=False, a=o["action"]: self._choose(a))
            self.buttons[o["action"]] = b
            row.addWidget(b)
            self.root.addLayout(row)
        self.root.addStretch(1)
        btns = QHBoxLayout()
        btns.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        btns.addWidget(close)
        self.root.addLayout(btns)

    def _rules(self):
        import tenders
        return tenders.options, tenders.run

    def _choose(self, action):
        ok, msg = self.rules[1](self.lg, self.lg.user_team, self.p, action)
        info(self, "Contract", msg)
        if ok:
            self.accept()


class CapMoveDialog(KeepDialog):
    """Restructure or release a player, with what each does to this season's cap and the next."""

    def __init__(self, main, player):
        super().__init__(main, player, "Cap moves: ")

    def _rules(self):
        import capplan
        return capplan.money_options, capplan.run_option


# ── Team view ─────────────────────────────────────────────────────────────────

class CompareDialog(BaseDialog):
    """Two players side by side: ratings, contract, this season and every attribute that matters."""

    def __init__(self, main, p, other=None):
        super().__init__(main, f"Compare — {p.name}", 820, 720)
        self.lg = main.lg
        self.p = p
        lg = self.lg
        top = QHBoxLayout()
        top.addWidget(h_label(f"{p.position} {p.name}", "h2"))
        top.addWidget(QLabel("vs"))
        self.pick = QComboBox()
        self.cands = self._candidates()
        for c in self.cands:
            where = c.team or "FA"
            self.pick.addItem(f"{c.position} {c.name} ({where}, {c.age})", c.id)
        top.addWidget(self.pick, 1)
        self.root.addLayout(top)
        self.table = DataTable(["", p.name, "Other", "Edge"], stretch=0, sortable=False)
        self.root.addWidget(self.table, 1)
        self.pick.currentIndexChanged.connect(lambda _i: self._fill())
        if other is not None and other.id in [c.id for c in self.cands]:
            self.pick.setCurrentIndex([c.id for c in self.cands].index(other.id))
        self._fill()
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        self.root.addLayout(row)

    def _candidates(self):
        lg, p = self.lg, self.p
        out = []
        user = lg.user_team
        if user is not None:
            out += sorted((x for x in user.roster if x.position == p.position and x is not p), key=lambda x: -x.ca)
        out += [lg.find_player(i) for i in (getattr(lg, "shortlist", None) or [])]
        same = sorted((x for x in lg.all_players(include_fa=True) if x.position == p.position and x is not p),
                      key=lambda x: -x.ca)
        out += same[:25]
        seen, res = set(), []
        for x in out:
            if x is not None and x is not p and x.id not in seen:
                seen.add(x.id)
                res.append(x)
        return res

    def _view(self, x):
        lg = self.lg
        scouting = lg.user_team.scouting if lg.user_team else 10
        mine = x.team == lg.user_abbr
        ovr = x.ovr if mine else x.scouted_ovr(scouting)
        return ovr, x.shown_pot(scouting)

    def _fill(self):
        from ratings import POSITION_WEIGHTS
        lg, p = self.lg, self.p
        if not self.cands:
            self.table.set_rows([["No one to compare with", "", "", ""]])
            return
        o = self.cands[max(0, self.pick.currentIndex())]
        self.table.setHorizontalHeaderLabels(["", p.name, o.name, "Edge"])
        rows = []

        def line(label, a, b, better="high", fmt=str):
            edge = ""
            if better != "none" and isinstance(a, (int, float)) and isinstance(b, (int, float)) and a != b:
                win = (a > b) if better == "high" else (a < b)
                edge = cell(p.name.split()[-1] if win else o.name.split()[-1],
                            color=T("good") if win else T("bad"))
            rows.append([label, fmt(a), fmt(b), edge])
        pa, ph = self._view(p)
        oa, oh = self._view(o)
        line("Overall", pa, oa)
        line("Potential", ph, oh)
        line("Age", p.age, o.age, "low")
        line("Salary", p.salary, o.salary, "low", lambda v: money(v) if v else "—")
        line("Years left", p.contract_years, o.contract_years, "none")
        line("Development", p.development_stage(), o.development_stage())
        line("Development speed", speed_word(p, lg.user_team) or "—", speed_word(o, lg.user_team) or "—")
        line("Trend", dev.trend(p, lg.year)[0], dev.trend(o, lg.year)[0])
        sp, so = p.season_stats, o.season_stats
        line("This season", summary_line(sp, p.position) or "—", summary_line(so, o.position) or "—")
        from grades import grade_of
        gp, go = grade_of(sp), grade_of(so)
        if gp is not None or go is not None:
            line("Season grade", round(gp, 1) if gp else 0, round(go, 1) if go else 0)
        weights = POSITION_WEIGHTS.get(p.position, {})
        for attr, w in sorted(weights.items(), key=lambda kv: -kv[1]):
            if w <= 0:
                continue
            line(ATTRIBUTES[attr][0], p.skill(attr), o.skill(attr))
        self.table.set_rows(rows)


# ── Settings ──────────────────────────────────────────────────────────────────

def note_label(text):
    w = label(text, "sub")
    w.setWordWrap(True)
    return w


def label(text, name):
    lab = QLabel(text)
    lab.setObjectName(name)
    return lab


class SettingSlider(QSlider):
    """The wheel scrolls the page: it never changes a setting the mouse happens to pass over."""

    def wheelEvent(self, event):
        event.ignore()


class SettingChoice(QComboBox):

    def wheelEvent(self, event):
        event.ignore()


class SettingsDialog(BaseDialog):
    """Every setting with what it does written under its name. Nothing changes before Save."""

    CONTROL_W = 400

    def __init__(self, main):
        super().__init__(main, "Settings", 1080, 760)
        self.controls, self.tips, self.start, self.show_value = {}, {}, {}, {}
        lg = main.lg
        self.root.addWidget(h_label("Settings", "h1"))
        note = QLabel("Display and Game settings count everywhere. The other tabs are the starting values for careers you "
                      "begin from now on: each career keeps its own, which you change from inside it."
                      if lg is None else
                      "Display and Game settings count everywhere. The other tabs belong to this career and are saved "
                      "with it. To change what new careers start with, open Settings from the main menu.")
        note.setObjectName("sub")
        note.setWordWrap(True)
        self.root.addWidget(note)
        self.readings, self.readings_when = league_readings(lg)
        self.tabs = QTabWidget()
        for group in SETTING_GROUPS:
            self.tabs.addTab(self._page(group), group)
        self.root.addWidget(self.tabs, 1)
        row = QHBoxLayout()
        reset = QPushButton("Reset This Tab")
        reset.setObjectName("ghost")
        reset.setToolTip("Puts every setting in the open tab back to its default. Nothing is kept until you save.")
        reset.clicked.connect(lambda _c=False: self._reset(SETTING_GROUPS[self.tabs.currentIndex()]))
        row.addWidget(reset)
        row.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        ok = QPushButton("Save Settings")
        ok.setObjectName("primary")
        ok.clicked.connect(self._save)
        row.addWidget(ok)
        self.root.addLayout(row)

    def _page(self, group):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(8, 4, 14, 8)
        lay.setSpacing(0)
        for key, spec in SPEC.items():
            if spec[1] != group:
                continue
            if key in SETTING_SECTIONS:
                lay.addSpacing(10)
                lay.addWidget(h_label(SETTING_SECTIONS[key], "h2"))
            lay.addWidget(self._row(key))
        lay.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        return scroll

    def _row(self, key):
        """The name and what it does on the left, the control and what it leads to on the right."""
        _default, _group, name, kind, extra = SPEC[key]
        desc = SETTING_DESC.get(key, "")
        reading = setting_reading(key, self.readings, self.readings_when, detail=True)
        self.tips[key] = f"{desc}\n{reading}" if reading else desc
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 7, 0, 7)
        lay.setSpacing(24)
        words = QVBoxLayout()
        words.setSpacing(1)
        words.addWidget(label(name, "strong"))
        text = label(desc, "muted")
        text.setWordWrap(True)
        words.addWidget(text)
        lay.addLayout(words, 1)
        side = QWidget()
        side.setFixedWidth(self.CONTROL_W)
        right = QVBoxLayout(side)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(1)
        right.addWidget(self._control(key, kind, extra))
        short = setting_reading(key, self.readings, self.readings_when)
        if short:
            under = label(short, "muted")
            under.setWordWrap(True)
            under.setToolTip(reading)
            right.addWidget(under)
        right.addStretch(1)
        lay.addWidget(side)
        return row

    def _now(self, key):
        """The value in force: a running career's cap has grown since the setting was made."""
        lg = self.main.lg
        return lg.salary_cap if key == "salary_cap" and lg is not None else settings[key]

    def _control(self, key, kind, extra):
        val = self._now(key)
        if kind == "bool":
            w = QCheckBox()
            w.toggled.connect(lambda on, w=w: w.setText("On" if on else "Off"))
            w.setText("On" if val else "Off")
            w.setChecked(bool(val))
            self.controls[key] = ("bool", w)
        elif kind == "choice":
            w = SettingChoice()
            for opt in extra:
                w.addItem(opt.capitalize(), opt)
            w.setCurrentIndex(max(0, list(extra).index(val) if val in extra else 0))
            self.controls[key] = ("choice", w)
        else:
            w = self._slider(key, kind, extra, val)
        self.start[key] = self._position(key)
        return w

    def _slider(self, key, kind, extra, val):
        lo, hi, step = extra
        hi = max(hi, -(-val // step) * step)         # a cap that has outgrown the scale stretches it
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        slider = SettingSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, int(round((hi - lo) / step)))
        slider.setValue(int(round((val - lo) / step)))
        first = slider.value()
        lab = QLabel()
        lab.setFixedWidth(126)

        def show(pos):
            v = val if pos == first else lo + pos * step        # untouched, it shows the exact value
            text = value_text(key, v)
            changed = key != "salary_cap" and text != value_text(key, SPEC[key][0])
            lab.setText(f"<b style='color:{accent()}'>{text}</b>" if changed else text)
        slider.valueChanged.connect(show)
        show(first)
        lab.setToolTip(f"Default: {value_text(key, SPEC[key][0])}")
        lay.addWidget(slider, 1)
        lay.addWidget(lab)
        self.controls[key] = ("slider", slider, lo, step, kind)
        return box

    def _position(self, key):
        kind, w = self.controls[key][:2]
        return w.isChecked() if kind == "bool" else w.currentIndex() if kind == "choice" else w.value()

    def _value(self, key):
        spec = self.controls[key]
        if spec[0] == "bool":
            return spec[1].isChecked()
        if spec[0] == "choice":
            return spec[1].currentData()
        _, slider, lo, step, kind = spec
        v = lo + slider.value() * step
        return int(round(v)) if kind == "int" else round(v, 4)

    def _reset(self, group):
        """Back to the defaults on screen only. A running career's cap stays: it has grown with the years."""
        for key, (default, g, _name, kind, extra) in SPEC.items():
            if g != group or (key == "salary_cap" and self.main.lg is not None):
                continue
            w = self.controls[key][1]
            if kind == "bool":
                w.setChecked(default)
            elif kind == "choice":
                w.setCurrentIndex(extra.index(default))
            else:
                w.setValue(int(round((default - extra[0]) / extra[2])))

    def _save(self):
        lg = self.main.lg
        changed = [k for k in self.controls if self._position(k) != self.start[k]]
        for key in changed:
            old, value = settings[key], self._value(key)
            settings.set(key, value)
            if lg is None:
                continue
            if key == "salary_cap":
                lg.salary_cap = value
            elif key == "ai_personality_strength":
                import front_office
                front_office.rescale_personalities(lg, old, value)
            elif key == "sim_stop_offer" and getattr(lg, "vacation_prefs", None):
                lg.vacation_prefs = {**lg.vacation_prefs, "trades": "stop" if value else "reject"}
        settings.save()
        if "window_mode" in changed:
            set_window_mode(self.main)
        self.main.apply_theme()
        self.accept()


# ── Fired ─────────────────────────────────────────────────────────────────────

class JobOffersDialog(QDialog):
    """You've been fired: pick a new job (or walk away)."""

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        lg = main.lg
        self.setWindowTitle("You're fired")
        self.resize(640, 420)
        lay = QVBoxLayout(self)
        lay.addWidget(h_label("Your time is up", "h1"))
        txt = QLabel((getattr(lg, "gm_review", None) or ("", False))[0] or "The owner has let you go.")
        txt.setWordWrap(True)
        lay.addWidget(txt)
        lay.addWidget(QLabel("These clubs want to interview you:"))
        self.table = DataTable(["Team", "Record", "Overall", "Owner patience"], stretch=0)
        rows, keys = [], []
        for abbr in lg.gm.get("offers", []):
            t = lg.teams[abbr]
            rec = lg.standings.get(abbr)
            ov = lg.team_rating(t)
            rows.append([t.full_name, rec.wlt() if rec else "", team_ovr_cell(ov),
                         getattr(getattr(t, "owner", None), "patience", 10)])
            keys.append(abbr)
        self.table.set_rows(rows, keys)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        quit_btn = QPushButton("Walk Away")
        quit_btn.clicked.connect(self.reject)
        row.addWidget(quit_btn)
        take = QPushButton("Take the Job")
        take.setObjectName("primary")
        take.clicked.connect(self._take)
        row.addWidget(take)
        lay.addLayout(row)
        self.choice = None

    def _take(self):
        abbr = self.table.selected_key()
        if not abbr:
            return
        import staff as staff_mod
        staff_mod.take_job(self.main.lg, abbr)
        self.choice = abbr
        self.accept()


# ── Vacation mode: the staff runs the club during a multi-week sim ────────────

class VacationDialog(BaseDialog):
    """Before a multi-week sim: does the staff run the club, and what happens to trade offers?"""

    def __init__(self, main, label, season=False):
        super().__init__(main, "While You're Away", 620, 320)
        import vacation
        lg = main.lg
        self.root.addWidget(h_label(label, "h2"))
        pick = vacation.prefs(lg, settings["sim_stop_offer"])
        self.staff = QCheckBox("Let my head coach and staff run the club")
        self.staff.setChecked(bool(pick["staff"]))
        self.root.addWidget(self.staff)
        note = QLabel("They set the depth chart each week (injuries, form on tape, players coming back), pick "
                      "the game-day inactives, use injured reserve and the practice squad, and sign a "
                      "replacement when a starter is out for weeks and the street has someone clearly "
                      "better than the backup, releasing a depth player if they need the spot. Your game plan, tactics, injury policy, contracts and plans "
                      "stay yours, and players you locked on the depth chart keep their places. When you come back you get a summary, and you can go back to your own "
                      "depth chart.")
        note.setWordWrap(True)
        note.setObjectName("sub")
        self.root.addWidget(note)
        row = QHBoxLayout()
        row.addWidget(QLabel("Trade offers:"))
        self.trades = QComboBox()
        for key, text in vacation.TRADE_CHOICES.items():
            if season and key == "stop":
                continue                     # a season sim never stops for an offer
            self.trades.addItem(text, key)
        want = pick["trades"] if not (season and pick["trades"] == "stop") else "reject"
        self.trades.setCurrentIndex(max(0, self.trades.findData(want)))
        row.addWidget(self.trades, 1)
        self.root.addLayout(row)
        tnote = QLabel("Your staff accept only offers that bring back clearly more value than they give up "
                       "(more still for a starter), never one for your starting quarterback.")
        tnote.setWordWrap(True)
        tnote.setObjectName("muted")
        self.root.addWidget(tnote)
        self.root.addStretch(1)
        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        btns.addWidget(cancel)
        go = QPushButton("Start Sim")
        go.setObjectName("primary")
        go.clicked.connect(self.accept)
        btns.addWidget(go)
        self.root.addLayout(btns)

    def choice(self):
        return {"staff": self.staff.isChecked(), "trades": self.trades.currentData() or "reject"}


class VacationSummaryDialog(BaseDialog):
    """Back from a multi-week sim: what the staff did, and the way back to your own depth chart."""

    def __init__(self, main, summary):
        super().__init__(main, "Welcome Back", 680, 560)
        import vacation
        self.lg = main.lg
        self.root.addWidget(h_label("While you were away", "h2"))
        body = QLabel("<br>".join(line.replace("  ", "&nbsp;&nbsp;&nbsp;&nbsp;", 1) if line.startswith("  ")
                                  else f"<b>{line}</b>" if line.endswith(":") else line
                                  for line in vacation.summary_text(summary)))
        body.setTextFormat(Qt.TextFormat.RichText)
        body.setWordWrap(True)
        body.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        self.root.addWidget(scroll, 1)
        btns = QHBoxLayout()
        self.restore = QPushButton("Go Back to My Depth Chart")
        self.restore.setToolTip("Your depth chart and inactive list as they were when the sim started. "
                                "Otherwise the staff's chart stays.")
        if not summary.get("saved"):           # never setVisible(True) before it has a parent: a flash window
            self.restore.hide()
        self.restore.clicked.connect(self._restore)
        btns.addWidget(self.restore)
        btns.addStretch(1)
        ok = QPushButton("Keep the Staff's Chart" if summary.get("saved") else "OK")
        ok.setObjectName("primary")
        ok.clicked.connect(self.accept)
        btns.addWidget(ok)
        self.root.addLayout(btns)

    def _restore(self):
        import vacation
        vacation.restore_chart(self.lg)
        self.accept()
