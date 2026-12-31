"""
ui_live.py — watch a game unfold play by play.

The match engine records the game state after every snap (field position,
down & distance, score, win probability and momentum). This window replays
those snaps at a speed you choose: the play drawn on the field, both teams'
calls, the drive, running team totals (live_stats.py) and the play feed. Win
probability is only for the coaches' decisions and is never shown.
"""
import re

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (QDialog, QFrame, QGridLayout, QHBoxLayout, QPushButton, QScrollArea, QSlider,
                             QVBoxLayout, QWidget)

import live_stats
import weather as wx
from settings import settings
from ui_menu import ShortLabel, label, panel
from ui_theme import GAP, T, accent, club_tint, contrast, display_name
from ui_widgets import ALIGN_CENTER, ALIGN_RIGHT, TeamBadge, filter_chips

PACE = [9.0, 7.8, 6.8, 5.9, 5.0, 4.3, 3.6, 3.0, 2.4, 1.8]   # seconds a play at speeds 1 to 10
DRAWN = 0.55                    # share of that time the play takes to unfold; the rest is for reading the result
FRAME = 30                      # milliseconds between two frames of a play


def has_live_data(res):
    states = getattr(res, "states", None)
    return bool(states) and len(states) == len(res.plays)


def on_color(color):
    """Black or white, whichever reads better on a club's color."""
    c = QColor(color).name()
    return max(("#ffffff", "#10141a"), key=lambda t: contrast(c, t))


def _apart(a, b):
    """Two club colors that can't be mistaken for each other on the field."""
    a, b = QColor(a), QColor(b)
    return abs(a.red() - b.red()) + abs(a.green() - b.green()) + abs(a.blue() - b.blue()) > 130


class FieldWidget(QWidget):
    """A 100-yard field. The home team defends the left end zone."""

    def __init__(self, home, away, parent=None):
        super().__init__(parent)
        self.home, self.away = home, away
        self.ball = None           # absolute 0..100 from the left goal line
        self.first = None
        self.drive_start = None
        self.home_ball = True
        self.setMinimumHeight(56)

    def set_state(self, ball, first, drive_start, home_ball):
        self.ball, self.first, self.drive_start, self.home_ball = ball, first, drive_start, home_ball
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        ez = w * 0.075
        field_w = w - 2 * ez

        def X(yd):
            return ez + field_w * yd / 100.0

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(T("turf"))))
        p.drawRect(QRectF(0, 0, w, h))
        for i in range(10):
            if i % 2 == 0:
                p.setBrush(QBrush(QColor(T("turf_alt"))))
                p.drawRect(QRectF(X(i * 10), 0, field_w / 10.0, h))
        # End zones
        p.setBrush(QBrush(QColor(self.home.colors[0])))
        p.drawRect(QRectF(0, 0, ez, h))
        p.setBrush(QBrush(QColor(self.away.colors[0])))
        p.drawRect(QRectF(w - ez, 0, ez, h))
        p.setPen(QColor("#ffffff"))
        f = QFont()
        f.setBold(True)
        f.setPointSize(9)
        p.setFont(f)
        p.save()
        p.translate(ez / 2, h / 2)
        p.rotate(-90)
        p.drawText(QRectF(-h / 2, -ez / 2, h, ez), int(ALIGN_CENTER.value), self.home.abbr)
        p.restore()
        p.save()
        p.translate(w - ez / 2, h / 2)
        p.rotate(90)
        p.drawText(QRectF(-h / 2, -ez / 2, h, ez), int(ALIGN_CENTER.value), self.away.abbr)
        p.restore()
        # Yard lines and numbers
        line = QPen(QColor(255, 255, 255, 150))
        line.setWidth(1)
        f.setPointSize(8)
        p.setFont(f)
        for yd in range(5, 100, 5):
            p.setPen(line)
            p.drawLine(QPointF(X(yd), 0), QPointF(X(yd), h))
            if yd % 10 == 0 and h >= 90:
                num = yd if yd <= 50 else 100 - yd
                p.setPen(QColor(255, 255, 255, 190))
                p.drawText(QRectF(X(yd) - 14, h - 18, 28, 14), int(ALIGN_CENTER.value), str(num))
        if self.ball is None:
            p.end()
            return
        # Drive start, first-down line, ball
        if self.drive_start is not None:
            pen = QPen(QColor(255, 255, 255, 90))
            pen.setWidth(4)
            p.setPen(pen)
            y = h * (0.42 if h >= 90 else 0.5)
            p.drawLine(QPointF(X(self.drive_start), y), QPointF(X(self.ball), y))
        if self.first is not None and 0 < self.first < 100:
            pen = QPen(QColor("#f5d90a"))
            pen.setWidth(3)
            p.setPen(pen)
            p.drawLine(QPointF(X(self.first), 4), QPointF(X(self.first), h - 4))
        pen = QPen(QColor("#4ea8ff"))
        pen.setWidth(2)
        p.setPen(pen)
        p.drawLine(QPointF(X(self.ball), 4), QPointF(X(self.ball), h - 4))
        team = self.home if self.home_ball else self.away
        p.setPen(QPen(QColor("#ffffff"), 2))
        p.setBrush(QBrush(QColor("#7a4a22")))
        cx, cy = X(self.ball), h * (0.42 if h >= 90 else 0.5)
        p.drawEllipse(QPointF(cx, cy), 9, 6)
        # Direction arrow
        d = 1 if self.home_ball else -1
        p.setBrush(QBrush(QColor(team.colors[0])))
        path = QPainterPath()
        path.moveTo(QPointF(cx + d * 14, cy - 6))
        path.lineTo(QPointF(cx + d * 24, cy))
        path.lineTo(QPointF(cx + d * 14, cy + 6))
        path.closeSubpath()
        p.drawPath(path)
        p.end()


class PlayView(QWidget):
    """
    The current play drawn on a zoomed slice of the field: the formation,
    every route or block, the defensive shell, the ball's path and the result.
    The offense moves up the screen.
    """
    BACK, DOWN = 11.0, 30.0          # yards shown behind / beyond the line of scrimmage

    def __init__(self, parent=None):
        super().__init__(parent)
        self.diag = None
        self.off = self.dfn = None
        self.t = 1.0
        self.seconds = PACE[4] * DRAWN          # how long the play takes to unfold
        self.setMinimumHeight(300)
        self.anim = QTimer(self)
        self.anim.timeout.connect(self._frame)

    def set_play(self, diag, off_team, def_team, animate=True):
        self.diag, self.off, self.dfn = diag, off_team, def_team
        self.t = 0.0 if animate else 1.0
        if animate:
            self.anim.start(FRAME)
        self.update()

    def clear(self):
        self.diag = None
        self.anim.stop()
        self.update()

    def _frame(self):
        self.t = min(1.0, self.t + FRAME / 1000 / self.seconds)
        if self.t >= 1.0:
            self.anim.stop()
        self.update()

    # geometry
    def _pt(self, x, y):
        w, h = self.width(), self.height()
        sx = w / 56.0
        sy = h / (self.BACK + self.DOWN)
        return QPointF(w / 2.0 + x * sx, h - (y + self.BACK) * sy)

    def _path_upto(self, pts, frac):
        """Points along a polyline up to a fraction of its length."""
        if len(pts) < 2:
            return pts
        seg = [((pts[i + 1][0] - pts[i][0]) ** 2 + (pts[i + 1][1] - pts[i][1]) ** 2) ** 0.5
               for i in range(len(pts) - 1)]
        total = sum(seg) or 1.0
        goal = total * frac
        out = [pts[0]]
        run = 0.0
        for i, L in enumerate(seg):
            if run + L >= goal:
                k = (goal - run) / L if L else 0.0
                out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k,
                            pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k))
                return out
            out.append(pts[i + 1])
            run += L
        return out

    def _point_at_depth(self, pts, depth):
        """First point along a route that reaches a given depth (or the last point)."""
        for i in range(len(pts) - 1):
            (x1, y1), (x2, y2) = pts[i], pts[i + 1]
            if (y1 - depth) * (y2 - depth) <= 0 and y1 != y2:
                k = (depth - y1) / (y2 - y1)
                return (x1 + (x2 - x1) * k, depth)
        return pts[-1] if pts else (0.0, depth)

    def paintEvent(self, event):
        import playbook as pb
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(T("turf"))))
        p.drawRect(QRectF(0, 0, w, h))
        d = self.diag
        los = d.get("los", 25) if d else 25
        big_f = QFont(display_name())
        big_f.setPixelSize(26)
        big_f.setBold(True)
        # Yard lines every 5 (absolute field lines relative to the line of scrimmage)
        for yd in range(-10, 35):
            absolute = los + yd
            if absolute % 5 != 0 or not 0 <= absolute <= 100:
                continue
            a, b = self._pt(-28, yd), self._pt(28, yd)
            if absolute % 10 == 0 and yd > -10:
                p.fillRect(QRectF(0, self._pt(0, yd + 5).y(), w, a.y() - self._pt(0, yd + 5).y()),
                           QColor(T("turf_alt")))
            p.setPen(QPen(QColor(255, 255, 255, 140 if absolute % 10 == 0 else 70)))
            p.drawLine(a, b)
            if absolute % 10 == 0 and 0 < absolute < 100:
                num = absolute if absolute <= 50 else 100 - absolute
                p.setFont(big_f)
                for left in (14, w - 74):
                    p.drawText(QRectF(left, a.y() - 30, 60, 28), int(ALIGN_CENTER.value), str(num))
        # Goal line / end zone
        if los + self.DOWN >= 100:
            gy = self._pt(0, 100 - los).y()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(255, 255, 255, 35)))
            p.drawRect(QRectF(0, 0, w, gy))
        # Hashes
        p.setPen(QPen(QColor(255, 255, 255, 90)))
        for yd in range(-10, 31):
            for hx in (-3.1, 3.1):
                c = self._pt(hx, yd)
                p.drawLine(QPointF(c.x() - 3, c.y()), QPointF(c.x() + 3, c.y()))
        # Line of scrimmage & line to gain
        p.setPen(QPen(QColor("#4ea8ff"), 2))
        p.drawLine(self._pt(-28, 0), self._pt(28, 0))
        if d is None:
            p.setPen(QColor(255, 255, 255, 200))
            p.drawText(QRectF(0, 0, w, h), int(ALIGN_CENTER.value), "Play diagrams appear here")
            p.end()
            return
        form = pb.FORMATIONS.get(d.get("form"), pb.FORMATIONS["Gun Doubles"])
        mir = -1 if d.get("mirror") else 1
        slots = {k: (x * mir, y) for k, (x, y) in form["slots"].items()}
        qb_xy = (0.0, form["qb"])
        off_col, def_col = QColor("#1f6feb"), QColor("#d1242f")
        if self.off and self.dfn:
            off_col = QColor(self.off.colors[0])
            def_col = QColor(next((c for c in self.dfn.colors if _apart(c, self.off.colors[0])), "#d8dee6"))
        ring = QColor("#ffffff")

        # Defense
        cov = d.get("cov", "Cover 3")
        n_cb, n_s, n_lb = d.get("n_cb", 2), d.get("n_s", 2), d.get("n_lb", 2)
        spots = pb.defense_alignment(d.get("front", "4-3"), n_lb, n_cb, n_s, cov)
        man, deep = pb.COVERAGES.get(cov, (False, 2, ""))[:2]
        if not man and self.t > 0.15:
            zc = QColor(def_col)
            zc.setAlpha(45)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(zc))
            widths = {1: [(-26, 26)], 2: [(-26, 0), (0, 26)]}.get(deep, [])
            if cov.startswith("Cover 3") or cov in ("Fire Zone", "Cover 9") or deep == 3:
                widths = [(-26, -9), (-9, 9), (9, 26)]
            elif cov in ("Cover 4", "Cover 6", "Prevent"):
                widths = [(-26, -13), (-13, 0), (0, 13), (13, 26)]
            for x1, x2 in widths:
                a, b = self._pt(x1 + 0.5, 30), self._pt(x2 - 0.5, 14)
                p.drawRoundedRect(QRectF(a, b), 8, 8)
        big = max(8.0, min(13.0, w / 62.0))         # half the size of a man on the field
        f = QFont()
        f.setPixelSize(int(big * 0.95))
        f.setBold(True)
        p.setFont(f)

        t = self.t
        target = d.get("target")
        carrier = d.get("carrier")
        routes = d.get("routes", {})
        # Offensive line
        p.setPen(QPen(QColor("#ffffff"), 1.5))
        p.setBrush(QBrush(off_col))
        for x, y in pb.OL.values():
            c = self._pt(x, y)
            p.drawEllipse(c, big * 0.8, big * 0.8)
            if d.get("run"):
                tip = self._pt(x + 0.8 * d.get("dir", 1), y + 2.2 * min(1.0, t * 2))
                p.drawLine(c, tip)
        # Pre-snap motion (dashed), then the man runs his route from where he was at the snap
        mo = d.get("motion")
        if mo and mo.get("slot") in slots:
            mpts, at_snap = pb.motion_points(slots[mo["slot"]], mo.get("kind"))
            show = self._path_upto(mpts, min(1.0, t * 3.0))
            pen = QPen(QColor("#9fd3ff"), 1.6)
            pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            for i in range(len(show) - 1):
                p.drawLine(self._pt(*show[i]), self._pt(*show[i + 1]))
            if t >= 0.3:
                slots[mo["slot"]] = at_snap
        # Routes
        for slot, xy in slots.items():
            rt = routes.get(slot)
            if not rt or rt == "block" or d.get("run"):
                continue
            pts = pb.route_points(xy, rt)
            if len(pts) < 2:
                continue
            show = self._path_upto(pts, min(1.0, t * 1.4))
            hl = slot == target
            pen = QPen(QColor("#f5d90a") if hl else QColor(255, 255, 255, 190), 3 if hl else 1.6)
            p.setPen(pen)
            for i in range(len(show) - 1):
                p.drawLine(self._pt(*show[i]), self._pt(*show[i + 1]))
            if t >= 0.7:
                self._arrow(p, pts[-2], pts[-1], pen.color())
        # Run path
        if d.get("run"):
            start = qb_xy if carrier == "QB" else slots.get(carrier, (0.0, -7.0))
            path = pb.RUN_PATHS.get(d["run"], pb.RUN_PATHS["inside zone"])
            dr = d.get("dir", 1)
            pts = [(start[0] + dx * dr, start[1] + dy) for dx, dy in path]
            # Stretch the end of the path to the actual gain
            gain = d.get("yards", 0)
            last = pts[-1]
            pts[-1] = (last[0], max(min(gain, self.DOWN - 1), -6))
            show = self._path_upto(pts, t)
            p.setPen(QPen(QColor("#f5d90a"), 3))
            for i in range(len(show) - 1):
                p.drawLine(self._pt(*show[i]), self._pt(*show[i + 1]))
            ball = show[-1]
        else:
            ball = None
            if target and target in slots and routes.get(target) not in (None, "block"):
                pts = pb.route_points(slots[target], routes[target])
                catch = self._point_at_depth(pts, d.get("air", 5))
                if t > 0.55 and not d.get("sack"):
                    k = min(1.0, (t - 0.55) / 0.3)
                    bx = qb_xy[0] + (catch[0] - qb_xy[0]) * k
                    by = qb_xy[1] + (catch[1] - qb_xy[1]) * k
                    pen = QPen(QColor(255, 255, 255, 220), 1.5)
                    pen.setStyle(Qt.PenStyle.DashLine)
                    p.setPen(pen)
                    p.drawLine(self._pt(*qb_xy), self._pt(bx, by))
                    ball = (bx, by)
                    if k >= 1.0 and not d.get("inc") and not d.get("to"):
                        end = (catch[0], max(catch[1], min(d.get("yards", 0), self.DOWN - 1)))
                        yac = self._path_upto([catch, end], min(1.0, (t - 0.85) / 0.15))
                        p.setPen(QPen(QColor("#f5d90a"), 3))
                        p.drawLine(self._pt(*yac[0]), self._pt(*yac[-1]))
                        ball = yac[-1]
            if d.get("sack"):
                ball = (qb_xy[0], qb_xy[1] - 2 * t)
        for role, x, y in spots:
            c = self._pt(x, y)
            p.setPen(QPen(QColor("#10141a"), 1.5))
            p.setBrush(QBrush(def_col))
            p.drawRoundedRect(QRectF(c.x() - big, c.y() - big * 0.9, 2 * big, 1.8 * big), 3, 3)
            p.setPen(QColor(on_color(def_col)))
            p.drawText(QRectF(c.x() - big, c.y() - big, 2 * big, 2 * big), int(ALIGN_CENTER.value),
                       {"EDGE": "ED"}.get(role, role))
        # Skill players and QB
        names = d.get("names", {})
        f.setPixelSize(int(big))
        p.setFont(f)
        for slot, xy in list(slots.items()) + [("QB", qb_xy)]:
            c = self._pt(*xy)
            p.setPen(QPen(ring, 2))
            p.setBrush(QBrush(off_col))
            p.drawEllipse(c, big, big)
            num = names.get(slot, ("", ""))[0]
            p.setPen(QColor(on_color(off_col)))
            p.drawText(QRectF(c.x() - big, c.y() - big, 2 * big, 2 * big), int(ALIGN_CENTER.value), str(num or slot[:2]))
        # Ball
        if ball is not None:
            c = self._pt(*ball)
            p.setPen(QPen(QColor("#ffffff"), 1))
            p.setBrush(QBrush(QColor("#7a4a22")))
            p.drawEllipse(c, 5, 3.5)
            if t >= 1.0:
                self._callout(p, d, c, names.get(carrier if d.get("run") else target))
        p.end()

    def _callout(self, p, d, at, who):
        """The man who had the ball and how the yards came, beside the end of the play."""
        if d.get("sack") or d.get("inc") or d.get("to") or not who:
            return
        yards, air = d.get("yards", 0), d.get("air")
        if d.get("run") or air is None:
            how = f"{yards:+d} yard{'' if abs(yards) == 1 else 's'}"
        else:
            how = f"{round(air)} in the air, {yards - round(air)} after catch"
        name_f, how_f = QFont(), QFont()
        name_f.setPixelSize(13)
        name_f.setBold(True)
        how_f.setPixelSize(12)
        wide = max(QFontMetrics(name_f).horizontalAdvance(str(who[1])),
                   QFontMetrics(how_f).horizontalAdvance(how)) + 20
        x = at.x() + 14 if at.x() + 14 + wide < self.width() else at.x() - 14 - wide
        y = max(6.0, at.y() - 48)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(20, 25, 32, 225)))
        p.drawRoundedRect(QRectF(x, y, wide, 40), 4, 4)
        p.setPen(QColor("#ffffff"))
        p.setFont(name_f)
        p.drawText(QPointF(x + 10, y + 17), str(who[1]))
        p.setPen(QColor("#c9d1da"))
        p.setFont(how_f)
        p.drawText(QPointF(x + 10, y + 33), how)

    def _arrow(self, p, a, b, color):
        import math
        pa, pb_ = self._pt(*a), self._pt(*b)
        ang = math.atan2(pb_.y() - pa.y(), pb_.x() - pa.x())
        path = QPainterPath()
        path.moveTo(pb_)
        path.lineTo(QPointF(pb_.x() - 8 * math.cos(ang - 0.45), pb_.y() - 8 * math.sin(ang - 0.45)))
        path.lineTo(QPointF(pb_.x() - 8 * math.cos(ang + 0.45), pb_.y() - 8 * math.sin(ang + 0.45)))
        path.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(color))
        p.drawPath(path)


class MomentumBar(QWidget):
    """Centered meter: fills toward whichever side owns the momentum."""

    def __init__(self, home, away, parent=None):
        super().__init__(parent)
        self.home, self.away = home, away
        self.value = 0.0
        self.setMinimumHeight(14)

    def set_value(self, v):
        self.value = max(-1.0, min(1.0, v))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(T("border_soft"))))
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        mid = w / 2.0
        span = abs(self.value) * mid
        if span > 1:
            team = self.home if self.value > 0 else self.away
            p.setBrush(QBrush(QColor(team.colors[0])))
            # Home owns the left half of the meter, matching the field
            x = mid - span if self.value > 0 else mid
            p.drawRoundedRect(QRectF(x, 0, span, h), h / 2, h / 2)
        p.setBrush(QBrush(QColor(T("text"))))
        p.drawRect(QRectF(mid - 1, 0, 2, h))
        p.end()


class FeedRow(QFrame):
    """One line of the play feed: the situation, what happened and the yards."""

    def __init__(self, play):
        super().__init__()
        quarter, clock, club, situation, text, kind = play
        up = text.upper()
        bad = "INTERCEPTED" in up or "FUMBLE, REC" in up
        color = accent() if kind == "score" else T("bad") if bad else T("warn") if "INJURY" in up else None
        self.setObjectName("feedrow")
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 5, 12, 6)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label(f"{quarter} {clock} · {club}" + (f" · {situation}" if situation else ""), "muted"))
        yards = live_stats.gain(text)
        if yards is not None:
            text = re.sub(r" for -?\d+( yards?)?(?=$|,| \()", "", text, count=1)
        words = label(text, "sub" if kind == "note" else "strong", color)
        words.setWordWrap(True)
        col.addWidget(words)
        row.addLayout(col, 1)
        if yards is not None:
            row.addWidget(label(f"{yards:+d}", "h2", color or (T("bad") if yards < 0 else None)))


SHOW = [("all", "All plays"), ("key", "Key plays"), ("score", "Scores")]
TOTALS = [("Total yards", lambda t: t["rush"] + t["pass"]),
          ("Yards per play", lambda t: f"{(t['rush'] + t['pass']) / max(1, t['plays']):.1f}"),
          ("Passing yards", lambda t: t["pass"]), ("Rushing yards", lambda t: t["rush"]),
          ("3rd down", lambda t: f"{t['third_made']}/{t['third']}"), ("Turnovers", lambda t: t["turnovers"]),
          ("Penalties", lambda t: t["penalties"])]


class LiveGameDialog(QDialog):
    def __init__(self, main, res, parent=None):
        super().__init__(parent or main)
        self.main = main
        self.lg = main.lg
        self.res = res
        self.home = self.lg.teams[res.home]
        self.away = self.lg.teams[res.away]
        self.i = 0
        self.n = len(res.plays)
        self.drive_start = None
        self.drive_plays = 0
        self.last_poss = None
        self.game_over = False
        self.totals = live_stats.start(res.home, res.away)
        self.show_mode = "all"
        self.setObjectName("menu")
        self.setWindowTitle(f"{res.away} @ {res.home} — {res.playoff or 'Week ' + str(res.week)}")
        self.resize(max(1180, main.width()), max(700, main.height()))
        self.setMinimumSize(1080, 660)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(1)
        root.addWidget(self._board())
        body = QHBoxLayout()
        body.setSpacing(1)
        left = QVBoxLayout()
        left.setSpacing(1)
        diagrams = getattr(res, "diagrams", None) or []
        self.has_diagrams = len(diagrams) == self.n and any(diagrams)
        self.playview = PlayView()
        if not self.has_diagrams:              # never setVisible(True) before it has a parent: a flash window
            self.playview.hide()
        self.field = FieldWidget(self.home, self.away)
        if self.has_diagrams:
            left.addWidget(self.playview, 1)
        else:                                # a CPU game without diagrams: the whole field instead
            self.field.setMinimumHeight(240)
            left.addWidget(self.field, 1)
        left.addWidget(self._result_strip())
        left.addWidget(self._controls())
        left.addWidget(self._totals())
        body.addLayout(left, 1)
        side = self.side = QWidget()
        side.setObjectName("lines")
        right = QVBoxLayout(side)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(1)
        if self.has_diagrams:
            right.addWidget(self._calls())
        right.addWidget(self._drive())
        right.addWidget(self._feed(), 1)
        right.addWidget(self._scoring())
        body.addWidget(side)
        root.addLayout(body, 1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._wait()

    # ── Helpers ──────────────────────────────────────────────────────────────

    def resizeEvent(self, event):
        self.side.setFixedWidth(min(390, self.width() * 29 // 100))
        super().resizeEvent(event)

    def _board(self):
        """Score, clock and situation across the top, each club's color at its end."""
        bar = QFrame()
        bar.setObjectName("panel")
        bar.setStyleSheet(f"QFrame#panel {{ border-left: 6px solid {self.away.colors[0]}; "
                          f"border-right: 6px solid {self.home.colors[0]}; }}")
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 7, 12, 7)
        row.setSpacing(12)
        where, _dot, rest = self._info_line().partition(" · ")
        about = QVBoxLayout()
        about.setSpacing(0)
        about.addStretch(1)
        about.addWidget(label(where, "strong"))
        about.addWidget(ShortLabel(rest, "muted"))
        about.addStretch(1)
        row.addLayout(about, 2)
        self.score_lbl = {}

        def club(team, side):
            names = QVBoxLayout()
            names.setSpacing(0)
            names.addStretch(1)
            align = ALIGN_RIGHT if side == "home" else None
            names.addWidget(label(team.name, "h2", align=align))
            rec = self.lg.standings.get(team.abbr)
            names.addWidget(label(rec.wlt() if rec else "", "muted", align=align))
            names.addStretch(1)
            score = label("0", "matchscore", align=ALIGN_CENTER)
            score.setMinimumWidth(64)
            self.score_lbl[team.abbr] = score
            return names, score
        names, score = club(self.away, "away")
        row.addWidget(TeamBadge(self.away, 46))
        row.addLayout(names)
        row.addWidget(score)
        mid = QVBoxLayout()
        mid.setSpacing(2)
        self.clock_lbl = label("Kickoff", "h2", align=ALIGN_CENTER)
        mid.addWidget(self.clock_lbl)
        self.sit_lbl = label("", "strong", align=ALIGN_CENTER)
        self.sit_lbl.setMinimumWidth(190)
        mid.addWidget(self.sit_lbl)
        row.addLayout(mid)
        names, score = club(self.home, "home")
        row.addWidget(score)
        row.addLayout(names)
        row.addWidget(TeamBadge(self.home, 46))
        ends = QHBoxLayout()
        ends.addStretch(1)
        self.box_btn = QPushButton("Box Score")
        self.box_btn.setToolTip("Finish the match and open it in the Game Center")
        self.box_btn.clicked.connect(self.open_box)
        ends.addWidget(self.box_btn)
        close = QPushButton("Leave Match")
        close.clicked.connect(self.accept)
        ends.addWidget(close)
        row.addLayout(ends, 2)
        return bar

    def _result_strip(self):
        """What just happened, on the color of the club with the ball."""
        self.strip = QFrame()
        self.strip.setObjectName("resultstrip")
        self.strip.setFixedHeight(46)
        row = QHBoxLayout(self.strip)
        row.setContentsMargins(14, 0, 14, 0)
        self.what_lbl = ShortLabel("The teams are ready for the kickoff.", "strong")
        row.addWidget(self.what_lbl, 1)
        self.banner = label("", "matchresult", align=ALIGN_RIGHT)
        row.addWidget(self.banner)
        self._tint_strip(self.home)
        return self.strip

    def _tint_strip(self, team):
        self.strip.setStyleSheet(f"QFrame#resultstrip {{ background: {club_tint(team.colors[0])}; "
                                 f"border-left: 5px solid {team.colors[1]}; }}")

    def _controls(self):
        bar = QFrame()
        bar.setObjectName("panel")
        ctl = QHBoxLayout(bar)
        ctl.setContentsMargins(10, 6, 10, 6)
        ctl.setSpacing(6)
        self.play_btn = QPushButton("Pause")
        self.play_btn.setObjectName("primary")
        self.play_btn.clicked.connect(self.toggle)
        ctl.addWidget(self.play_btn)
        for name, fn in (("Next Play", self.step), ("Next Drive", self.next_drive),
                         ("Next Quarter", self.next_quarter)):
            b = QPushButton(name)
            b.clicked.connect(lambda _c=False, fn=fn: fn())
            ctl.addWidget(b)
        self.skip_btn = QPushButton("Final")
        self.skip_btn.setToolTip("Skip to the end of the match")
        self.skip_btn.clicked.connect(self.skip)
        ctl.addWidget(self.skip_btn)
        ctl.addSpacing(8)
        ctl.addWidget(label("Speed", "muted"))
        self.speed = QSlider(Qt.Orientation.Horizontal)
        self.speed.setRange(1, 10)
        self.speed.setValue(int(settings["watch_speed"] or 5))
        self.speed.setMinimumWidth(60)
        self.speed.setMaximumWidth(150)
        self.speed.valueChanged.connect(self._speed_changed)
        ctl.addWidget(self.speed, 1)
        ctl.addStretch(1)
        chips, _get = filter_chips(SHOW, self._set_show)
        chips.setToolTip("Which plays the match stops for. The rest still go in the feed and the totals.")
        ctl.addWidget(chips)
        return bar

    def _set_show(self, mode):
        self.show_mode = mode

    def _totals(self):
        """Both clubs' running totals, and who has the momentum."""
        box = QWidget()
        box.setObjectName("lines")
        grid = QGridLayout(box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(1)
        self.total_lbl = []
        for i, (name, _fn) in enumerate(TOTALS):
            tile, lay = panel(margins=(12, 5, 12, 6))
            lay.setSpacing(0)
            lay.addWidget(label(name, "muted"))
            row = QHBoxLayout()
            row.setSpacing(6)
            values = []
            for team, align in ((self.away, None), (self.home, ALIGN_RIGHT)):
                if values:
                    row.addStretch(1)
                v = label("0", "h2", align=align)
                tag = label(team.abbr, "muted")
                for w in ((tag, v) if not values else (v, tag)):
                    row.addWidget(w)
                values.append(v)
            lay.addLayout(row)
            grid.addWidget(tile, i // 4, i % 4)
            self.total_lbl.append(values)
        tile, lay = panel(margins=(12, 5, 12, 6))
        lay.addWidget(label("Momentum", "muted"))
        row = QHBoxLayout()
        row.addWidget(label(self.away.abbr, "muted"))
        self.mom = MomentumBar(self.away, self.home)       # away on the left, as on the scoreboard
        row.addWidget(self.mom, 1)
        row.addWidget(label(self.home.abbr, "muted"))
        lay.addLayout(row)
        grid.addWidget(tile, 1, 3)
        for c in range(4):
            grid.setColumnStretch(c, 1)
        self._show_totals(self.totals)
        return box

    def _show_totals(self, totals):
        for (_name, fn), (away, home) in zip(TOTALS, self.total_lbl):
            away.setText(str(fn(totals[self.res.away])))
            home.setText(str(fn(totals[self.res.home])))

    def _calls(self):
        """The offense's play and the defense's answer."""
        box, lay = panel("Play call")
        self.call_down = label("", "muted")
        lay.itemAt(0).layout().addWidget(self.call_down)
        row = QHBoxLayout()
        row.setSpacing(GAP)
        self.call = {}
        for side in ("off", "def"):
            card = QFrame()
            card.setObjectName("decision")
            col = QVBoxLayout(card)
            col.setContentsMargins(10, 6, 8, 7)
            col.setSpacing(0)
            who, play, how = label("Offense" if side == "off" else "Defense", "muted"), ShortLabel("—", "h2"), \
                ShortLabel("", "sub")
            for w in (who, play, how):
                col.addWidget(w)
            row.addWidget(card, 1)
            self.call[side] = (card, who, play, how)
        lay.addLayout(row)
        return box

    def _show_calls(self, d, off, dfn, situation):
        self.call_down.setText(situation.split(" at ")[0])
        motion = d.get("motion")
        how = [d.get("form", "")] + (["play-action"] if d.get("pa") else []) + \
            ([f"{motion['kind']} motion"] if motion else [])
        call = d.get("dcall") or d.get("cov", "")
        blitz = " · blitz" if d.get("blitz") and "Blitz" not in call else ""
        name, _dot, twist = call.partition(" · ")
        for side, team, play, line in (("off", off, d.get("play", ""), " · ".join(how)),
                                       ("def", dfn, name, f"{d.get('front', '')} front{blitz}"
                                        + (f" · {twist}" if twist else ""))):
            card, who, big, small = self.call[side]
            card.setStyleSheet(f"QFrame#decision {{ background: {T('bg2')}; border: none; border-radius: 3px; "
                               f"border-left: 4px solid {team.colors[0]}; }}")
            who.setText(f"{team.abbr} {'offense' if side == 'off' else 'defense'}")
            big.set_text(play)
            small.set_text(line)

    def _drive(self):
        box, lay = panel("This drive")
        self.drive_lbl = label("", "muted")
        lay.itemAt(0).layout().addWidget(self.drive_lbl)
        if self.has_diagrams:
            self.field.setFixedHeight(56)
            lay.addWidget(self.field)
        return box

    def _feed(self):
        box, lay = panel("Play by play", margins=(0, 9, 0, 0))
        lay.itemAt(0).layout().setContentsMargins(12, 0, 12, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("feed")
        self.feed = QVBoxLayout(inner)
        self.feed.setContentsMargins(0, 0, 0, 0)
        self.feed.setSpacing(0)
        self.feed.addStretch(1)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)
        self.newest = None
        return box

    def _scoring(self):
        box, lay = panel("Scoring")
        self.scoring_lbl = label("No scoring yet.", "sub")
        self.scoring_lbl.setWordWrap(True)
        lay.addWidget(self.scoring_lbl)
        return box

    def _info_line(self):
        res = self.res
        bits = []
        if res.playoff:
            bits.append(res.playoff)
        else:
            bits.append(f"Week {res.week}")
        bits.append(f"at {self.home.city}")
        w = getattr(res, "weather", None)
        if w:
            bits.append(wx.describe(w))
        return " · ".join(bits)

    def _speed_changed(self, v):
        settings.set("watch_speed", int(v))
        if self.timer.isActive():
            self._wait()

    def toggle(self):
        if self.game_over:
            return
        if self.timer.isActive():
            self.timer.stop()
            self.play_btn.setText("Play")
        else:
            self._wait()
            self.play_btn.setText("Pause")

    def _tick(self):
        if self.i >= self.n:
            self._final()
            return
        self._skip_quiet()
        kind = self.res.plays[self.i][5] if self.i < self.n else ""
        self.step()
        if self.timer.isActive():
            self._wait(kind)

    def _wait(self, kind="play"):
        """Time until the next play: scores get longer, kickoffs and notes (nothing to watch) shorter."""
        pace = PACE[self.speed.value() - 1]
        self.playview.seconds = pace * DRAWN
        self.timer.start(int(1000 * pace * {"score": 1.4, "note": 0.5}.get(kind, 1.0)))

    def _skip_quiet(self):
        """Pass over the plays the Show choice leaves out."""
        wanted = {"key": live_stats.is_key, "score": lambda p: p[5] == "score"}.get(self.show_mode)
        while wanted and self.i < self.n and not wanted(self.res.plays[self.i]):
            self._show(self.i, quiet=True)
            self.i += 1

    def step(self):
        if self.i >= self.n:
            self._final()
            return
        self._show(self.i)
        self.i += 1
        if self.i >= self.n:
            self._final()

    def _advance_until(self, stop):
        while self.i < self.n and not stop(self.i):
            self._show(self.i, quiet=True)
            self.i += 1
        if self.i < self.n:
            self._show(self.i)
            self.i += 1
        if self.i >= self.n:
            self._final()

    def next_drive(self):
        start = self.res.states[self.i - 1][7] if self.i > 0 else None
        self._advance_until(lambda j: start is not None and self.res.states[j][7] != start)

    def next_quarter(self):
        q = self.res.plays[self.i][0] if self.i < self.n else None
        self._advance_until(lambda j: self.res.plays[j][0] != q)

    def skip(self):
        while self.i < self.n:
            self._show(self.i, quiet=True)
            self.i += 1
        self._final()

    # ── Rendering a snap ─────────────────────────────────────────────────────

    def _show(self, j, quiet=False):
        res = self.res
        q, clock, team, sit, text, kind = res.plays[j]
        # States are captured as each line is logged (before the play's result is
        # applied), so the state attached to the next line is "after this play".
        yl, down, togo, hs, as_, _wp, mom, home_ball = res.states[min(j + 1, self.n - 1)]
        self.score_lbl[res.home].setText(str(hs))
        self.score_lbl[res.away].setText(str(as_))
        self.clock_lbl.setText(f"{q}  {clock}")
        poss = res.home if home_ball else res.away
        if poss != self.last_poss:
            self.last_poss = poss
            self.drive_start = yl
            self.drive_plays = 0
        if kind == "play":
            self.drive_plays += 1
        dn = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}.get(down, "")
        goal = yl + togo >= 100
        spot = "midfield" if yl == 50 else f"{poss} {yl}" if yl < 50 else \
            f"{res.away if home_ball else res.home} {100 - yl}"
        self.sit_lbl.setText(f"{dn} & {'Goal' if goal else togo} · {spot}")
        side = self.home if home_ball else self.away
        self.sit_lbl.setStyleSheet(f"background: {club_tint(side.colors[0])}; border-radius: 3px; padding: 1px 8px;")
        absolute = yl if home_ball else 100 - yl
        first = (yl + togo) if home_ball else 100 - (yl + togo)
        start = None
        if self.drive_start is not None:
            start = self.drive_start if home_ball else 100 - self.drive_start
        self.field.set_state(absolute, None if goal else first, start, home_ball)
        self.mom.set_value(-mom / 100.0)             # the bar has the away club on its left
        gained = yl - (self.drive_start or yl)
        self.drive_lbl.setText(f"{poss} · {self.drive_plays} play"
                               f"{'s' if self.drive_plays != 1 else ''} · {gained} yards")
        live_stats.add(self.totals, res, j)
        self._show_totals(self.totals)
        before = res.plays[j - 1] if j else None
        if kind == "score" and before and text.startswith(before[4]):
            self.newest.hide()               # the score's own line repeats the play that led to it
            self.newest.deleteLater()
            self.newest = None
            sit = before[3]
        self._add_row((q, clock, team, sit, text, kind))
        if kind == "score":
            self._update_scoring(j)
        if quiet:
            return
        ball = self.home if team == res.home else self.away
        self._tint_strip(ball)
        self.what_lbl.set_text(text)
        self.banner.setText(self._result(text, kind))
        diags = getattr(res, "diagrams", None) or []
        diag = diags[j] if j < len(diags) else None
        if diag:
            self._show_play(diag, sit)

    def _show_play(self, diag, situation):
        off, dfn = (self.home, self.away) if diag.get("home") else (self.away, self.home)
        self.playview.set_play(diag, off, dfn, animate=not self.game_over)
        self._show_calls(diag, off, dfn, situation)

    def _add_row(self, play):
        """The newest play goes on top, marked until the next one."""
        if self.newest is not None:
            self.newest.setObjectName("feedrow")
            self.newest.setStyleSheet("")
        self.newest = FeedRow(play)
        self.newest.setStyleSheet(f"QFrame#feedrow {{ background: {T('hover')}; "
                                  f"border-left: 3px solid {accent()}; }}")
        self.feed.insertWidget(0, self.newest)

    @staticmethod
    def _result(text, kind):
        """The outcome in a word or two."""
        up = text.upper()
        for key, name in (("TOUCHDOWN", "Touchdown"), ("FIELD GOAL IS GOOD", "Field goal"), ("SAFETY", "Safety"),
                          ("TWO-POINT", "Two-point try"), ("INTERCEPTED", "Interception"),
                          ("FUMBLE, REC", "Fumble lost"), ("NO GOOD", "No good"), ("BLOCKED", "Blocked"),
                          ("PENALTY", "Penalty"), ("INCOMPLETE", "Incomplete"), ("BROKEN UP", "Incomplete"),
                          ("DROPPED", "Dropped"), ("BATTED", "Incomplete"), ("THROWS IT AWAY", "Incomplete")):
            if key in up:
                return name
        yards = live_stats.gain(text)
        if yards is None:
            return "Score" if kind == "score" else ""
        return ("Sack, " if "SACKED" in up else "") + f"{yards:+d} yard{'' if abs(yards) == 1 else 's'}"

    def _update_scoring(self, upto):
        lines = []
        for q, clock, team, text, h, a in self.res.scoring:
            lines.append((q, clock, team, text, h, a))
        # Only reveal scores that have happened so far
        shown = [s for s in lines if s[4] + s[5] <= int(self.score_lbl[self.res.home].text())
                 + int(self.score_lbl[self.res.away].text())]
        if not shown:
            self.scoring_lbl.setText("No scoring yet.")
            return
        self.scoring_lbl.setText("<br>".join(
            f"<b>{q} {c}</b> {t}: {txt} <span style='color:{T('muted')}'>({self.res.away} {a}-{h} "
            f"{self.res.home})</span>" for q, c, t, txt, h, a in shown[-4:]))

    def _final(self):
        if self.game_over:
            return
        self.game_over = True
        self.timer.stop()
        res = self.res
        self.score_lbl[res.home].setText(str(res.home_score))
        self.score_lbl[res.away].setText(str(res.away_score))
        self._update_scoring(self.n)
        self.clock_lbl.setText("FINAL" + (" / OT" if res.overtime else ""))
        self.sit_lbl.setText("")
        self.sit_lbl.setStyleSheet("")
        self._show_totals(live_stats.final(res))
        w = res.winner
        self._tint_strip(self.lg.teams[w] if w else self.home)
        self.what_lbl.set_text(res.summary())
        last = next((j for j in reversed(range(self.n)) if self.has_diagrams and res.diagrams[j]), None)
        if last is not None:
            self._show_play(res.diagrams[last], res.plays[last][3])
        self.banner.setText(f"{self.lg.teams[w].full_name} win" if w else "Tie game")
        self.play_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)

    def open_box(self):
        self.skip()
        self.accept()
        self.main.open_game(self.res)

    def done(self, r):
        self.timer.stop()
        self.playview.anim.stop()
        super().done(r)
