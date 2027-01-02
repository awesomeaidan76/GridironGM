"""
ui_live.py — watch a game unfold play by play.

The match engine records the game state after every snap (field position,
down & distance, score, win probability and momentum). This window replays
those snaps at a speed you choose: the play drawn on the field, both teams'
calls, the drive, running team totals (live_stats.py) and the play feed. Win
probability is only for the coaches' decisions and is never shown.
"""
import re
from types import SimpleNamespace

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (QDialog, QFrame, QGridLayout, QHBoxLayout, QPushButton, QScrollArea, QSlider,
                             QTabWidget, QVBoxLayout, QWidget)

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


SLOT_POSITION = {"X": "WR", "Z": "WR", "SL": "WR", "SL2": "WR", "TE": "TE", "TE2": "TE", "TE3": "TE",
                 "RB": "RB", "FB": "FB"}


def slot_position(slot, d):
    """The position a formation spot is filled by, as the man on it is listed (a fullback spot in
    20 personnel is a second back)."""
    man = (d.get("names") or {}).get(slot)
    if man and len(man) > 2:
        return man[2]
    if slot == "FB" and str(d.get("pers", "")) == "20":
        return "RB"
    return SLOT_POSITION.get(slot, slot[:2])


def match_side(d, text):
    """The diagram on the side of the field the play-by-play names (the engine draws a side at random)."""
    import playbook as pb
    side = re.search(r"\b(?:pass|rush)\b.*?\b(left|right)\b(?= to | for |,|$| incomplete| \((?:keep|pitch|jet give)\))", text)
    if not side:
        return d
    sign = -1 if side.group(1) == "left" else 1
    if d.get("run"):
        return dict(d, dir=-sign if "(keep)" in text else sign)      # a kept option goes away from the back
    slot, form = d.get("target"), pb.FORMATIONS.get(d.get("form"))
    if not form or slot not in form["slots"]:
        return d
    mir = -1 if d.get("mirror") else 1
    x, y = form["slots"][slot]
    route = d.get("routes", {}).get(slot)

    def caught(x0):
        pts = pb.route_points((x0, y), route) if route and route != "block" else []
        return PlayView._point_at_depth(None, pts or [(x0, y)], d.get("air", 5))[0] * sign

    if x == 0:                                   # a back straight behind the passer can go out either side
        return dict(d, aim=max((0.01, -0.01), key=caught))
    return dict(d, mirror=not d.get("mirror")) if caught(x * mir) < -1 else d


def defense_men(d):
    """Where the defense lines up, one spot a man: [(label, x, y, jersey number)].

    The playbook's alignment places the secondary. Up front it assumes three linemen or four, so the
    front is laid out here from the men on the field: edge players outside, linebackers walked up when
    the front needs them. Older saves have no names and use the playbook's spots as they are."""
    import playbook as pb
    spots = pb.defense_alignment(d.get("front", "4-3"), d.get("n_lb", 2), d.get("n_cb", 2), d.get("n_s", 2),
                                 d.get("cov", "Cover 3"))
    short = {"EDGE": "ED", "DT": "DL"}
    names = d.get("dfn")
    if not names:
        return [(short.get(r, r), x, y, "") for r, x, y in spots]
    line, backers = list(names["DL"]), list(names["LB"])
    three = any(r == "EDGE" for r, _x, _y in spots)
    xs = sorted(x for r, x, _y in spots if r in ("DL", "EDGE"))
    out = []
    need = max(0, (5 if three and len(line) < 4 else 4) - len(line))
    walked, backers = backers[len(backers) - need:] if need else [], backers[:len(backers) - need]
    n = len(line) + len(walked)
    if n != len(xs):                             # a man fewer or more than the drawn front: even it out
        wide = xs[-1]
        xs = [-wide + 2 * wide * i / (n - 1) for i in range(n)] if n > 1 else [0.0]
    ends = walked + [m for m in line if m[2] == "EDGE"]
    inside = [m for m in line if m[2] != "EDGE"]
    men = ends[:1] + inside + ends[1:2] if len(ends) < 3 else ends[:1] + inside + ends[2:] + ends[1:2]
    for x, m in zip(xs, men):
        out.append(("ED" if m in ends else "DL", x, 1.1, m[0]))
    lb_x = {1: [0], 2: [-3, 3], 3: [-4.5, 0, 4.5], 4: [-6, -2, 2, 6]}.get(len(backers))
    for i, m in enumerate(backers):
        out.append(("LB", lb_x[i] if lb_x else 3.0 * (i - (len(backers) - 1) / 2), 5, m[0]))
    for unit in ("CB", "S"):
        places = [(x, y) for r, x, y in spots if r == unit]
        for i, m in enumerate(names[unit]):
            x, y = places[i] if i < len(places) else (6.0 * (i - len(places)), 10)
            out.append((unit, x, y, m[0]))
    deepest = 110 - d.get("los", 25) - 1.5       # nobody lines up past the end line
    return [(r, x, min(y, deepest), n) for r, x, y, n in out]


class PlayView(QWidget):
    """
    The current play drawn on the field: the formation, every route or block,
    the defensive shell, the ball's path and the result. The offense moves up
    the screen. One yard is the same length across and up the field, and the
    camera frames the players in the play, so the men are drawn to the scale
    of the field (a man is about a yard and a half wide on his token).
    """
    SIDELINE = 26.65                 # half the width of the field, in yards
    BACK = 11.0                      # most yards ever shown behind the line of scrimmage
    MIN_DEPTH = 25.0                 # fewest yards ever shown, from behind the backs to past the safeties

    def __init__(self, parent=None):
        super().__init__(parent)
        self.diag = None
        self.off = self.dfn = None
        self.t = 1.0
        self.seconds = PACE[4] * DRAWN          # how long the play takes to unfold
        self.view = (24.0, -9.0)                # half width and back edge of the camera's frame at the snap
        self.scale, self.y0 = 20.0, -9.0
        self.setMinimumHeight(300)
        self.anim = QTimer(self)
        self.anim.timeout.connect(self._frame)

    def set_play(self, diag, off_team, def_team, animate=True):
        self.diag, self.off, self.dfn = diag, off_team, def_team
        self.view = self._framing(diag)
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
    @staticmethod
    def _framing(d):
        """The camera's frame at the snap: every man as he lines up, sideline to sideline if the
        widest of them needs it, and a few yards behind the deepest back."""
        import playbook as pb
        if not d:
            return (24.0, -9.0)
        form = pb.FORMATIONS.get(d.get("form"), pb.FORMATIONS["Gun Doubles"])
        pts = list(form["slots"].values()) + [(0.0, form["qb"])] + list(pb.OL.values())
        pts += [(x, y) for _r, x, y, _n in defense_men(d)]
        half = max(15.0, min(PlayView.SIDELINE + 0.8, max(abs(x) for x, _y in pts) + 2.6))
        back = max(-PlayView.BACK, min(y for _x, y in pts) - 2.6)
        return half, back

    def _fit(self, ball_y=None):
        """Yards to pixels, the same scale both ways. The camera holds the formation and moves
        up the field with the ball once it gets past the top third of the picture."""
        half, back = self.view
        w, h = self.width(), self.height()
        self.scale = max(4.0, min(w / (2 * half), h / self.MIN_DEPTH))
        seen = h / self.scale
        self.y0 = back
        if ball_y is not None:
            self.y0 = max(back, ball_y - 0.66 * seen)
        self.top = self.y0 + seen                 # the farthest yard on screen

    def _pt(self, x, y):
        return QPointF(self.width() / 2.0 + x * self.scale, self.height() - (y - self.y0) * self.scale)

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

    @staticmethod
    def _cut(pts, end):
        """A route as far as the catch."""
        for i in range(len(pts) - 1):
            low, high = sorted((pts[i][1], pts[i + 1][1]))
            if low <= end[1] <= high:
                return pts[:i + 1] + [end]
        return pts

    def _track(self, d, slots, qb_xy, far):
        """Where the ball goes, in yards: the carrier's path or the throw and the run after the catch."""
        import playbook as pb
        t, out = self.t, {"run": None, "throw": None, "yac": None, "ball": None, "man": None}
        target, carrier, routes = d.get("target"), d.get("carrier"), d.get("routes", {})
        if d.get("run"):
            start = qb_xy if carrier == "QB" else slots.get(carrier, (0.0, -7.0))
            path = pb.RUN_PATHS.get(d["run"], pb.RUN_PATHS["inside zone"])
            dr = d.get("dir", 1)
            pts = [(start[0] + dx * dr, start[1] + dy) for dx, dy in path]
            last = pts[-1]
            pts[-1] = (last[0], max(min(d.get("yards", 0), far), -6))   # the path ends at the actual gain
            out["run"] = self._path_upto(pts, t)
            out["ball"] = out["man"] = out["run"][-1]
            return out
        if target and target in slots and routes.get(target) not in (None, "block"):
            pts = pb.route_points(slots[target], routes[target])
            catch = self._point_at_depth(pts, d.get("air", 5))
            if not d.get("sack"):                # he runs his route and gets to the ball as it does
                out["man"] = self._path_upto(self._cut(pts, catch), min(1.0, t / 0.85))[-1]
            if t > 0.55 and not d.get("sack"):
                k = min(1.0, (t - 0.55) / 0.3)
                bx = qb_xy[0] + (catch[0] - qb_xy[0]) * k
                by = qb_xy[1] + (catch[1] - qb_xy[1]) * k
                out["throw"] = (qb_xy, (bx, by))
                out["ball"] = (bx, by)
                if k >= 1.0 and not d.get("inc") and not d.get("to"):
                    end = (catch[0], max(catch[1], min(d.get("yards", 0), far)))
                    yac = self._path_upto([catch, end], min(1.0, (t - 0.85) / 0.15))
                    out["yac"] = (yac[0], yac[-1])
                    out["ball"] = out["man"] = yac[-1]
        if d.get("sack"):
            out["ball"] = (qb_xy[0], qb_xy[1] - 2 * t)
        return out

    def paintEvent(self, event):
        import playbook as pb
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        d = self.diag
        track = None
        if d is not None:
            form = pb.FORMATIONS.get(d.get("form"), pb.FORMATIONS["Gun Doubles"])
            mir = -1 if d.get("mirror") else 1
            slots = {k: (x * mir, y) for k, (x, y) in form["slots"].items()}
            if d.get("aim") and d.get("target") in slots:
                slots[d["target"]] = (d["aim"], slots[d["target"]][1])
            qb_xy = (0.0, min(form["qb"], -2.6))     # under center: clear of the center's token
            if "RB" in slots and abs(slots["RB"][0]) < 2.1 and abs(slots["RB"][1] - qb_xy[1]) < 1.7:
                slots["RB"] = (2.1 if slots["RB"][0] > 0 else -2.1, slots["RB"][1])     # beside the passer
            mo = d.get("motion")
            snap_slots = dict(slots)
            if mo and mo.get("slot") in slots and self.t >= 0.3:
                snap_slots[mo["slot"]] = pb.motion_points(slots[mo["slot"]], mo.get("kind"))[1]
                mx, my = snap_slots[mo["slot"]]
                if abs(mx) < 6.2 and my > -2.2:
                    snap_slots[mo["slot"]] = (mx, -2.2)      # behind the line, not on top of a lineman
            far = 110 - d.get("los", 25) - 1      # never past the back of the end zone
            track = self._track(d, snap_slots, qb_xy, far)
        self._fit(track["ball"][1] if track and track["ball"] else None)
        w, h, s = self.width(), self.height(), self.scale
        los = d.get("los", 25) if d else 25
        side = self.SIDELINE
        left, right = self._pt(-side, 0).x(), self._pt(side, 0).x()
        # Out of bounds, then the field between the sidelines in 10-yard stripes
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(T("turf")).darker(135)))
        p.drawRect(QRectF(0, 0, w, h))
        p.setBrush(QBrush(QColor(T("turf"))))
        p.drawRect(QRectF(left, 0, right - left, h))
        lo, hi = int(self.y0) - 1, int(self.top) + 2
        for yd in range(lo, hi):
            absolute = los + yd
            if absolute % 10 == 0 and 0 <= absolute < 100:
                top, bottom = self._pt(0, yd + 5).y(), self._pt(0, yd).y()
                p.fillRect(QRectF(left, top, right - left, bottom - top), QColor(T("turf_alt")))
        # End zone past the goal line, and out of bounds past the end line
        def end_zone(team):
            c = QColor(team.colors[0]) if team else QColor(255, 255, 255)
            c.setAlpha(90)
            return c

        if -los > self.y0:                            # the offense's own
            gy = self._pt(0, -los).y()
            p.fillRect(QRectF(left, gy, right - left, h - gy), end_zone(self.off))
        goal = 100 - los
        end_y = -1.0                                  # the end line's height on screen (off the top: -1)
        if goal < self.top:
            gy = self._pt(0, goal).y()
            end_y = self._pt(0, goal + 10).y()
            p.fillRect(QRectF(left, max(0.0, end_y), right - left, gy - max(0.0, end_y)), end_zone(self.dfn))
            if end_y > 0:
                p.fillRect(QRectF(0, 0, w, end_y), QColor(T("turf")).darker(135))
        # Yard lines every 5, numbers every 10 on both sides
        num_f = QFont(display_name())
        num_f.setPixelSize(max(12, int(s * 1.9)))
        num_f.setBold(True)
        p.setFont(num_f)
        for yd in range(lo, hi):
            absolute = los + yd
            if absolute % 5 != 0 or not 0 <= absolute <= 100:
                continue
            a, b = self._pt(-side, yd), self._pt(side, yd)
            p.setPen(QPen(QColor(255, 255, 255, 220 if absolute in (0, 100) else 140 if absolute % 10 == 0 else 80),
                          3 if absolute in (0, 100) else 1.4))
            p.drawLine(a, b)
            if absolute % 10 == 0 and 0 < absolute < 100:
                num = absolute if absolute <= 50 else 100 - absolute
                p.setPen(QColor(255, 255, 255, 120))
                for x in (-side + 9, side - 9):
                    c = self._pt(x, yd)
                    p.drawText(QRectF(c.x() - 2.2 * s, c.y() - 2.4 * s, 4.4 * s, 2.2 * s),
                               int(ALIGN_CENTER.value), str(num))
        # Hashes and sideline marks every yard, then the sidelines
        p.setPen(QPen(QColor(255, 255, 255, 95), 1.2))
        for yd in range(lo, hi):
            if not 0 < los + yd < 100:
                continue
            for hx in (-3.08, 3.08, -side + 0.4, side - 0.4):
                c = self._pt(hx, yd)
                p.drawLine(QPointF(c.x() - 0.33 * s, c.y()), QPointF(c.x() + 0.33 * s, c.y()))
        p.setPen(QPen(QColor(255, 255, 255, 230), max(2.0, s * 0.18)))
        top_y = max(0.0, end_y)
        p.drawLine(QPointF(left, top_y), QPointF(left, h))
        p.drawLine(QPointF(right, top_y), QPointF(right, h))
        if end_y > 0:
            p.drawLine(QPointF(left, end_y), QPointF(right, end_y))
        # Line of scrimmage
        p.setPen(QPen(QColor("#4ea8ff"), 2))
        p.drawLine(self._pt(-side, 0), self._pt(side, 0))
        if d is None:
            p.setPen(QColor(255, 255, 255, 200))
            p.setFont(QFont())
            p.drawText(QRectF(0, 0, w, h), int(ALIGN_CENTER.value), "Play diagrams appear here")
            p.end()
            return
        off_col, def_col = QColor("#1f6feb"), QColor("#d1242f")
        if self.off and self.dfn:
            off_col = QColor(self.off.colors[0])
            def_col = QColor(next((c for c in self.dfn.colors if _apart(c, self.off.colors[0])), "#d8dee6"))
        ring = QColor("#ffffff")

        # Defense
        cov = d.get("cov", "Cover 3")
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
            p.save()
            p.setClipRect(QRectF(0, top_y, w, h - top_y))      # zones end at the end line
            for x1, x2 in widths:
                a, b = self._pt(x1 + 0.5, 30), self._pt(x2 - 0.5, 14)
                p.drawRoundedRect(QRectF(a, b), 8, 8)
            p.restore()
        big = max(9.0, min(30.0, s * 0.78))      # a token is about a yard and a half across
        tag_f = QFont()
        tag_f.setPixelSize(max(9, int(big * 0.78)))
        tag_f.setBold(True)
        num_f = QFont()
        num_f.setPixelSize(max(8, int(big * 0.62)))
        num_f.setBold(True)

        t = self.t
        target = d.get("target")
        carrier = d.get("carrier")
        routes = d.get("routes", {})
        # Offensive line blocks
        if d.get("run"):
            p.setPen(QPen(QColor("#ffffff"), 1.5))
            for x, y in pb.OL.values():
                tip = self._pt(x + 0.8 * d.get("dir", 1), y + 2.2 * min(1.0, t * 2))
                p.drawLine(self._pt(x, y), tip)
        # Pre-snap motion (dashed), then the man runs his route from where he was at the snap
        if mo and mo.get("slot") in slots:
            mpts, _at_snap = pb.motion_points(slots[mo["slot"]], mo.get("kind"))
            show = self._path_upto(mpts, min(1.0, t * 3.0))
            pen = QPen(QColor("#9fd3ff"), 1.6)
            pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            for i in range(len(show) - 1):
                p.drawLine(self._pt(*show[i]), self._pt(*show[i + 1]))
        slots = snap_slots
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
        # The ball: the carrier's path, or the throw and the run after the catch
        ball = track["ball"]
        gold = QPen(QColor("#f5d90a"), 3)
        if track["run"]:
            p.setPen(gold)
            run = track["run"]
            for i in range(len(run) - 1):
                p.drawLine(self._pt(*run[i]), self._pt(*run[i + 1]))
        if track["throw"]:
            pen = QPen(QColor(255, 255, 255, 220), 1.5)
            pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(self._pt(*track["throw"][0]), self._pt(*track["throw"][1]))
        if track["yac"]:
            p.setPen(gold)
            p.drawLine(self._pt(*track["yac"][0]), self._pt(*track["yac"][1]))
        # The defense: squares, with their position and number
        for role, x, y, num in defense_men(d):
            c = self._pt(x, y)
            p.setPen(QPen(QColor("#10141a"), 1.5))
            p.setBrush(QBrush(def_col))
            p.drawRoundedRect(QRectF(c.x() - big, c.y() - big * 0.9, 2 * big, 1.8 * big), 3, 3)
            p.setPen(QColor(on_color(def_col)))
            p.setFont(tag_f)
            p.drawText(QRectF(c.x() - big, c.y() - big, 2 * big, 2 * big), int(ALIGN_CENTER.value),
                       role)
            self._number(p, c, big, num, num_f, above=True)
        # The offense: circles, with their position and number
        names = d.get("names", {})
        line = d.get("oln") or []
        mover = carrier if d.get("run") else target
        if track["man"] and mover == "QB":
            qb_xy = track["man"]
        elif track["man"] and mover in slots:
            slots[mover] = track["man"]
        men = [(pos, xy, (line[i][0] if i < len(line) else "")) for i, (pos, xy) in enumerate(pb.OL.items())]
        men += [(slot_position(slot, d), xy, (names.get(slot) or ("",))[0]) for slot, xy in slots.items()]
        men.append(("QB", qb_xy, (d.get("qbn") or ("",))[0]))
        for pos, xy, num in men:
            c = self._pt(*xy)
            p.setPen(QPen(ring, 2))
            p.setBrush(QBrush(off_col))
            p.drawEllipse(c, big, big)
            p.setPen(QColor(on_color(off_col)))
            p.setFont(tag_f)
            p.drawText(QRectF(c.x() - big, c.y() - big, 2 * big, 2 * big), int(ALIGN_CENTER.value), pos)
            self._number(p, c, big, num, num_f, above=False)
        # Ball
        if ball is not None:
            c = self._pt(*ball)
            if track["man"] == ball:             # tucked at his side, his position still readable
                c = QPointF(c.x() + big * 0.95, c.y() - big * 0.45)
            p.setPen(QPen(QColor("#ffffff"), 1))
            p.setBrush(QBrush(QColor("#7a4a22")))
            p.drawEllipse(c, max(5.0, s * 0.42), max(3.5, s * 0.28))
            if t >= 1.0:
                who = names.get(carrier if d.get("run") else target)
                if d.get("run") and carrier == "QB" and d.get("qbn"):
                    who = d["qbn"][:2]
                self._callout(p, d, c, who)
        p.end()

    @staticmethod
    def _number(p, c, big, num, font, above):
        """A man's jersey number on a small dark tag under his token (over it for the defense)."""
        if num in (None, ""):
            return
        p.setFont(font)
        text = str(num)
        wide = QFontMetrics(font).horizontalAdvance(text) + 6
        tall = font.pixelSize() + 3
        y = c.y() - big - tall + 1 if above else c.y() + big - 1
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(16, 20, 26, 205)))
        box = QRectF(c.x() - wide / 2, y, wide, tall)
        p.drawRoundedRect(box, 2, 2)
        p.setPen(QColor("#ffffff"))
        p.drawText(box, int(ALIGN_CENTER.value), text)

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


FINAL_PAUSE_MS = 2500                    # how long the final score stays up before the box score opens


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
        self.show_box = False                 # read by the window: open the Game Center when the match is over
        self.closed = False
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
            left.addWidget(self._lineup())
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
        side = min(410, self.width() * 29 // 100)
        self.side.setFixedWidth(side)
        # A broadcast picture, wider than tall: about 25 yards up the field at the scale that fits
        # the field's width, and the room under it goes to who is on the field
        self.playview.setMaximumHeight(max(300, (self.width() - side) * 52 // 100))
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
        if live_stats.has_tape(self.res):
            self.box_btn.setToolTip("This game's box score and team stats so far. The match waits while you look.")
        else:                                # an older save or a CPU game: only the final box score was kept
            self.box_btn.setToolTip("This game was recorded without a running box score: finish the match "
                                    "to see the final one")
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
            card.setStyleSheet(f"QFrame#decision {{ background: {T('bg2')}; border: none; border-radius: 0; "
                               f"border-left: 4px solid {team.colors[0]}; }}")
            who.setText(f"{team.abbr} {'offense' if side == 'off' else 'defense'}")
            big.set_text(play)
            small.set_text(line)

    def _lineup(self):
        """Who is on the field for this snap: the offense and the defense, eleven a side."""
        box, lay = panel("On the field", margins=(12, 7, 12, 8))
        self.lineup_form = label("", "muted")
        lay.itemAt(0).layout().addWidget(self.lineup_form)
        grid = QGridLayout()
        grid.setHorizontalSpacing(3)
        grid.setVerticalSpacing(3)
        self.lineup = {}
        for r, side in enumerate(("off", "def")):
            cells = []
            for c in range(11):
                cell = QFrame()
                cell.setObjectName("decision")
                col = QVBoxLayout(cell)
                col.setContentsMargins(6, 2, 4, 3)
                col.setSpacing(0)
                pos, name = ShortLabel("", "muted"), ShortLabel("", "strong")
                col.addWidget(pos)
                col.addWidget(name)
                grid.addWidget(cell, r, c)
                cells.append((cell, pos, name))
            self.lineup[side] = cells
        for c in range(11):
            grid.setColumnStretch(c, 1)
        lay.addLayout(grid)
        return box

    def _show_lineup(self, d, off, dfn):
        import playbook as pb
        form = pb.FORMATIONS.get(d.get("form"), pb.FORMATIONS["Gun Doubles"])
        mir = -1 if d.get("mirror") else 1
        names = d.get("names", {})
        backs = [s for s in form["slots"] if s in ("RB", "FB")]
        wide = sorted((s for s in form["slots"] if s not in backs), key=lambda s: form["slots"][s][0] * mir)
        men = [("QB", d.get("qbn"))]
        men += [(slot_position(s, d), names.get(s)) for s in backs + wide]
        line = d.get("oln") or []
        men += [(pos, line[i] if i < len(line) else None) for i, pos in enumerate(pb.OL)]
        them = []
        for unit in ("DL", "LB", "CB", "S"):
            them += [(man[2] if len(man) > 2 else unit, man) for man in (d.get("dfn") or {}).get(unit, [])]
        self.lineup_form.setText(f"{d.get('pers', '')} personnel" if d.get("pers") else "")
        for side, team, rows in (("off", off, men), ("def", dfn, them)):
            for i, (cell, pos, name) in enumerate(self.lineup[side]):
                spot, man = rows[i] if i < len(rows) else ("", None)
                cell.setStyleSheet(f"QFrame#decision {{ background: {T('bg2')}; border: none; border-radius: 0; "
                                   f"border-left: 3px solid {team.colors[0]}; }}")
                shown = man[2] if man and len(man) > 2 else spot
                pos.set_text(f"{shown} {man[0]}" if man else shown)
                full = man[1] if man else ""
                if self.width() < 1400:
                    full = full.partition(". ")[2] or full        # narrow window: the surname alone
                name.set_text(full if man else ("—" if spot else ""))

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
        v = getattr(res, "venue", None)
        if v and v.get("label"):
            bits.append(f"{v['label']} crowd")
        if getattr(res, "officials", None):
            bits.append(f"Referee {res.officials['ref']}")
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
        """Final: play out the rest and go straight to the box score."""
        self._play_out()
        self._to_box()

    def _play_out(self):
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
        self.sit_lbl.setStyleSheet(f"background: {club_tint(side.colors[0])}; border-radius: 2px; padding: 1px 8px;")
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
        if kind == "score" or "extra point" in text:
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
            self._show_play(match_side(diag, text), sit)

    def _show_play(self, diag, situation):
        off, dfn = (self.home, self.away) if diag.get("home") else (self.away, self.home)
        self.playview.set_play(diag, off, dfn, animate=not self.game_over)
        self._show_calls(diag, off, dfn, situation)
        self._show_lineup(diag, off, dfn)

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
                          ("EXTRA POINT IS GOOD", "Extra point"),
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
        # A match that runs to its end goes on to the box score once the final score has been seen
        QTimer.singleShot(FINAL_PAUSE_MS, self._to_box)

    def _to_box(self):
        if self.game_over and not self.show_box and not self.closed:
            self.show_box = True
            self.accept()

    def open_box(self):
        """The box score as it stands at this play, over the match (which waits). A game kept without a running
        box score is played out and opened in the Game Center instead."""
        if self.game_over or not live_stats.has_tape(self.res):
            self.skip()
            return
        running = self.timer.isActive()
        self.timer.stop()
        LiveBoxDialog(self).exec()
        if running and not self.game_over:
            self._wait()

    def done(self, r):
        self.closed = True
        self.timer.stop()
        self.playview.anim.stop()
        super().done(r)


class LiveBoxDialog(QDialog):
    """The watched game's box score and team stats as they stood after the play just shown."""

    def __init__(self, live):
        super().__init__(live)
        from ui_screens_league import box_tables, team_stats_page     # (that module imports this one)
        res = live.res
        players, teams = live_stats.box_at(res, live.i)
        g = SimpleNamespace(home=res.home, away=res.away, player_meta=res.player_meta,
                            player_stats=players, team_stats=teams)
        self.setObjectName("menu")
        q, clock = res.plays[live.i - 1][:2] if live.i else ("", "")
        when = f"after {q} {clock}" if live.i else "before the kickoff"
        hs, as_ = live.score_lbl[res.home].text(), live.score_lbl[res.away].text()
        self.setWindowTitle(f"Box score {when}")
        self.resize(max(980, live.width() * 85 // 100), max(620, live.height() * 85 // 100))
        root = QVBoxLayout(self)
        root.setContentsMargins(GAP, GAP, GAP, GAP)
        root.setSpacing(GAP)
        head = QHBoxLayout()
        head.addWidget(label(f"{res.away} {as_} - {hs} {res.home}", "h2"))
        head.addWidget(label(f"Box score {when}", "muted"))
        head.addStretch(1)
        back = QPushButton("Back to Match")
        back.setObjectName("primary")
        back.clicked.connect(self.accept)
        head.addWidget(back)
        root.addLayout(head)
        tabs = self.tabs = QTabWidget()
        tabs.addTab(box_tables(live.main, g, open_players=False), "Box Score")
        tabs.addTab(team_stats_page(g), "Team Stats")
        root.addWidget(tabs, 1)
