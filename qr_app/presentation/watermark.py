"""Compact white Group 01 label on a blue gradient band at the sidebar bottom."""

from __future__ import annotations

from PyQt5.QtCore import QRectF, QPoint, Qt
from PyQt5.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt5.QtWidgets import QWidget


class GroupWatermark(QWidget):
    """Blue bottom gradient band with a compact upright white Group 01 label.

    The band is painted only on the left sidebar, fading from deep theme blue
    at the bottom border to transparent above. The label sits just above the
    footnote and takes roughly one third of the sidebar width. It ignores mouse
    events and focus, and is never part of a QR matrix, preview or exported PNG.
    """

    TEXT = "Group 01"
    FONT_POINT_SIZE = 14
    LABEL_LEFT_MARGIN = 16
    LABEL_BOTTOM_OFFSET = 62
    # Zhang Yuehan (2026-12-26): a tall, five-stop ease-in fade removes the
    # hard horizontal edge where the bottom band used to begin.
    GRADIENT_HEIGHT = 320
    _NAVY = (14, 30, 58)       # #0E1E3A
    _MID = (20, 44, 92)        # #142C5C
    _BLUE = (28, 63, 122)      # #1C3F7A

    def __init__(self, parent=None, *, font_point_size=14, label_bottom_offset=62):
        super().__init__(parent)
        self.FONT_POINT_SIZE = font_point_size
        self.LABEL_BOTTOM_OFFSET = label_bottom_offset
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)

        gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0.00, QColor(*self._BLUE, 0))
        gradient.setColorAt(0.30, QColor(*self._BLUE, 14))
        gradient.setColorAt(0.58, QColor(*self._MID, 58))
        gradient.setColorAt(0.82, QColor(*self._MID, 138))
        gradient.setColorAt(1.00, QColor(*self._NAVY, 225))
        painter.fillRect(self.rect(), gradient)

        font = QFont("Segoe UI", self.FONT_POINT_SIZE, QFont.Bold)
        painter.setFont(font)
        painter.setPen(QColor(255, 255, 255, 235))
        box = QRectF(self.LABEL_LEFT_MARGIN,
                     self.height() - self.LABEL_BOTTOM_OFFSET - 30,
                     max(0.0, self.width() - 2 * self.LABEL_LEFT_MARGIN), 30)
        painter.drawText(box, Qt.AlignLeft | Qt.AlignVCenter, self.TEXT)


class HeaderPattern(QWidget):
    """Restrained QR-module and circuit-line ornament for the navy header.

    The decoration is deterministic, sits only in the right half of the header
    behind the two crests, and never changes any QR matrix or exported PNG.
    """

    _INK = (168, 210, 255)  # single light tint of the theme blue

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        width, height = self.width(), self.height()
        start = int(width * 0.42)

        # Fine diagonal circuit traces.
        pen = QPen(QColor(*self._INK, 45))
        pen.setWidth(1)
        painter.setPen(pen)
        for offset in range(0, width + height, 46):
            x1 = start + (offset % max(1, width - start))
            painter.drawLine(x1, height, x1 + 70, 0)

        # Deterministic QR module grid fading toward the left edge.
        cell = 12
        first_col = start // cell
        for row in range(height // cell + 1):
            for col in range(first_col, width // cell + 1):
                if (row * 7 + col * 11 + row * col) % 9 < 2:
                    fade = min(1.0, (col - first_col) / max(1, (width // cell - first_col)))
                    alpha = int(14 + 34 * fade)
                    painter.fillRect(col * cell, row * cell, cell - 3, cell - 3,
                                     QColor(*self._INK, alpha))

        # Two small finder-pattern motifs and diamond nodes.
        for cx, cy, size in ((int(width * 0.64), int(height * 0.55), 26),
                             (int(width * 0.79), int(height * 0.35), 18)):
            painter.setPen(QPen(QColor(*self._INK, 85), 1))
            painter.drawRect(cx - size // 2, cy - size // 2, size, size)
            painter.drawRect(cx - size // 6, cy - size // 6, max(4, size // 3), max(4, size // 3))
        for cx, cy in ((int(width * 0.56), int(height * 0.30)),
                       (int(width * 0.72), int(height * 0.72)),
                       (int(width * 0.86), int(height * 0.62))):
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(*self._INK, 90))
            painter.drawPolygon(QPoint(cx, cy - 4), QPoint(cx + 4, cy),
                                QPoint(cx, cy + 4), QPoint(cx - 4, cy))
