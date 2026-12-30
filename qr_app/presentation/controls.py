"""Shared PyQt5 controls for the PCL-inspired desktop presentation.

Presentation refactor, December 2026. Native combo semantics are
preserved; only the independent popup window's rectangular backing is removed.
"""

from PyQt5.QtCore import QEvent, QEasingCurve, QRect, QRectF, QVariantAnimation, Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QRegion
from PyQt5.QtWidgets import QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QListView, QWidget

from .icons import line_icon
from .motion import motion_enabled
from .theme import TOKENS


def section_heading(title, symbol):
    """Shared heading with space on the right for a status or a help link."""
    row = QHBoxLayout()
    row.setSpacing(10)
    mark = QLabel()
    mark.setObjectName("sectionMark")
    mark.setAlignment(Qt.AlignCenter)
    mark.setFixedSize(32, 32)
    mark.setPixmap(line_icon(symbol).pixmap(20, 20, QIcon.Normal, QIcon.On))
    row.addWidget(mark)
    label = QLabel(title)
    label.setObjectName("sectionTitle")
    label.setWordWrap(True)
    row.addWidget(label, stretch=1)
    return row


class PreviewLabel(QLabel):
    """Decorate empty states without painting over decoded or generated images."""

    def __init__(self, text, icon, name):
        super().__init__(text)
        self.setObjectName(name)
        self.setTextFormat(Qt.PlainText)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignCenter)
        self._icon = line_icon(icon)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.property("hasImage") or not self.text():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        # A sparse module grid fades into the centre, clear of the caption.
        painter.setPen(Qt.NoPen)
        cx, cy = self.width() // 2, self.height() // 2
        dot = QColor(TOKENS["action"])
        for x in range(16, self.width() - 8, 18):
            for y in range(16, self.height() - 8, 18):
                alpha = min(42, int(52 * ((x - cx) / cx) ** 2 + 18 * ((y - cy) / cy) ** 2))
                if abs(x - cx) < 115 and abs(y - cy) < 95:
                    continue
                dot.setAlpha(alpha)
                painter.setBrush(dot)
                painter.drawEllipse(QRectF(x, y, 2, 2))
        painter.translate(cx, cy - 32)
        painter.setBrush(QColor(TOKENS["action_soft"]))
        for x, y, size in ((-73, 8, 9), (58, -28, 8), (72, -9, 4), (-58, -27, 4)):
            painter.drawRoundedRect(QRectF(x, y, size, size), 2, 2)
        painter.save()
        painter.rotate(-13)
        painter.setBrush(QColor(TOKENS["preview_back"]))
        painter.drawRoundedRect(QRectF(-47, -39, 80, 80), 15, 15)
        painter.restore()
        painter.rotate(8)
        painter.setBrush(QColor(TOKENS["preview_front"]))
        painter.drawRoundedRect(QRectF(-31, -39, 80, 83), 15, 15)
        painter.setBrush(QColor(TOKENS["surface"]))
        painter.setPen(QPen(QColor(TOKENS["preview_back"]), 1))
        painter.drawRoundedRect(QRectF(-34, -43, 80, 80), 15, 15)
        self._icon.paint(painter, QRect(-20, -29, 52, 52), Qt.AlignCenter, QIcon.Normal, QIcon.On)


class RoundedComboBox(QComboBox):
    """A native model/view combo with a transparent, rounded popup shell."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setView(QListView())
        popup = self.view().window()
        popup.setObjectName("informationPopup")
        popup.setWindowFlags(popup.windowFlags() | Qt.FramelessWindowHint
                             | Qt.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WA_TranslucentBackground, True)
        popup.setFrameShape(QFrame.NoFrame)
        self._popup = popup
        popup.installEventFilter(self)
        self._opening = QVariantAnimation(self)
        self._opening.setDuration(190)
        self._opening.setStartValue(0.0)
        self._opening.setEndValue(1.0)
        self._opening.setEasingCurve(QEasingCurve.OutCubic)
        self._opening.valueChanged.connect(self._reveal)
        self._opening.finished.connect(self._finish_opening)
        self._opens_down = True
        QApplication.instance().installEventFilter(self)

    def showPopup(self):
        self._finish_opening()
        # Windows' built-in combo animation delays showing the real popup.
        # Avoid two competing animations; restore the application setting even
        # if opening fails. This does not change the user's system preferences.
        native_animation = QApplication.isEffectEnabled(Qt.UI_AnimateCombo)
        QApplication.setEffectEnabled(Qt.UI_AnimateCombo, False)
        try:
            super().showPopup()
        finally:
            QApplication.setEffectEnabled(Qt.UI_AnimateCombo, native_animation)
        if motion_enabled(self) and self._popup.isVisible():
            center = self.mapToGlobal(self.rect().center())
            self._opens_down = self._popup.geometry().center().y() >= center.y()
            self._reveal(0.0)
            self._opening.start()

    def _reveal(self, value):
        height = max(1, round(self._popup.height() * (.12 + .88 * value)))
        top = 0 if self._opens_down else self._popup.height() - height
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, top, self._popup.width(), height), 12, 12)
        self._popup.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def _finish_opening(self):
        self._opening.stop()
        self._popup.clearMask()

    def hidePopup(self):
        self._finish_opening()
        super().hidePopup()

    def eventFilter(self, watched, event):
        if hasattr(self, "_opening"):
            if watched is self._popup and event.type() == QEvent.Hide:
                self._finish_opening()
            elif watched is QApplication.instance() and event.type() == QEvent.DynamicPropertyChange:
                if event.propertyName() == b"reducedMotion" and not motion_enabled(self):
                    self._finish_opening()
            elif self._popup.isVisible() and event.type() in (QEvent.KeyPress, QEvent.MouseButtonPress, QEvent.Wheel):
                if isinstance(watched, QWidget) and (watched is self._popup or self._popup.isAncestorOf(watched)):
                    # Keyboard and pointer selection never wait for decoration.
                    self._finish_opening()
        if watched is self._popup and event.type() == QEvent.Paint:
            return True
        return super().eventFilter(watched, event)
