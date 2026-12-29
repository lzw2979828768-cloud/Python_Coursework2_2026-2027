"""Fixed-width page navigation with no page ownership."""

# Motion adaptation from the user's PCL recording, December 2026.

from PyQt5.QtCore import QEvent, QEasingCurve, QRect, QRectF, QSize, QVariantAnimation, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPainter, QPen
from PyQt5.QtWidgets import QApplication, QButtonGroup, QFrame, QLabel, QSizePolicy, QToolButton, QVBoxLayout

from .icons import line_icon
from .theme import TOKENS
from .motion import motion_enabled


class NavigationButton(QToolButton):
    """Native activation and accessibility with animated rounded state colors."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hovered = False
        self._keyboard_focus = False
        self._selection = 0.0
        self._background = QColor(TOKENS["surface"])
        self._ink = QColor(TOKENS["text"])
        self._animation = QVariantAnimation(self)
        self._animation.setDuration(160)
        self._animation.setEasingCurve(QEasingCurve.OutCubic)
        self._animation.valueChanged.connect(self._blend)
        self.toggled.connect(self._retarget)
        self.pressed.connect(self._retarget)
        self.released.connect(self._retarget)
        QApplication.instance().installEventFilter(self)

    @staticmethod
    def _mix(first, second, value):
        return QColor.fromRgbF(*(a + (b - a) * value for a, b in
                                 zip(first.getRgbF(), second.getRgbF())))

    def _blend(self, progress):
        self._background = self._mix(self._start[0], self._end[0], progress)
        self._ink = self._mix(self._start[1], self._end[1], progress)
        self._selection = self._start[2] + (self._end[2] - self._start[2]) * progress
        self.update()

    def _retarget(self, *args):
        self._animation.stop()
        selected = self.isChecked()
        background = ("selection" if selected else "hover" if self._hovered else "surface")
        if self.isDown() and self.isEnabled():
            background = "pressed"
        ink = "action" if selected else "text"
        if not self.isEnabled():
            background, ink = "surface", "disabled"
        self._start = (self._background, self._ink, self._selection)
        self._end = (QColor(TOKENS[background]), QColor(TOKENS[ink]), float(selected))
        if not motion_enabled(self) or not self.isEnabled():
            self._blend(1.0)
        else:
            self._animation.setStartValue(0.0)
            self._animation.setEndValue(1.0)
            self._animation.start()

    def sizeHint(self):
        icon_only = self.toolButtonStyle() == Qt.ToolButtonIconOnly
        text_width = self.fontMetrics().size(Qt.TextShowMnemonic, self.text()).width()
        return QSize(44 if icon_only else 16 + 20 + 8 + text_width + 16, 44)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setFont(self.font())
        painter.setPen(Qt.NoPen)
        painter.setBrush(self._background)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 10, 10)
        if self._selection > 0:
            marker = QColor(TOKENS["action"])
            marker.setAlphaF(self._selection)
            painter.setBrush(marker)
            painter.drawRoundedRect(QRectF(3, 12, 3, self.height() - 24), 1.5, 1.5)
        if self.hasFocus() and (not self.isChecked() or self._keyboard_focus):
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(TOKENS["focus"]), 2))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 10, 10)
        icon_only = self.toolButtonStyle() == Qt.ToolButtonIconOnly
        icon_x = (self.width() - 20) // 2 if icon_only else 16
        icon_rect = QRect(icon_x, (self.height() - 20) // 2, 20, 20)
        mode = QIcon.Normal if self.isEnabled() else QIcon.Disabled
        painter.setOpacity(1 - self._selection)
        self.icon().paint(painter, icon_rect, Qt.AlignCenter, mode, QIcon.Off)
        painter.setOpacity(self._selection)
        self.icon().paint(painter, icon_rect, Qt.AlignCenter, mode, QIcon.On)
        painter.setOpacity(1)
        if not icon_only:
            painter.setPen(self._ink)
            painter.drawText(QRect(44, 0, max(0, self.width() - 60), self.height()),
                             Qt.AlignVCenter | Qt.AlignLeft | Qt.TextShowMnemonic, self.text())
        painter.end()

    def enterEvent(self, event):
        super().enterEvent(event)
        self._hovered = True
        self._retarget()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._hovered = False
        self._retarget()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self._retarget()

    def focusInEvent(self, event):
        self._keyboard_focus = event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason,
                                                  Qt.ShortcutFocusReason)
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._retarget()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange and hasattr(self, "_animation"):
            self._retarget()

    def hideEvent(self, event):
        self._animation.stop()
        self._hovered = False
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._retarget()

    def eventFilter(self, watched, event):
        if watched is QApplication.instance() and event.type() == QEvent.DynamicPropertyChange:
            if event.propertyName() == b"reducedMotion":
                self._retarget()
        return super().eventFilter(watched, event)


PAGES = (
    ("Generate QR", "qr", "navGenerate"),
    ("Step Guide", "steps", "navSteps"),
    ("Appearance", "appearance", "navAppearance"),
    ("Read QR", "read", "navRead"),
    ("Mask Analysis", "mask", "navMask"),
    ("Statistics", "stats", "navStatistics"),
    ("Information", "info", "navInformation"),
)


class Sidebar(QFrame):
    page_requested = pyqtSignal(int)

    def __init__(self, parent=None, *, pages=PAGES):
        super().__init__(parent)
        self.pages = tuple(pages)
        self.setObjectName("appSidebar")
        self.setFixedWidth(216)
        layout = QVBoxLayout(self)
        self.brand_text = QLabel("Workspace")
        self.brand_text.setObjectName("navigationCaption")
        layout.addWidget(self.brand_text)
        self.tools_caption = QLabel("Analysis & help")
        self.tools_caption.setObjectName("navigationCaption")
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for index, (text, icon_name, object_name) in enumerate(self.pages):
            if object_name in ("navMask", "navStatistics") and layout.indexOf(self.tools_caption) < 0:
                layout.addWidget(self.tools_caption)
            button = NavigationButton()
            button.setObjectName(object_name)
            button.setProperty("nav", True)
            button.setText(text)
            button.setAccessibleName(text)
            button.setToolTip(text)
            button.setIcon(line_icon(icon_name))
            button.setIconSize(QSize(20, 20))
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            button.setCheckable(True)
            button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            button.clicked.connect(lambda checked=False, page=index: self.page_requested.emit(page))
            self.group.addButton(button, index)
            self.buttons.append(button)
            layout.addWidget(button)
        layout.addStretch(1)
        self.footnote = QLabel("Local processing\nHistory stored on this PC")
        self.footnote.setObjectName("sidebarFootnote")
        self.footnote.setWordWrap(True)
        layout.addWidget(self.footnote)
        self._compact = None
        self._fit_navigation()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_navigation()

    def _fit_navigation(self):
        # All seven destinations remain visible even at the minimum window height.
        compact = self.height() < 540
        if self._compact == compact:
            return
        self._compact = compact
        self.layout().setSpacing(2 if compact else 6)
        self.layout().setContentsMargins(12, 6 if compact else 20, 12, 6 if compact else 18)
        self.tools_caption.setVisible(not compact)
        self.footnote.setVisible(not compact)
        for button in self.buttons:
            button.setFixedHeight(38 if compact else 44)

    def set_current(self, index):
        if 0 <= index < len(self.buttons):
            self.buttons[index].setChecked(True)
            # Zhang Yuehan (2026-12-26): keep keyboard focus with the active
            # page so the focus ring never lingers on a previous sidebar item.
            self.buttons[index].setFocus(Qt.OtherFocusReason)
