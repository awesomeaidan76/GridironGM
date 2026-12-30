"""
ui_art.py — club badges and faces as pictures, with room for your own. Anything in the `graphics` folder
beside the game is used instead of the drawn version:

    graphics/logos/NOL.png              a club's logo, by its three letters
    graphics/players/Landon Pierce.png  a player's picture, by name (add his number if two share a name:
                                        "Landon Pierce 62.png")
    graphics/coaches/Craig Howard.png   a coach's picture

PNG, JPG, WEBP and SVG files work. Without the pictures, or without Qt's SVG module, everything still draws.
"""
import os

from PyQt6.QtCore import QByteArray, QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                         QRadialGradient)
from PyQt6.QtWidgets import QLabel

import faces
from ui_theme import T, display_name

try:
    from PyQt6.QtSvg import QSvgRenderer
except ImportError:                       # the pictures are then plain outlines
    QSvgRenderer = None

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "graphics")
KINDS = ("logos", "players", "coaches")
TYPES = (".png", ".jpg", ".jpeg", ".webp", ".svg")
README = """Your own pictures for Gridiron GM
=================================

logos     one picture per club, named by its three letters:  NOL.png
players   one picture per player, named after him:           Landon Pierce.png
          (two players with one name: add the number)        Landon Pierce 62.png
coaches   one picture per coach:                             Craig Howard.png

PNG, JPG, WEBP and SVG files work. Square pictures look best, 256 x 256 or larger, and logos should
have a see-through background. In the game choose Game > Reload Graphics to see new files.
"""
_files = None                             # {(kind, lower-case name): path}
_cache = {}                               # finished pictures


def make_folder():
    """Create the graphics folder with its instructions, and return its path."""
    for kind in KINDS:
        os.makedirs(os.path.join(FOLDER, kind), exist_ok=True)
    path = os.path.join(FOLDER, "READ ME.txt")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(README)
    return FOLDER


def reload():
    """Forget every picture, and look in the folder again. Returns how many of your own were found."""
    global _files
    _cache.clear()
    _files = {}
    for kind in KINDS:
        try:
            names = os.listdir(os.path.join(FOLDER, kind))
        except OSError:
            continue
        for name in names:
            stem, ext = os.path.splitext(name)
            if ext.lower() in TYPES:
                _files[(kind, stem.lower())] = os.path.join(FOLDER, kind, name)
    return len(_files)


def own(kind, *names):
    """The path of your own picture under any of these names, or None."""
    if _files is None:
        reload()
    return next((_files[(kind, n.lower())] for n in names if (kind, n.lower()) in _files), None)


def _blank(size, ratio):
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(QColor(0, 0, 0, 0))
    return pm


def _own_pixmap(path, size, ratio, round_off):
    src = QPixmap(path)
    if src.isNull() or not src.width() or not src.height():
        return None                       # not a picture after all: draw the usual one
    pm = _blank(size, ratio)
    q = QPainter(pm)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    w, h = src.width(), src.height()
    if round_off:                         # faces: fill the circle, keeping the top of the picture
        clip = QPainterPath()
        clip.addEllipse(QRectF(0, 0, size, size))
        q.setClipPath(clip)
        side = min(w, h)
        q.drawPixmap(QRectF(0, 0, size, size), src, QRectF((w - side) / 2, 0, side, side))
    else:                                 # logos: the whole picture
        k = size / max(w, h)
        q.drawPixmap(QRectF((size - w * k) / 2, (size - h * k) / 2, w * k, h * k), src, QRectF(0, 0, w, h))
    q.end()
    return pm


def _cached(key, make):
    if key not in _cache:
        if len(_cache) > 3000:
            _cache.clear()
        _cache[key] = make()
    return _cache[key]


# ── Badges ────────────────────────────────────────────────────────────────────

def badge(abbr, colors, size, ratio=1.0):
    """A club's logo: yours, or a disc in its colors with its three letters."""
    def make():
        path = own("logos", abbr)
        return (path and _own_pixmap(path, size, ratio, False)) or _disc(abbr, colors, size, ratio)
    return _cached(("badge", abbr, tuple(colors), size, ratio), make)


def _disc(abbr, colors, size, ratio):
    pm = _blank(size, ratio)
    q = QPainter(pm)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    ring = max(1.0, size * 0.055)
    box = QRectF(ring / 2, ring / 2, size - ring, size - ring)
    base = QColor(colors[0])
    g = QLinearGradient(0, 0, 0, size)
    g.setColorAt(0, base.lighter(128))
    g.setColorAt(0.55, base)
    g.setColorAt(1, base.darker(118))
    q.setBrush(QBrush(g))
    q.setPen(QPen(QColor(colors[1]), ring))
    q.drawEllipse(box)
    f = QFont(display_name())
    f.setPixelSize(max(7, round(size * 0.335)))
    f.setBold(True)
    q.setFont(f)
    q.setPen(QColor("#ffffff"))
    q.drawText(QRectF(0, 0, size, size), int(Qt.AlignmentFlag.AlignCenter.value), abbr)
    q.end()
    return pm


def badge_icon(team, size=20):
    """A club's logo for a table row."""
    return _cached(("icon", team.abbr, tuple(team.colors), size),
                   lambda: QIcon(badge(team.abbr, team.colors, size, 2.0)))


# ── Faces ─────────────────────────────────────────────────────────────────────

def face(person, colors, size, ratio=1.0, coach=False):
    """A person's picture in a circle: yours, or his drawn face in the club's colors."""
    colors = tuple(colors) if colors else ("#4b5563", "#cbd5e1")
    names = [person.name]
    if not coach:
        names.insert(0, f"{person.name} {person.jersey}")

    def make():
        path = own("coaches" if coach else "players", *names)
        return (path and _own_pixmap(path, size, ratio, True)) or _portrait(person, colors, size, ratio, coach)
    return _cached(("face", faces.seed_of(person), names[0], colors, person.age, size, ratio, T("bg2")), make)


def _portrait(person, colors, size, ratio, coach):
    pm = _blank(size, ratio)
    q = QPainter(pm)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    box = QRectF(0, 0, size, size)
    clip = QPainterPath()
    clip.addEllipse(box)
    q.setClipPath(clip)
    g = QRadialGradient(QPointF(size / 2, size * 0.4), size * 0.7)
    g.setColorAt(0, QColor(T("border")))
    g.setColorAt(1, QColor(T("bg2")))
    q.fillRect(box, QBrush(g))
    if QSvgRenderer is not None:
        text = faces.svg(faces.seed_of(person), colors, person.age, faces.bulk_of(person), coach)
        QSvgRenderer(QByteArray(text.encode("utf-8"))).render(q, box)
    else:
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(QBrush(QColor(colors[0])))
        q.drawEllipse(QRectF(size * 0.1, size * 0.68, size * 0.8, size * 0.8))
        q.setBrush(QBrush(QColor(T("muted"))))
        q.drawEllipse(QRectF(size * 0.3, size * 0.18, size * 0.4, size * 0.48))
    q.end()
    return pm


def face_icon(person, team=None, size=20):
    """A person's picture for a table row."""
    colors = team.colors if team else None
    return _cached(("faceicon", faces.seed_of(person), person.name, person.age, tuple(colors or ()), size, T("bg2")),
                   lambda: QIcon(face(person, colors, size, 2.0)))


class Face(QLabel):
    """A person's picture. `team` gives the jersey its colors (None for a free agent)."""

    def __init__(self, person, team=None, size=36, coach=False):
        super().__init__()
        self.setFixedSize(size, size)
        self.setPixmap(face(person, team.colors if team else None, size, max(1.0, self.devicePixelRatioF()), coach))
