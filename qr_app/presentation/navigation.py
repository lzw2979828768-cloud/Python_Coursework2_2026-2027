"""Page navigation with a compact mode and no page ownership."""

# AI-assisted motion adaptation from the user's PCL recording, December 2026.

from PyQt5.QtCore import QEvent, QEasingCurve, QRect, QRectF, QSize, QVariantAnimation, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPainter, QPen
from PyQt5.QtWidgets import QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from .icons import line_icon
from .theme import TOKENS
from .motion import motion_enabled


class NavigationButton(QToolButton):
    """Native activation and accessibility with animated rounded state colors."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hovered = False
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
        if self.hasFocus():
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
    ("Information", "info", "navInformation"),
    ("Mask Analysis", "mask", "navMask"),
    ("Read QR", "read", "navRead"),
)


class Sidebar(QFrame):
    page_requested = pyqtSignal(int)
    collapse_requested = pyqtSignal()

    def __init__(self, parent=None, *, pages=PAGES):
        super().__init__(parent)
        self.pages = tuple(pages)
        self.setObjectName("appSidebar")
        self.compact = None
        self._width_animation = QVariantAnimation(self)
        self._width_animation.setDuration(220)
        self._width_animation.setEasingCurve(QEasingCurve.OutCubic)
        self._width_animation.valueChanged.connect(lambda value: self.setFixedWidth(round(value)))
        self._width_animation.finished.connect(self._finish_width)
        QApplication.instance().installEventFilter(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 18, 12, 16)
        layout.setSpacing(10)
        brand = QHBoxLayout()
        brand.setSpacing(10)
        self.mark = QLabel("Q")
        self.mark.setObjectName("brandMark")
        self.mark.setAlignment(Qt.AlignCenter)
        self.mark.setFixedSize(36, 36)
        self.mark.setAccessibleName("QR Generator")
        brand.addWidget(self.mark)
        self.brand_text = QWidget()
        names = QVBoxLayout(self.brand_text)
        names.setContentsMargins(0, 0, 0, 0)
        names.setSpacing(2)
        title = QLabel("QR workspace")
        title.setObjectName("brandTitle")
        subtitle = QLabel("Create and inspect")
        subtitle.setObjectName("brandSubtitle")
        names.addWidget(title)
        names.addWidget(subtitle)
        brand.addWidget(self.brand_text, stretch=1)
        layout.addLayout(brand)
        tools = QHBoxLayout()
        self.caption = QLabel("WORKSPACE")
        self.caption.setObjectName("navigationCaption")
        tools.addWidget(self.caption, stretch=1)
        self.collapse_button = QToolButton()
        self.collapse_button.setObjectName("collapseNavigation")
        self.collapse_button.setFixedSize(32, 32)
        self.collapse_button.setIconSize(QSize(18, 18))
        self.collapse_button.clicked.connect(lambda: self.collapse_requested.emit())
        tools.addWidget(self.collapse_button)
        layout.addLayout(tools)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for index, (text, icon_name, object_name) in enumerate(self.pages):
            button = NavigationButton()
            button.setObjectName(object_name)
            button.setProperty("nav", True)
            button.setText(text)
            button.setAccessibleName(text)
            button.setToolTip(text)
            button.setIcon(line_icon(icon_name))
            button.setIconSize(QSize(20, 20))
            button.setFixedHeight(44)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            button.setCheckable(True)
            button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            button.clicked.connect(lambda checked=False, page=index: self.page_requested.emit(page))
            self.group.addButton(button, index)
            self.buttons.append(button)
            layout.addWidget(button)
        layout.addStretch(1)
        self.badge = QLabel("V1  ·  L  ·  Mask 0")
        self.badge.setObjectName("sidebarBadge")
        self.badge.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.badge)
        self.footnote = QLabel("Local processing\nNo automatic usage history")
        self.footnote.setObjectName("sidebarFootnote")
        self.footnote.setWordWrap(True)
        layout.addWidget(self.footnote)
        self.local_icon = QLabel()
        self.local_icon.setPixmap(line_icon("lock").pixmap(20, 20))
        self.local_icon.setAlignment(Qt.AlignCenter)
        self.local_icon.setToolTip("Text is processed locally")
        layout.addWidget(self.local_icon)
        self.set_compact(False)

    def set_compact(self, compact, *, automatic=False):
        if compact != self.compact:
            self.compact = compact
            self._width_animation.stop()
            target = 72 if compact else 216
            animate = motion_enabled(self) and not automatic
            # During resizing keep icon-only items so no label is squeezed.
            self._show_expanded_text(False if animate else not compact)
            if animate:
                self._width_animation.setStartValue(float(self.width()))
                self._width_animation.setEndValue(float(target))
                self._width_animation.start()
            else:
                self.setFixedWidth(target)
            self.local_icon.setVisible(compact)
            for button in self.buttons:
                button.setToolButtonStyle(Qt.ToolButtonIconOnly if compact or animate else Qt.ToolButtonTextBesideIcon)
            self.collapse_button.setIcon(line_icon("right" if compact else "left"))
            description = "Expand navigation" if compact else "Collapse navigation"
            self.collapse_button.setToolTip(description)
            self.collapse_button.setAccessibleName(description)
        if automatic and self._width_animation.state() == QVariantAnimation.Running:
            self._width_animation.stop()
            self._finish_width()
        self.collapse_button.setVisible(not automatic)

    def _show_expanded_text(self, visible):
        for widget in (self.brand_text, self.caption, self.badge, self.footnote):
            widget.setVisible(visible)
        for button in self.buttons:
            button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if visible else Qt.ToolButtonIconOnly)

    def _finish_width(self):
        self.setFixedWidth(72 if self.compact else 216)
        self._show_expanded_text(not self.compact)

    def eventFilter(self, watched, event):
        if watched is QApplication.instance() and event.type() == QEvent.DynamicPropertyChange:
            if event.propertyName() == b"reducedMotion" and not motion_enabled(self):
                self._width_animation.stop()
                self._finish_width()
        return super().eventFilter(watched, event)

    def hideEvent(self, event):
        self._width_animation.stop()
        self._finish_width()
        super().hideEvent(event)

    def set_current(self, index):
        if 0 <= index < len(self.buttons):
            self.buttons[index].setChecked(True)
