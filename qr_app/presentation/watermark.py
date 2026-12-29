"""Non-interactive identity details outside the QR preview and export path."""

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QPainter, QPainterPath
from PyQt5.QtWidgets import QWidget

from .theme import TOKENS


class _Decoration(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.NoFocus)


class GroupWatermark(_Decoration):
    """Quiet attribution above the sidebar's local processing note."""

    TEXT = "Group 01"
    GRADIENT_HEIGHT = 106

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setPen(QColor(TOKENS["border"]))
        painter.drawLine(24, 1, self.width() - 24, 1)
        font = self.font()
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(TOKENS["action"]))
        painter.drawText(QRectF(28, 13, self.width() - 40, 26), Qt.AlignVCenter, self.TEXT)


class HeaderPattern(_Decoration):
    """Two translucent arcs keep the title and university crests readable."""

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(self.width(), self.height())
        for start, end in ((.27, .68), (.52, .88)):
            path = QPainterPath()
            path.moveTo(start, 1)
            path.cubicTo(start + .2, .94, end - .14, .02, end, 0)
            path.lineTo(1, 0)
            path.lineTo(1, 1)
            painter.fillPath(path, QColor(255, 255, 255, 20))
