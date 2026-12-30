"""Small original line icons painted as vectors, without an icon dependency."""

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QIcon, QIconEngine, QPainter, QPainterPath, QPen, QPixmap

from .theme import TOKENS


class _LineIcon(QIconEngine):
    def __init__(self, name, on_rail=False):
        super().__init__()
        self.name = name
        self.on_rail = on_rail

    def clone(self):
        return _LineIcon(self.name, self.on_rail)

    def pixmap(self, size, mode, state):
        result = QPixmap(size)
        result.fill(Qt.transparent)
        painter = QPainter(result)
        try:
            self.paint(painter, QRectF(0, 0, size.width(), size.height()), mode, state)
        finally:
            painter.end()
        return result

    def paint(self, painter, rect, mode, state):
        ink = TOKENS["action"] if state == QIcon.On else TOKENS["secondary"]
        if self.on_rail:
            ink = TOKENS["rail_active"] if state == QIcon.On else TOKENS["rail_text"]
        if self.name in ("brand", "upload"):
            ink = TOKENS["surface"]
        if mode == QIcon.Disabled:
            ink = TOKENS["disabled"]
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(rect.x(), rect.y())
        painter.scale(rect.width() / 24, rect.height() / 24)
        pen = QPen(QColor(ink), 1.7)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        if self.name in ("qr", "brand"):
            for x, y in ((3, 3), (15, 3), (3, 15)):
                painter.drawRoundedRect(QRectF(x, y, 6, 6), 1, 1)
            painter.drawLine(15, 15, 18, 15)
            painter.drawLine(21, 15, 21, 21)
            painter.drawLine(15, 18, 15, 21)
            painter.drawLine(15, 21, 18, 21)
        elif self.name == "search":
            painter.drawEllipse(QRectF(3, 3, 13, 13))
            painter.drawLine(15, 15, 21, 21)
        elif self.name in ("download", "upload"):
            painter.drawLine(4, 16, 4, 20)
            painter.drawLine(4, 20, 20, 20)
            painter.drawLine(20, 16, 20, 20)
            painter.drawLine(12, 3, 12, 15)
            tip, base = (3, 8) if self.name == "upload" else (15, 10)
            painter.drawLine(7, base, 12, tip)
            painter.drawLine(17, base, 12, tip)
        elif self.name == "tune":
            for x, y in ((8, 7), (16, 17)):
                painter.drawLine(3, y, x - 3, y)
                painter.drawLine(x + 3, y, 21, y)
                painter.drawEllipse(QRectF(x - 3, y - 3, 6, 6))
        elif self.name == "text":
            painter.drawLine(4, 5, 20, 5)
            painter.drawLine(4, 11, 20, 11)
            painter.drawLine(4, 17, 13, 17)
        elif self.name == "contrast":
            circle = QRectF(3, 3, 18, 18)
            painter.drawEllipse(circle)
            painter.setBrush(QColor(ink))
            painter.drawPie(circle, 90 * 16, 180 * 16)
        elif self.name == "eye":
            eye = QPainterPath()
            eye.moveTo(2, 12)
            eye.cubicTo(7, 3, 17, 3, 22, 12)
            eye.cubicTo(17, 21, 7, 21, 2, 12)
            painter.drawPath(eye)
            painter.drawEllipse(QRectF(9, 9, 6, 6))
        elif self.name == "moon":
            moon = QPainterPath()
            moon.moveTo(10, 3)
            moon.cubicTo(0, 5, 1, 20, 12, 21)
            moon.cubicTo(16, 21, 20, 18, 21, 14)
            moon.cubicTo(14, 17, 7, 10, 10, 3)
            painter.drawPath(moon)
        elif self.name == "printer":
            painter.drawRect(QRectF(6, 3, 12, 5))
            painter.drawRoundedRect(QRectF(2, 8, 20, 9), 2, 2)
            painter.drawLine(17, 11, 18, 11)
            painter.setBrush(QColor(TOKENS["surface"]))
            painter.drawRect(QRectF(6, 14, 12, 7))
        elif self.name == "palette":
            palette = QPainterPath()
            palette.moveTo(12, 21)
            palette.cubicTo(0, 21, 0, 3, 12, 3)
            palette.cubicTo(23, 3, 25, 16, 17, 15)
            palette.cubicTo(11, 14, 18, 21, 12, 21)
            painter.drawPath(palette)
            painter.setBrush(QColor(ink))
            for x, y in ((7, 13), (8, 9), (12, 7), (16, 9)):
                painter.drawEllipse(QRectF(x - .6, y - .6, 1.2, 1.2))
        elif self.name == "mask":
            for row in range(3):
                for col in range(3):
                    painter.setBrush(QColor(ink) if (row + col) % 2 == 0 else Qt.NoBrush)
                    painter.drawRect(QRectF(3 + col * 6, 3 + row * 6, 5, 5))
        elif self.name == "info":
            painter.drawEllipse(QRectF(3, 3, 18, 18))
            painter.drawLine(12, 11, 12, 17)
            painter.drawPoint(12, 7)
        elif self.name == "read":
            # Scan frame: four corner brackets around a horizontal scan line.
            for x1, y1, x2, y2 in ((3, 8, 3, 3), (3, 3, 8, 3),
                                   (16, 3, 21, 3), (21, 3, 21, 8),
                                   (21, 16, 21, 21), (21, 21, 16, 21),
                                   (8, 21, 3, 21), (3, 21, 3, 16)):
                painter.drawLine(x1, y1, x2, y2)
            painter.drawLine(6, 12, 18, 12)
        elif self.name == "stats":
            # Baseline with three bars of different heights.
            painter.drawLine(3, 21, 21, 21)
            for x, height in ((6, 6), (12, 12), (18, 16)):
                painter.drawLine(x, 21, x, 21 - height)
        elif self.name == "steps":
            painter.drawRoundedRect(QRectF(4, 3, 16, 18), 2, 2)
            for y in (8, 12, 16):
                painter.drawLine(8, y, 16, y)
        elif self.name == "appearance":
            painter.drawEllipse(QRectF(4, 4, 16, 16))
            for x, y in ((8, 8), (15, 8), (8, 15), (15, 15)):
                painter.drawPoint(x, y)
            painter.drawArc(QRectF(8, 8, 8, 8), 0, 180 * 16)
        elif self.name == "lock":
            painter.drawRoundedRect(QRectF(5, 10, 14, 11), 2, 2)
            painter.drawArc(QRectF(8, 2, 8, 13), 0, 180 * 16)
            painter.drawLine(12, 14, 12, 17)
        else:
            direction = -1 if self.name == "left" else 1
            painter.drawLine(12 - 3 * direction, 6, 12 + 3 * direction, 12)
            painter.drawLine(12 + 3 * direction, 12, 12 - 3 * direction, 18)
        painter.restore()


def line_icon(name, *, on_rail=False):
    return QIcon(_LineIcon(name, on_rail))
