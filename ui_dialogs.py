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
import free_agency as fa
import position_fit as fit
from contracts import market_value, POSITION_MAX_SHARE
from ratings import (ATTRIBUTES, POSITIONS, POSITION_NAMES)
from glossary import SETTING_DESC, league_readings, setting_reading
from settings import settings, SPEC, GROUPS as SETTING_GROUPS
from stats import summary_line
from ui_theme import PAGE, ROW, T
from ui_widgets import (DataTable, ovr_cell, team_ovr_cell, cell, h_label, info, money, personality, speed_word)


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
        title = QLabel(f"{p.name} · {POSITION_NAMES[p.position]} · {p.ovr} OVR · Age {p.age}")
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
        self.counter = None
        team = self.lg.user_team
        cap = self.lg.salary_cap
        self.mood = 1.0 if resign else fa.mood(self.lg)
        dem = nego.demands(self.lg, team, player, resign, self.mood)
        ag = dem["agent"]
        self.root.addWidget(h_label(player.name, "h2"))
        info_lbl = QLabel(f"{player.position} · Age {player.age} · OVR {player.ovr} · "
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
        space = team.cap_space(cap) + (player.salary if resign else 0)
        grid.addRow("Your cap space:", QLabel(money(space)))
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
        self.root.addLayout(grid)
        self.summary = QLabel("")
        self.summary.setObjectName("muted")
        self.summary.setWordWrap(True)
        self.root.addWidget(self.summary)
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
        c = self.counter
        if not c:
            return
        self.salary.setValue(round(c["apy"] / 1e6, 2))
        self.years.setValue(c["years"])
        self.bonus.setValue(round(c["bonus"] / 1e6, 2))
        self.guar.setValue(round(c["guaranteed"] / 1e6, 2))

    def _submit(self):
        import negotiation as nego
        sal, yrs, bonus, guar = self._values()
        team = self.lg.user_team
        cap = self.lg.salary_cap
        space = team.cap_space(cap) + (self.p.salary if self.resign else 0)
        if settings["hard_cap"] and sal > space:
            self.hint.setText(f"✖ Not enough cap space ({money(space)} available).")
            self.hint.setStyleSheet(f"color: {T('warn')};")
            return
        if not self.resign and fa.active_count(team) >= fa.roster_limit(self.lg):
            self.hint.setText(f"✖ Your roster is full ({fa.roster_limit(self.lg)} max). Release someone first.")
            self.hint.setStyleSheet(f"color: {T('warn')};")
            return
        result, msg, counter = nego.respond(self.lg, team, self.p, sal, yrs, bonus, guar, self.resign, self.mood)
        self.counter = counter
        self.use_counter.setEnabled(counter is not None)
        if result == "accept":
            if self.resign:
                fa.resign(self.lg, team, self.p, sal, yrs, bonus, guar)
            else:
                fa.sign(self.lg, team, self.p, sal, yrs, bonus=bonus, guaranteed=guar)
            info(self, "Deal done", msg)
            self.accept()
            return
        self.hint.setText(("✖ " if result == "walk" else "↔ ") + msg)
        self.hint.setStyleSheet(f"color: {T('bad') if result == 'walk' else T('warn')};")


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
            line(ATTRIBUTES[attr][0], p.attrs.get(attr, 0), o.attrs.get(attr, 0))
        self.table.set_rows(rows)


# ── Settings ──────────────────────────────────────────────────────────────────

class SettingsDialog(BaseDialog):
    def __init__(self, main):
        super().__init__(main, "Settings", 1000, 680)
        self.controls = {}
        self.tips = {}
        self.root.addWidget(h_label("Settings", "h1"))
        note = QLabel("Match Engine, League, Development and AI settings here apply to careers you start from now "
                      "on. Each career keeps its own: change those from inside it. The realistic baseline is 1.0 "
                      "everywhere; use Reset to go back to it."
                      if main.lg is None else
                      "Match Engine, League, Development and AI settings belong to this league and are "
                      "saved with it (your other leagues keep their own). They apply from the next game "
                      "or offseason. New leagues start from the values you last saved. The realistic "
                      "baseline is 1.0 everywhere; use Reset to go back to it.")
        note.setObjectName("sub")
        note.setWordWrap(True)
        self.root.addWidget(note)
        self.readings, self.readings_when = league_readings(main.lg)
        tabs = QTabWidget()
        for group in SETTING_GROUPS:
            page = QWidget()
            form = QFormLayout(page)
            form.setContentsMargins(8, 12, 8, 8)
            form.setSpacing(ROW)
            for key, (default, g, label, kind, extra) in SPEC.items():
                if g != group:
                    continue
                ctrl = self._control(key, kind, extra)
                tip = SETTING_DESC.get(key, "")
                reading = setting_reading(key, self.readings, self.readings_when, detail=True)
                if reading:
                    tip = f"{tip}\n{reading}" if tip else reading
                lab = QLabel(label + ":")
                self.tips[key] = tip
                if tip:
                    lab.setToolTip(tip)
                    ctrl.setToolTip(tip)
                form.addRow(lab, ctrl)
            reset = QPushButton(f"Reset {group} to defaults")
            reset.setObjectName("ghost")
            reset.clicked.connect(lambda _c=False, grp=group: self._reset(grp))
            form.addRow("", reset)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            tabs.addTab(scroll, group)
        self.root.addWidget(tabs, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        ok = QPushButton("Save Settings")
        ok.setObjectName("primary")
        ok.clicked.connect(self._save)
        row.addWidget(ok)
        self.root.addLayout(row)

    def _control(self, key, kind, extra):
        val = settings[key]
        if kind == "bool":
            w = QCheckBox()
            w.setChecked(bool(val))
            self.controls[key] = ("bool", w)
            return w
        if kind == "choice":
            w = QComboBox()
            for opt in extra:
                w.addItem(opt.title() if opt.islower() else opt, opt)
            w.setCurrentIndex(max(0, list(extra).index(val) if val in extra else 0))
            self.controls[key] = ("choice", w)
            return w
        lo, hi, step = extra
        if kind == "int" and (hi - lo) / step > 400:
            w = QSpinBox()
            w.setRange(int(lo), int(hi))
            w.setSingleStep(int(step))
            w.setValue(int(val))
            w.setGroupSeparatorShown(True)
            self.controls[key] = ("spin", w)
            return w
        # Slider with live value label
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        steps = int(round((hi - lo) / step))
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, steps)
        slider.setValue(int(round((val - lo) / step)))
        lab = QLabel()
        lab.setMinimumWidth(52)

        def show(pos, lo=lo, step=step, kind=kind, lab=lab):
            v = lo + pos * step
            lab.setText(f"{int(round(v))}" if kind == "int" else f"{v:.2f}")
        slider.valueChanged.connect(show)
        show(slider.value())
        lay.addWidget(slider, 1)
        lay.addWidget(lab)
        if SPEC[key][1] == "Match Engine":
            # What the setting currently produces in this league, next to the slider
            # (a fixed-width column so every slider in the tab lines up)
            reading = setting_reading(key, self.readings, self.readings_when)
            avg = QLabel(reading.split(": ", 1)[1] if reading.startswith(self.readings_when.capitalize() + ": ")
                         and self.readings_when else reading)
            avg.setObjectName("muted")
            avg.setFixedWidth(340)
            avg.setToolTip(setting_reading(key, self.readings, self.readings_when, detail=True))
            lay.addWidget(avg)
        self.controls[key] = ("slider", slider, lo, step, kind)
        return box

    def _reset(self, group):
        settings.reset(group)
        self.main.apply_theme()
        self.accept()
        self.main.open_settings()

    def _save(self):
        for key, spec in self.controls.items():
            kind = spec[0]
            w = spec[1]
            if kind == "bool":
                settings.set(key, w.isChecked())
            elif kind == "choice":
                settings.set(key, w.currentData())
            elif kind == "spin":
                settings.set(key, w.value())
            else:
                _, slider, lo, step, k = spec
                v = lo + slider.value() * step
                settings.set(key, int(round(v)) if k == "int" else round(v, 4))
        settings.save()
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
