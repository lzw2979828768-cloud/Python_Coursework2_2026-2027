"""Desktop window with generation, information and QR reading pages."""

# E01 integration/help updates: AI-assisted, December 2026.

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QMainWindow, QScrollArea, QShortcut, QVBoxLayout, QWidget

from .generation_panel import GenerationPanel
from .mask_analysis_panel import MaskAnalysisPanel
from .information import InformationPanel
from .navigation import Sidebar
from .motion import AnimatedTabs
from .read_panel import ReadPanel
from .theme import application_stylesheet

class MainWindow(QMainWindow):
    def __init__(self, service=None):
        super().__init__()
        self.setWindowTitle("QR Generator")
        self.resize(1240, 820)
        self.setMinimumSize(480, 400)
        self.setStyleSheet(application_stylesheet())
        self._sidebar_user_compact = False
        # The panel decides which optional pages exist; the sidebar and the tab
        # order are built from that single answer so their indexes always agree.
        self.generation_panel = GenerationPanel(service=service, show_mask_analysis=False)
        pages = [("Generate QR", "qr", "navGenerate"), ("Read QR", "read", "navRead"),
                 ("Information", "info", "navInformation")]
        if self.generation_panel.has_mask_selection:
            pages.append(("Mask Analysis", "mask", "navMask"))
        shell = QWidget()
        shell.setObjectName("appShell")
        # AI-assisted PCL-inspired shell; pages continue to own their behavior.
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)
        header = QFrame()
        header.setObjectName("appHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 14, 24, 14)
        title = QLabel("QR Generator")
        title.setObjectName("appTitle")
        header_layout.addWidget(title)
        header_layout.addStretch()
        self.header_note = QLabel("Create · Read · Explore")
        self.header_note.setObjectName("appHeaderNote")
        header_layout.addWidget(self.header_note)
        shell_layout.addWidget(header)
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
        if self.generation_panel.has_mask_selection:
            self.sidebar.badge.setText("V1  ·  L  ·  Eight masks")
        if self.generation_panel.has_version_selection:
            self.sidebar.badge.setText("V1 / V2 · L / M / Q / H")
        self.information_panel = InformationPanel()
        self.read_scroll = QScrollArea()
        self.read_scroll.setWidgetResizable(True)
        self.read_scroll.setFrameShape(QFrame.NoFrame)
        self.read_panel = ReadPanel()
        self.read_scroll.setWidget(self.read_panel)
        self.tabs.addTab(self.generation_scroll, "Generate QR")
        self.tabs.addTab(self.read_scroll, "Read QR")
        self.tabs.addTab(self.information_panel, "Information")
        self.mask_panel = None
        if self.generation_panel.has_mask_selection:
            self.mask_scroll = QScrollArea()
            self.mask_scroll.setWidgetResizable(True)
            self.mask_scroll.setFrameShape(QFrame.NoFrame)
            self.mask_panel = MaskAnalysisPanel()
            self.mask_scroll.setWidget(self.mask_panel)
            self.tabs.addTab(self.mask_scroll, "Mask Analysis")
            self.generation_panel.analysis_changed.connect(self._refresh_analysis)
        self.tabs.setTabToolTip(self.tabs.indexOf(self.information_panel),
                                "Input rules, information model, privacy and safe use (F1)")
        self.tabs.tabBar().hide()
        content.addWidget(self.tabs)
        layout.addWidget(self.workspace, stretch=1)
        self.sidebar.page_requested.connect(self.tabs.setCurrentIndex)
        self.sidebar.collapse_requested.connect(self.toggle_navigation)
        self.tabs.currentChanged.connect(self.sidebar.set_current)
        self.sidebar.set_current(0)
        self.information_panel.back_to_generate.connect(self.show_generation)
        self.generation_panel.information_requested.connect(self.show_information_section)
        self.read_panel.information_requested.connect(self.show_information_section)
        self._information_shortcut = QShortcut(QKeySequence(Qt.Key_F1), self)
        self._information_shortcut.activated.connect(self.show_information)
        self.setCentralWidget(shell)
        self._update_sidebar_mode()

    def _refresh_analysis(self):
        panel = self.generation_panel
        self.mask_panel.update_result(panel.submitted_request, panel.last_result,
                                      stale=not panel._draft_matches())

    def toggle_navigation(self):
        self._sidebar_user_compact = not self._sidebar_user_compact
        self._update_sidebar_mode()

    def _update_sidebar_mode(self):
        automatic = self.width() < 1000
        self.sidebar.set_compact(automatic or self._sidebar_user_compact, automatic=automatic)
        self.header_note.setVisible(self.width() >= 620)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "sidebar"):
            self._update_sidebar_mode()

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
        super().closeEvent(event)
