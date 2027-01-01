"""
ui_coaching.py — a head coach's standing at his club: his job security, the players' buy-in, his working
relationship with the general manager (at your club, his trust in you), who has the final say over the roster,
and recent coaching and front office events. Shown on every club's Head Coach tab and on Staff > Head Coach.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QWidget

import coaching
from glossary import RATING_DESC
from ui_menu import label
from ui_theme import T


def _tip(name):
    return dict(RATING_DESC).get(name, "")


def seat_color(team):
    h = coaching.heat(team)
    return T("bad") if h >= 70 else T("warn") if h >= 52 else T("good") if h < 35 else None


def mood_color(v, low, high):
    return T("bad") if v < low else T("good") if v >= high else None


def _meter(lay, name, state, value, color, tip):
    """A name, what the number means in words, and a slim bar (100 is always good)."""
    from ui_screens_club import _bar
    row = QHBoxLayout()
    row.setContentsMargins(0, 6, 0, 0)
    row.addWidget(label(name, "strong"))
    row.addStretch(1)
    row.addWidget(label(state, "strong", color))
    w = QWidget()
    w.setLayout(row)
    w.setToolTip(tip)
    lay.addWidget(w)
    lay.addWidget(_bar(value / 100, color or T("text2")))


def _parts(lay, parts, sign=1):
    """What the number is made of; plus is always good for the coach."""
    for _k, name, v in parts:
        v *= sign
        if abs(v) < 0.5:
            continue
        line = QHBoxLayout()
        line.setContentsMargins(12, 0, 0, 0)
        line.addWidget(label(name, "muted"))
        line.addStretch(1)
        line.addWidget(label(f"{v:+.0f}", "strong", T("good") if v >= 1 else T("bad") if v <= -1 else T("text2")))
        w = QWidget()
        w.setLayout(line)
        lay.addWidget(w)


def standing(lay, lg, team, events=6):
    """Add the coach's standing at his club to a layout."""
    coaching.ensure(lg)
    mine = team.abbr == lg.user_abbr
    c = team.coach
    if c.interim:
        note = label("Interim head coach: he took over when his predecessor was fired during the season. The club "
                     "decides after the season whether to keep him.", "sub", T("warn"))
        note.setWordWrap(True)
        lay.addWidget(note)
    h, b, w = coaching.heat(team), coaching.buy_in(team), coaching.working(team)
    _meter(lay, "Owner's view of him" if mine else "Job security", coaching.heat_label(h), 100 - h,
           seat_color(team), _tip("Job security"))
    _parts(lay, coaching.heat_factors(lg, team), sign=-1)
    _meter(lay, "Players' buy-in", coaching.buy_label(b), b, mood_color(b, 38, 62), _tip("Buy-in"))
    _parts(lay, coaching.buy_factors(lg, team))
    _meter(lay, "Trust in you" if mine else "Working with the GM", coaching.work_label(w), w,
           mood_color(w, 45, 75), _tip("Working relationship"))
    _parts(lay, coaching.work_factors(lg, team))
    if not mine:
        lay.addWidget(label(f"Final say over the roster: {team.power or 'GM-led'}", "sub"))
    if c.last_change:
        words = ", ".join(f"{k.replace('_', ' ')} {d:+d}" for k, d in c.last_change)
        lay.addWidget(label(f"Last offseason: {words}", "muted"))
    log = [e for e in reversed(team.staff_log or []) if e[0] >= lg.year - 1][:events]
    if log:
        lay.addWidget(label("Recent events", "strong"))
    for year, week, _kind, text in log:
        t = label(f"<span style='color:{T('muted')}'>{year} · {week}</span>  {text}", "sub")
        t.setTextFormat(Qt.TextFormat.RichText)
        t.setWordWrap(True)
        lay.addWidget(t)
