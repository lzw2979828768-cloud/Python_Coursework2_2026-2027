"""Interruptible presentation-only page transitions for PyQt5.

AI-assisted, December 2026, using the user's PCL recording as visual reference.
The actual page switches immediately. Temporary pixmaps animate without moving
live layouts or applying a graphics effect to the matplotlib canvas.
"""

from PyQt5.QtCore import QEvent, QPoint, QTimer, QVariantAnimation, Qt
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QApplication, QTabWidget, QWidget

from .theme import TOKENS


def motion_enabled(widget):
    return widget.isVisible() and not bool(QApplication.instance().property("reducedMotion"))


class _PageOverlay(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        self.old = self.new = None
        self.progress = 0.0
        self.hide()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(TOKENS["page"]))
        p = self.progress
        if self.old is not None:
            painter.setOpacity(max(0.0, 1 - p / .4))
            painter.drawPixmap(QPoint(0, round(-8 * p)), self.old)
        if self.new is not None:
            # Sequential fades keep two pages' text from overlapping.
            entrance = max(0.0, min(1.0, (p - .4) / .6))
            eased = 1 - (1 - entrance) ** 3
            painter.setOpacity(eased)
            painter.drawPixmap(QPoint(0, round(18 * (1 - eased))), self.new)
        painter.end()


class AnimatedTabs(QTabWidget):
    """QTabWidget API and synchronous signals, with a disposable visual overlay."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.overlay = _PageOverlay(self)
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(280)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.valueChanged.connect(self._paint_progress)
        self.animation.finished.connect(self.cancel_transition)
        self._epoch = 0
        self._pending = QTimer(self)
        self._pending.setSingleShot(True)
        self._pending.timeout.connect(self._start_transition)
        QApplication.instance().installEventFilter(self)

    def _paint_progress(self, progress):
        self.overlay.progress = progress
        self.overlay.update()

    def cancel_transition(self):
        self._epoch += 1
        self._pending.stop()
        self.animation.stop()
        self.overlay.hide()
        self.overlay.old = self.overlay.new = None

    def setCurrentIndex(self, index):
        if index == self.currentIndex() or not 0 <= index < self.count():
            return
        # Capture the current visual on interruption, not a long queue of pages.
        old = None
        if self.currentWidget() is not None and motion_enabled(self):
            old = (self.overlay.grab() if self.overlay.isVisible()
                   else self.currentWidget().grab())
        self.cancel_transition()
        epoch = self._epoch
        super().setCurrentIndex(index)
        if old is None or epoch != self._epoch:
            return
        page = self.currentWidget()
        self.overlay.setGeometry(page.mapTo(self, QPoint(0, 0)).x(),
                                 page.mapTo(self, QPoint(0, 0)).y(),
                                 page.width(), page.height())
        self.overlay.old = old
        self.overlay.progress = 0.0
        self.overlay.show()
        self.overlay.raise_()
        # Let help anchors, focus and the new page layout settle first.
        self._pending.start(0)

    def setCurrentWidget(self, widget):
        self.setCurrentIndex(self.indexOf(widget))

    def _start_transition(self):
        if not motion_enabled(self):
            self.cancel_transition()
            return
        self.overlay.new = self.currentWidget().grab()
        self.animation.start()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.DynamicPropertyChange and watched is QApplication.instance():
            if event.propertyName() == b"reducedMotion" and not motion_enabled(self):
                self.cancel_transition()
        elif self.overlay.isVisible() and event.type() in (
                QEvent.MouseButtonPress, QEvent.KeyPress, QEvent.Wheel):
            # An action must operate on the live page, not an obsolete picture.
            if isinstance(watched, QWidget) and (watched is self or self.isAncestorOf(watched)):
                self.cancel_transition()
        return super().eventFilter(watched, event)

    def resizeEvent(self, event):
        self.cancel_transition()
        super().resizeEvent(event)

    def hideEvent(self, event):
        self.cancel_transition()
        super().hideEvent(event)
