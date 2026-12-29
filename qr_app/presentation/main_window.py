"""Desktop window with generation, information and QR reading pages."""

# E01 integration/help updates: December 2026.

from pathlib import Path

from PyQt5.QtCore import QEvent, QRect, QSize, Qt
from PyQt5.QtGui import QKeySequence, QPixmap
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QMainWindow, QScrollArea, QShortcut, QVBoxLayout, QWidget

from .generation_panel import GenerationPanel
from .mask_analysis_panel import MaskAnalysisPanel
from .steps_panel import StepsPanel
from .appearance_panel import AppearancePanel
from .information import InformationPanel
from .navigation import Sidebar
from .motion import AnimatedTabs
from .read_panel import ReadPanel
from .stats_panel import StatsPanel
from .theme import application_stylesheet
from .watermark import GroupWatermark, HeaderPattern

class MainWindow(QMainWindow):
    def __init__(self, service=None, usage_log=None, *, show_step_guide=False, show_appearance=False):
        super().__init__()
        self.setWindowTitle("QR Generator")
        self.resize(1240, 820)
        self.setMinimumSize(560, 400)
        self.setStyleSheet(application_stylesheet())
        # The panel decides which optional pages exist; the sidebar and the tab
        # order are built from that single answer so their indexes always agree.
        self.generation_panel = GenerationPanel(service=service, show_mask_analysis=False)
        pages = [("Generate QR", "qr", "navGenerate")]
        if show_step_guide:
            pages.append(("Step Guide", "steps", "navSteps"))
        if show_appearance:
            pages.append(("Appearance", "appearance", "navAppearance"))
        # Zhang Yuehan (2026-12-26): Read QR follows Appearance so a user can
        # decorate a QR code and then read it back to check scannability.
        pages.append(("Read QR", "read", "navRead"))
        # Zhang Yuehan (2026-12-26): the two output-only pages sit together
        # just before Statistics and Information.
        if self.generation_panel.has_mask_selection:
            pages.append(("Mask Analysis", "mask", "navMask"))
        pages.append(("Statistics", "stats", "navStatistics"))
        # Zhang Yuehan (2026-12-26): reference documentation sits last in the
        # sidebar, after the working pages, as on many web applications.
        pages.append(("Information", "info", "navInformation"))
        shell = QWidget()
        shell.setObjectName("appShell")
        # PCL-inspired shell; pages continue to own their behavior.
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)
        header = QFrame()
        header.setObjectName("appHeader")
        header_layout = QHBoxLayout(header)
        # Zhang Yuehan (2026-12-26): keep the original 62 px blue header height
        # (54 px logo box + 4 px top/bottom) while enlarging both crests.
        header_layout.setContentsMargins(24, 4, 24, 4)
        title = QLabel("QR Generator")
        title.setObjectName("appTitle")
        header_layout.addWidget(title)
        header_layout.addStretch()
        self.header_logos = []
        resources = Path(__file__).resolve().parents[1] / "resources"
        # Zhang Yuehan (2026-12-26): 1.5x larger crests, still inside the blue
        # header band. The shield-shaped Reading crest needs a slightly larger
        # bounding box than the circular NUIST seal for equal visual weight.
        for name, size in (("logo_nuist.png", 48), ("logo_reading_transparent.png", 51)):
            icon = QLabel()
            icon.setObjectName("headerLogo")
            icon.setAlignment(Qt.AlignCenter)
            icon.setFixedSize(60, 54)
            pixmap = QPixmap(str(resources / name))
            if not pixmap.isNull():
                icon.setPixmap(pixmap.scaled(QSize(size, size), Qt.KeepAspectRatio,
                                             Qt.SmoothTransformation))
            header_layout.addWidget(icon)
            self.header_logos.append(icon)
        shell_layout.addWidget(header)
        # Zhang Yuehan (2026-12-26): restrained QR-module linework behind the
        # two crests, echoing the coursework topic without touching the UI.
        self.header_pattern = HeaderPattern(header)
        self.header_pattern.setObjectName("headerPattern")
        self.header_pattern.lower()
        header.installEventFilter(self)
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        shell_layout.addLayout(layout, stretch=1)
        self.sidebar = Sidebar(pages=pages)
        layout.addWidget(self.sidebar)
        self.workspace = QFrame()
        self.workspace.setObjectName("workspaceSurface")
        content = QVBoxLayout(self.workspace)
        content.setContentsMargins(0, 0, 0, 0)
        self.tabs = AnimatedTabs()
        self.tabs.setObjectName("applicationTabs")
        self.tabs.setDocumentMode(True)
        self.generation_scroll = QScrollArea()
        self.generation_scroll.setWidgetResizable(True)
        self.generation_scroll.setFrameShape(QFrame.NoFrame)
        self.generation_scroll.setWidget(self.generation_panel)
        self.information_panel = InformationPanel()
        self.read_scroll = QScrollArea()
        self.read_scroll.setWidgetResizable(True)
        self.read_scroll.setFrameShape(QFrame.NoFrame)
        self.read_panel = ReadPanel()
        self.read_scroll.setWidget(self.read_panel)
        self.stats_scroll = QScrollArea()
        self.stats_scroll.setWidgetResizable(True)
        self.stats_scroll.setFrameShape(QFrame.NoFrame)
        self.stats_panel = StatsPanel(log=usage_log)
        self.stats_scroll.setWidget(self.stats_panel)
        self.tabs.addTab(self.generation_scroll, "Generate QR")
        self.step_panel = None
        if show_step_guide:
            self.step_scroll = QScrollArea()
            self.step_scroll.setWidgetResizable(True)
            self.step_scroll.setFrameShape(QFrame.NoFrame)
            self.step_panel = StepsPanel()
            self.step_scroll.setWidget(self.step_panel)
            self.tabs.addTab(self.step_scroll, "Step Guide")
            self.generation_panel.analysis_changed.connect(self._refresh_steps)
        self.appearance_panel = None
        if show_appearance:
            self.appearance_scroll = QScrollArea()
            self.appearance_scroll.setWidgetResizable(True)
            self.appearance_scroll.setFrameShape(QFrame.NoFrame)
            self.appearance_panel = AppearancePanel()
            self.appearance_scroll.setWidget(self.appearance_panel)
            self.tabs.addTab(self.appearance_scroll, "Appearance")
            self.generation_panel.analysis_changed.connect(self._refresh_appearance)
        # Zhang Yuehan (2026-12-26): tab order matches the sidebar order so
        # page_requested(int) always opens the matching page.
        self.tabs.addTab(self.read_scroll, "Read QR")
        self.mask_panel = None
        if self.generation_panel.has_mask_selection:
            self.mask_scroll = QScrollArea()
            self.mask_scroll.setWidgetResizable(True)
            self.mask_scroll.setFrameShape(QFrame.NoFrame)
            self.mask_panel = MaskAnalysisPanel()
            self.mask_scroll.setWidget(self.mask_panel)
            self.tabs.addTab(self.mask_scroll, "Mask Analysis")
            self.generation_panel.analysis_changed.connect(self._refresh_analysis)
        self.tabs.addTab(self.stats_scroll, "Statistics")
        self.tabs.addTab(self.information_panel, "Information")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.information_panel),
                                "Input rules, information model, privacy and safe use (F1)")
        self.tabs.tabBar().hide()
        content.addWidget(self.tabs)
        layout.addWidget(self.workspace, stretch=1)
        self.sidebar.page_requested.connect(self.tabs.setCurrentIndex)
        self.tabs.currentChanged.connect(self.sidebar.set_current)
        self.tabs.currentChanged.connect(self._page_changed)
        self.sidebar.set_current(0)
        self.information_panel.back_to_generate.connect(self.show_generation)
        self.generation_panel.information_requested.connect(self.show_information_section)
        self.read_panel.information_requested.connect(self.show_information_section)
        # Zhang Yuehan (2026-12-26): E03/E04 use the same Good to know pattern as Read QR.
        if self.step_panel is not None:
            self.step_panel.information_requested.connect(self.show_information_section)
        if self.appearance_panel is not None:
            self.appearance_panel.information_requested.connect(self.show_information_section)
        self._information_shortcut = QShortcut(QKeySequence(Qt.Key_F1), self)
        self._information_shortcut.activated.connect(self.show_information)
        self.setCentralWidget(shell)
        # Zhang Yuehan (2026-12-26): a compact upright white label on a blue
        # gradient band rising from the bottom border of the left sidebar.
        self.watermark = GroupWatermark(self.sidebar)
        self.watermark.setObjectName("groupWatermark")
        self.sidebar.installEventFilter(self)
        self.watermark.lower()
        self._sync_header_pattern()
        self._update_header_note()

    def _refresh_analysis(self):
        panel = self.generation_panel
        self.mask_panel.update_result(panel.submitted_request, panel.last_result,
                                      stale=not panel._draft_matches())

    def _refresh_steps(self):
        panel = self.generation_panel
        self.step_panel.update_result(panel.submitted_request, panel.last_result,
                                      stale=not panel._draft_matches())

    def _refresh_appearance(self):
        panel = self.generation_panel
        self.appearance_panel.update_result(panel.submitted_request, panel.last_result,
                                            stale=not panel._draft_matches())

    def _page_changed(self, index):
        # The log is written by generation, so refresh statistics when shown.
        if self.tabs.widget(index) is self.stats_scroll:
            self.stats_panel.refresh()
            # Qt may focus the page's last control and scroll it into view.
            self.stats_scroll.verticalScrollBar().setValue(0)

    def _update_header_note(self):
        wide = self.width() >= 620
        for badge in self.header_logos:
            badge.setVisible(wide)

    def _sync_watermark(self):
        if hasattr(self, "watermark") and hasattr(self, "sidebar"):
            height = GroupWatermark.GRADIENT_HEIGHT
            self.watermark.setGeometry(
                QRect(0, self.sidebar.height() - height, self.sidebar.width(), height))
            self.watermark.lower()

    def _sync_header_pattern(self):
        if hasattr(self, "header_pattern") and self.header_pattern.parent() is not None:
            self.header_pattern.setGeometry(self.header_pattern.parent().rect())
            self.header_pattern.lower()

    def eventFilter(self, obj, event):
        if obj is self.sidebar and event.type() in (QEvent.Resize, QEvent.LayoutRequest):
            self._sync_watermark()
        if obj is self.header_pattern.parent() and event.type() in (QEvent.Resize, QEvent.LayoutRequest):
            self._sync_header_pattern()
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "sidebar"):
            self._update_header_note()
        self._sync_watermark()
        self._sync_header_pattern()

    def show_information(self):
        self.tabs.setCurrentWidget(self.information_panel)
        self.information_panel.browser.setFocus(Qt.TabFocusReason)

    def show_generation(self):
        self.tabs.setCurrentWidget(self.generation_scroll)
        self.generation_panel.text_input.setFocus(Qt.TabFocusReason)

    def show_read(self):
        self.tabs.setCurrentWidget(self.read_scroll)
        self.read_panel.choose_button.setFocus(Qt.TabFocusReason)

    def show_information_section(self, anchor):
        self.show_information()
        index = self.information_panel.section_selector.findData(anchor)
        if index >= 0:
            self.information_panel.section_selector.setCurrentIndex(index)
            self.information_panel._jump_to_section(index)

    def closeEvent(self, event):
        self.tabs.cancel_transition()
        self.generation_panel.dispose()
        if self.step_panel is not None:
            self.step_panel.dispose()
        if self.appearance_panel is not None:
            self.appearance_panel.dispose()
        self.stats_panel.dispose()
        super().closeEvent(event)
