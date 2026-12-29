"""Small original line icons painted as vectors, without an icon dependency."""

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QIcon, QIconEngine, QPainter, QPen, QPixmap

from .theme import TOKENS


class _LineIcon(QIconEngine):
    def __init__(self, name):
        super().__init__()
        self.name = name

    def clone(self):
        return _LineIcon(self.name)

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
        if self.name == "brand":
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


def line_icon(name):
    return QIcon(_LineIcon(name))
