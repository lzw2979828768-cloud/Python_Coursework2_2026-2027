"""Decorative sidebar artwork, isolated from QR rendering and exports."""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QWidget

from .theme import TOKENS


class GroupWatermark(QWidget):
    """A fine ribbon behind the group attribution in the sidebar footer."""

    TEXT = "Group 01"
    GRADIENT_HEIGHT = 205

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        gradient = QLinearGradient(0, 0, self.width(), 0)
        gradient.setColorAt(0, QColor(TOKENS["rail_marker"]))
        gradient.setColorAt(1, QColor(TOKENS["action_soft"]))
        painter.setPen(QPen(gradient, .85))
        for i in range(23):
            painter.setOpacity(.17 + i * .012)
            wave = QPainterPath()
            wave.moveTo(-10, 76 + i * 1.5)
            wave.cubicTo(65, 98 - i * 3.5, 147, 7 + i * 5, 224, 36 + i * 2)
            painter.drawPath(wave)
