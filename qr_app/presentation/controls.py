"""Shared PyQt5 controls for the PCL-inspired desktop presentation.

AI-assisted presentation refactor, December 2026. Native combo semantics are
preserved; only the independent popup window's rectangular backing is removed.
"""

from PyQt5.QtCore import QEvent, QEasingCurve, QRectF, QVariantAnimation, Qt
from PyQt5.QtGui import QPainterPath, QRegion
from PyQt5.QtWidgets import QApplication, QComboBox, QFrame, QListView, QWidget

from .motion import motion_enabled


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
