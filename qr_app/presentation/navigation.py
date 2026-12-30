"""Fixed-width page navigation with no page ownership."""

# Motion adaptation from the user's PCL recording, December 2026.

from pathlib import Path

from PyQt5.QtCore import QEvent, QEasingCurve, QRect, QRectF, QSize, QVariantAnimation, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSizePolicy,
    QToolButton, QVBoxLayout,
)

from .watermark import GroupWatermark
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
        self._background = QColor(TOKENS["rail"])
        self._ink = QColor(TOKENS["rail_text"])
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
        background = ("rail_selected" if selected else "rail_hover" if self._hovered else "rail")
        if self.isDown() and self.isEnabled():
            background = "rail_pressed"
        ink = "rail_active" if selected else "rail_text"
        if not self.isEnabled():
            background, ink = "rail", "rail_muted"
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
            marker = QColor(TOKENS["rail_marker"])
            marker.setAlphaF(self._selection)
            painter.setBrush(marker)
            painter.drawRoundedRect(QRectF(3, 12, 3, self.height() - 24), 1.5, 1.5)
        if self.hasFocus() and (not self.isChecked() or self._keyboard_focus):
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(TOKENS["rail_marker"]), 2))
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
        brand = QFrame()
        brand.setObjectName("appHeader")
        row = QHBoxLayout(brand)
        row.setContentsMargins(6, 0, 0, 0)
        row.setSpacing(10)
        mark = QLabel()
        mark.setObjectName("brandMark")
        mark.setFixedSize(36, 36)
        mark.setAlignment(Qt.AlignCenter)
        mark.setPixmap(line_icon("brand").pixmap(25, 25))
        row.addWidget(mark)
        title = QLabel("QR Generator")
        title.setObjectName("appTitle")
        row.addWidget(title, stretch=1)
        layout.addWidget(brand)

        self.switch_button = QPushButton("Quick switch")
        self.switch_button.setObjectName("quickSwitch")
        self.switch_button.setIcon(line_icon("search", on_rail=True))
        self.switch_button.setAccessibleName("Switch page, Ctrl+K")
        shortcut = QLabel("Ctrl+K")
        shortcut.setObjectName("shortcut")
        shortcut.setAttribute(Qt.WA_TransparentForMouseEvents)
        keys = QHBoxLayout(self.switch_button)
        keys.setContentsMargins(0, 0, 12, 0)
        keys.addWidget(shortcut, alignment=Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.switch_button)
        self.brand_text = QLabel("WORKSPACE")
        self.brand_text.setObjectName("navigationCaption")
        layout.addWidget(self.brand_text)
        self.tools_caption = QLabel("ANALYSIS  &  HELP")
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
            button.setIcon(line_icon(icon_name, on_rail=True))
            button.setIconSize(QSize(20, 20))
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            button.setCheckable(True)
            button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            button.clicked.connect(lambda checked=False, page=index: self.page_requested.emit(page))
            self.group.addButton(button, index)
            self.buttons.append(button)
            layout.addWidget(button)
        layout.addStretch(1)
        self.watermark = GroupWatermark(self)
        self.watermark.setObjectName("groupWatermark")
        self.watermark.lower()
        self.credits = QFrame()
        credits = QHBoxLayout(self.credits)
        credits.setContentsMargins(10, 0, 6, 0)
        credits.setSpacing(6)
        credits.addWidget(QLabel(GroupWatermark.TEXT), stretch=1)
        resources = Path(__file__).resolve().parents[1] / "resources"
        self.logos = []
        for name in ("logo_nuist.png", "logo_reading_transparent.png"):
            badge = QLabel()
            badge.setFixedSize(32, 34)
            badge.setAlignment(Qt.AlignCenter)
            pixmap = QPixmap(str(resources / name))
            if not pixmap.isNull():
                crest = pixmap.scaled(60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                crest.setDevicePixelRatio(2)
                badge.setPixmap(crest)
            self.logos.append(badge)
            credits.addWidget(badge)
        self.credits.setObjectName("credits")
        layout.addWidget(self.credits)
        self.footnote = QLabel("History saved on this PC")
        self.footnote.setObjectName("sidebarFootnote")
        self.footnote.setWordWrap(True)
        layout.addWidget(self.footnote)
        self._compact = None
        self._fit_navigation()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.watermark.setGeometry(0, self.height() - GroupWatermark.GRADIENT_HEIGHT,
                                   self.width(), GroupWatermark.GRADIENT_HEIGHT)
        self._fit_navigation()

    def _fit_navigation(self):
        # All seven destinations remain visible even at the minimum window height.
        compact = self.height() < 630
        if self._compact == compact:
            return
        self._compact = compact
        self.layout().setSpacing(2 if compact else 6)
        self.layout().setContentsMargins(12, 12 if compact else 24, 12, 6 if compact else 18)
        self.credits.setVisible(not compact)
        self.watermark.setVisible(not compact)
        self.switch_button.setVisible(not compact)
        self.tools_caption.setVisible(not compact)
        self.footnote.setVisible(not compact)
        self.brand_text.setContentsMargins(14, 4 if compact else 16, 0, 0)
        self.tools_caption.setContentsMargins(14, 14, 0, 0)
        for button in self.buttons:
            button.setFixedHeight(38 if compact else 44)

    def set_current(self, index):
        if 0 <= index < len(self.buttons):
            self.buttons[index].setChecked(True)
            # Zhang Yuehan (2026-12-26): keep keyboard focus with the active
            # page so the focus ring never lingers on a previous sidebar item.
            self.buttons[index].setFocus(Qt.OtherFocusReason)


class PageSwitcher(QDialog):
    """Filter the actual destinations without touching the user's draft."""

    page_requested = pyqtSignal(int)

    def __init__(self, pages, parent):
        super().__init__(parent, Qt.Dialog | Qt.FramelessWindowHint)
        self.setWindowTitle("Quick switch")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        surface = QFrame()
        surface.setObjectName("switchPanel")
        outer.addWidget(surface)
        layout = QVBoxLayout(surface)
        layout.setContentsMargins(14, 14, 14, 14)
        self.matches = []
        self.search = QLineEdit()
        self.search.setObjectName("switchSearch")
        self.search.setPlaceholderText("Find a page…")
        self.search.setAccessibleName("Find a page")
        self.search.addAction(line_icon("search"), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        search_row = QHBoxLayout()
        search_row.addWidget(self.search, stretch=1)
        close_button = QPushButton("×")
        close_button.setObjectName("dismissSwitch")
        close_button.setAccessibleName("Cancel page switch")
        close_button.setAutoDefault(False)
        close_button.clicked.connect(self.reject)
        search_row.addWidget(close_button)
        layout.addLayout(search_row)
        self.results = QListWidget()
        self.results.setObjectName("switchPages")
        self.results.setAccessibleName("Matching pages")
        self.results.setFocusPolicy(Qt.TabFocus)
        self.results.itemActivated.connect(self._choose)
        for title, icon, _ in pages:
            item = QListWidgetItem(line_icon(icon), title, self.results)
            item.setSizeHint(QSize(0, 38))
        layout.addWidget(self.results, stretch=1)
        self.hint = QLabel()
        self.hint.setObjectName("fieldHint")
        layout.addWidget(self.hint)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._choose)
        self.results.itemClicked.connect(self._choose)
        self.search.installEventFilter(self)

    def show_for(self, current):
        self.search.setText("")
        self._filter("")
        self.results.setCurrentRow(current)
        self.resize(404, min(390, self.parent().height() - 36))
        self.move(self.parent().frameGeometry().center() - self.rect().center())
        self.open()
        self.search.setFocus()

    def _filter(self, text):
        self.matches = []
        for i in range(self.results.count()):
            item = self.results.item(i)
            match = text.strip().casefold() in item.text().casefold()
            item.setHidden(not match)
            if match:
                self.matches.append(i)
        self.results.setCurrentRow(self.matches[0] if self.matches else -1)
        self.hint.setText("↑ ↓   Navigate       Enter   Open       Esc   Cancel"
                          if self.matches else "No matching pages. Try another name.")

    def eventFilter(self, obj, event):
        if obj is self.search and event.type() == QEvent.KeyPress and self.matches:
            if event.key() in (Qt.Key_Up, Qt.Key_Down):
                current = self.results.currentRow()
                pos = self.matches.index(current) if current in self.matches else 0
                pos += 1 if event.key() == Qt.Key_Down else -1
                self.results.setCurrentRow(self.matches[pos % len(self.matches)])
                return True
        return super().eventFilter(obj, event)

    def _choose(self):
        row = self.results.currentRow()
        if self.isVisible() and row in self.matches:
            self.accept()
            self.page_requested.emit(row)
