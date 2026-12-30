"""
Draws the game icon and the small interface icons into assets/icons (needs the real PyQt6 and Pillow).

    python tools/make_icons.py

Only needed when an icon changes; the pictures are committed.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PIL import Image  # noqa: E402
from PyQt6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PyQt6.QtGui import (QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath,  # noqa: E402
                         QPen, QPolygonF)

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "icons")
GRAY, WHITE, BLUE = "#8f9bab", "#ffffff", "#7fb2f5"
# name -> (color, box size, open or closed lines on that box)
LINES = {
    "chevron-down": (GRAY, 12, [[(2, 4), (6, 8), (10, 4)]]),
    "sort-up": (GRAY, 12, [[(2, 8), (6, 4), (10, 8)]]),
    "check": (WHITE, 12, [[(2.2, 6.4), (4.9, 9), (9.8, 3.4)]]),
    "plus": (BLUE, 20, [[(10, 3.5), (10, 16.5)], [(3.5, 10), (16.5, 10)]]),
    "folder": (BLUE, 20, [[(2.5, 16), (2.5, 4.5), (8, 4.5), (10, 7), (17.5, 7), (17.5, 16), (2.5, 16)]]),
    "sliders": (BLUE, 20, [[(2.5, 6), (10, 6)], [(14.5, 6), (17.5, 6)], [(12.2, 3.7), (14.5, 6), (12.2, 8.3),
                           (10, 6), (12.2, 3.7)], [(2.5, 14), (5.5, 14)], [(10, 14), (17.5, 14)],
                           [(7.7, 11.7), (10, 14), (7.7, 16.3), (5.5, 14), (7.7, 11.7)]]),
    "exit": (BLUE, 20, [[(8, 3), (3, 3), (3, 17), (8, 17)], [(7.5, 10), (17, 10)], [(13, 6), (17, 10), (13, 14)]]),
    "desktop": (BLUE, 20, [[(2.5, 3.5), (17.5, 3.5), (17.5, 13.5), (2.5, 13.5), (2.5, 3.5)],
                           [(10, 13.5), (10, 17)], [(6.5, 17), (13.5, 17)]]),
}


def lines(name, color, box, paths):
    for scale in (1, 2):
        im = QImage(box * scale, box * scale, QImage.Format.Format_ARGB32)
        im.fill(0)
        q = QPainter(im)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.scale(scale, scale)
        q.setPen(QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        for pts in paths:
            q.drawPolyline(QPolygonF([QPointF(*p) for p in pts]))
        q.end()
        im.save(os.path.join(OUT, f"{name}{'@2x' if scale == 2 else ''}.png"))


def play():
    for scale in (1, 2):
        im = QImage(20 * scale, 20 * scale, QImage.Format.Format_ARGB32)
        im.fill(0)
        q = QPainter(im)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.scale(scale, scale)
        q.setBrush(QColor(WHITE))
        q.setPen(QPen(QColor(WHITE), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        q.drawPolygon(QPolygonF([QPointF(4.5, 3), QPointF(16.5, 10), QPointF(4.5, 17)]))
        q.end()
        im.save(os.path.join(OUT, f"play{'@2x' if scale == 2 else ''}.png"))


def game_icon(size):
    """A football on a green field tile. Small sizes drop the yard lines and thicken the laces."""
    im = QImage(size, size, QImage.Format.Format_ARGB32)
    im.fill(0)
    q = QPainter(im)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    q.scale(size / 256, size / 256)
    small = size <= 32
    tile = QPainterPath()
    tile.addRoundedRect(QRectF(4, 4, 248, 248), 54, 54)
    g = QLinearGradient(0, 0, 0, 256)
    g.setColorAt(0, QColor("#37a06d"))
    g.setColorAt(1, QColor("#1c6442"))
    q.fillPath(tile, g)
    if not small:
        q.setClipPath(tile)
        q.setPen(QPen(QColor(255, 255, 255, 46), 5))
        for x in (52, 128, 204):
            q.drawLine(x, 0, x, 256)
        q.setClipping(False)
    q.translate(128, 128)
    q.rotate(-35)
    half, tall = (112, 70) if small else (100, 61)
    ball = QPainterPath(QPointF(-half, 0))
    ball.cubicTo(QPointF(-half * .55, -tall * 1.28), QPointF(half * .55, -tall * 1.28), QPointF(half, 0))
    ball.cubicTo(QPointF(half * .55, tall * 1.28), QPointF(-half * .55, tall * 1.28), QPointF(-half, 0))
    if not small:
        q.save()
        q.translate(3, 9)
        q.fillPath(ball, QColor(0, 0, 0, 60))
        q.restore()
    g = QLinearGradient(0, -tall, 0, tall)
    g.setColorAt(0, QColor("#c9713a"))
    g.setColorAt(1, QColor("#8a4420"))
    q.fillPath(ball, g)
    q.setClipPath(ball)
    white = QColor("#fff7ee")
    q.setPen(QPen(white, 14 if small else 9))
    for x in (-half * .66, half * .66):
        q.drawLine(QPointF(x, -tall), QPointF(x, tall))
    q.setPen(QPen(white, 13 if small else 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    q.drawLine(QPointF(-38, 0), QPointF(38, 0))
    if not small:
        for x in (-27, -9, 9, 27):
            q.drawLine(QPointF(x, -12), QPointF(x, 12))
    q.end()
    return im


def main():
    app = QGuiApplication(sys.argv[:1])                       # noqa: F841  (painting needs one)
    os.makedirs(OUT, exist_ok=True)
    for name, (color, box, paths) in LINES.items():
        lines(name, color, box, paths)
    play()
    game_icon(256).save(os.path.join(OUT, "gridiron.png"))
    frames = []
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        im = game_icon(size).convertToFormat(QImage.Format.Format_RGBA8888)
        frames.append(Image.frombytes("RGBA", (size, size), im.constBits().asstring(size * size * 4)))
    frames[-1].save(os.path.join(OUT, "gridiron.ico"), sizes=[f.size for f in frames], append_images=frames[:-1])


if __name__ == "__main__":
    main()
