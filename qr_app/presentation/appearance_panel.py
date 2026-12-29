"""Accessible appearance presets, risk assessment and styled PNG export."""

from dataclasses import replace
import json
from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PIL import Image
from PyQt5.QtCore import QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QFontMetricsF, QIcon, QPainter, QPixmap
from PyQt5.QtWidgets import (
    QButtonGroup, QCheckBox, QColorDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from ..extensions.appearance import (
    appearance_summary, assess_risk, draw_appearance, frame_margin_modules,
    preset_description, preset_options, preset_scenarios, render_appearance,
)
from ..extensions.filtering import FILTER_NAMES, FILTER_TITLES, render_filtered_figure, render_filtered_image
from ..extensions.validation import validate_styled_png
from .controls import PlaceholderComboBox
from .png_dialog import save_png_dialog
from .theme import TOKENS, tone_stylesheet


PRESET_LABELS = (
    ("standard", "Standard\nBlack / white"),
    ("high_contrast", "High contrast\nWide margin"),
    ("colorblind_safe", "Color-blind\nNavy / white"),
    ("low_glare", "Low glare\nDark slate"),
    ("print_safe", "Print safe\nPrint margin"),
    ("custom", "Custom\nYour settings"),
)


def _label(text="", name=None):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setWordWrap(True)
    if name:
        widget.setObjectName(name)
    return widget


def _fit_button_text(button: QPushButton, text: str, *, middle: bool = False):
    """Elide to the button's real pixel width so no character is clipped."""
    button._full_text = text
    button._elide_middle = middle
    metrics = QFontMetrics(button.font())
    mode = Qt.ElideMiddle if middle else Qt.ElideRight
    available = max(40, button.width() - 22)
    button.setText(metrics.elidedText(text, mode, available))


def _refit_buttons(buttons):
    for button in buttons:
        if hasattr(button, "_full_text"):
            _fit_button_text(button, button._full_text, middle=button._elide_middle)


def _swatch_icon(dark: str, light: str) -> QIcon:
    pixmap = QPixmap(20, 20)
    pixmap.fill(QColor(light))
    painter = QPainter(pixmap)
    painter.fillRect(2, 2, 16, 16, QColor(dark))
    painter.end()
    return QIcon(pixmap)


class PresetCard(QPushButton):
    """Two-line preset button with a dark title and a theme-blue subtitle."""

    def __init__(self, main: str, detail: str, swatch: QIcon, parent=None):
        super().__init__("", parent)
        self.main_text = main
        self.detail_text = detail
        self._swatch = swatch

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.TextAntialiasing)
        font = self.font()
        metrics = QFontMetricsF(font)
        line_height = metrics.height()
        lines = 2 if self.detail_text else 1
        top = (self.height() - line_height * lines) / 2
        pixmap = self._swatch.pixmap(12, 12)
        if not pixmap.isNull():
            painter.drawPixmap(8, int((self.height() - pixmap.height()) / 2), pixmap)
        text_x = 26
        width = self.width() - text_x - 6
        painter.setFont(font)
        # Zhang Yuehan (2026-12-26): the active card uses a deeper border on a
        # white fill instead of a solid blue block, so both lines keep the same
        # dark title and theme-blue subtitle on every card.
        painter.setPen(QColor(TOKENS["text"]))
        painter.drawText(QRectF(text_x, top, width, line_height),
                         Qt.AlignVCenter | Qt.AlignLeft, self.main_text)
        if self.detail_text:
            detail_font = QFont(font)
            detail_font.setBold(False)
            painter.setFont(detail_font)
            painter.setPen(QColor(TOKENS["action"]))
            painter.drawText(QRectF(text_x, top + line_height, width, line_height),
                             Qt.AlignVCenter | Qt.AlignLeft, self.detail_text)


class AppearancePanel(QWidget):
    """Read-only styling of the latest generated matrix; no separate generation."""

    information_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("appearancePanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumWidth(320)
        self.request = None
        self.result = None
        self.options = preset_options("standard")
        self._syncing = False
        self._last_validation = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.setSpacing(14)
        outer.addWidget(_label("Appearance", "pageTitle"))
        outer.addWidget(_label("Customise readability while preserving the underlying QR matrix.", "subtitle"))
        self.status = _label("Generate a QR code in Generate QR to preview accessible appearance presets.")
        self.status.setObjectName("maskSummary")
        outer.addWidget(self.status)

        splitter = QFrame()
        splitter.setObjectName("inputCard")
        columns = QHBoxLayout(splitter)
        columns.setContentsMargins(18, 18, 18, 18)
        columns.setSpacing(18)
        controls = QVBoxLayout()
        controls.setSpacing(10)
        controls.addWidget(_label("Presets", "sectionTitle"))

        self.preset_combo = PlaceholderComboBox()
        self.preset_combo.setPlaceholder("Choose a preset")
        self.preset_combo.setObjectName("appearancePreset")
        self.preset_combo.setAccessibleName("Appearance preset")
        for key, text in PRESET_LABELS:
            self.preset_combo.addItem(text, key)
        self.preset_combo.hide()
        preset_grid = QGridLayout()
        preset_grid.setSpacing(8)
        self.preset_group = QButtonGroup(self)
        self.preset_group.setExclusive(True)
        self.preset_cards = {}
        for index, (key, text) in enumerate(PRESET_LABELS):
            main, _, detail = text.partition("\n")
            dark, light = (("#59677D", "#FFFFFF") if key == "custom"
                           else (preset_options(key).dark_color, preset_options(key).light_color))
            card = PresetCard(main, detail, _swatch_icon(dark, light))
            card.setObjectName("presetCard")
            card.setAccessibleName(text)
            card.setCheckable(True)
            card.setToolTip(text)
            self.preset_group.addButton(card, index)
            card.clicked.connect(lambda checked=False, name=key: self._choose_preset(name))
            self.preset_cards[key] = card
            # Zhang Yuehan (2026-12-26): 2 columns x 3 rows narrows the left
            # column so the preview and its explanation fit without scrolling.
            preset_grid.addWidget(card, index // 2, index % 2)
        controls.addLayout(preset_grid)
        controls.addWidget(_label("Custom options", "sectionTitle"))
        # Zhang Yuehan (2026-12-26): colours come first, matching the order in
        # the coursework brief ("colours, module shapes, frames, sizes, ...").
        colors = QHBoxLayout()
        self.dark_button = QPushButton("Module colour")
        self.light_button = QPushButton("Background colour")
        self.dark_button.setObjectName("appearanceDark")
        self.light_button.setObjectName("appearanceLight")
        self.dark_button.setAccessibleName("Choose QR module colour")
        self.light_button.setAccessibleName("Choose QR background colour")
        colors.addWidget(self.dark_button)
        colors.addWidget(self.light_button)
        controls.addLayout(colors)

        self.shape_combo = PlaceholderComboBox()
        self.shape_combo.setPlaceholder("Choose module shape")
        self.shape_combo.setObjectName("appearanceShape")
        self.shape_combo.setAccessibleName("Module shape")
        for key, text in (("square", "Square (most reliable)"), ("rounded", "Rounded corners"), ("circle", "Circular modules")):
            self.shape_combo.addItem(text, key)
        controls.addWidget(self.shape_combo)

        self.quiet_combo = PlaceholderComboBox()
        self.quiet_combo.setPlaceholder("Choose quiet zone")
        self.quiet_combo.setObjectName("appearanceQuiet")
        self.quiet_combo.setAccessibleName("Quiet zone width")
        self.quiet_combo.setToolTip("Solid light margin around the QR modules for scanners. Background and border pictures never cover it.")
        for value in (4, 6, 8):
            self.quiet_combo.addItem(f"Quiet zone: {value} modules", value)
        controls.addWidget(self.quiet_combo)

        self.size_combo = PlaceholderComboBox()
        self.size_combo.setPlaceholder("Choose module size")
        self.size_combo.setObjectName("appearanceSize")
        self.size_combo.setAccessibleName("Module pixel size")
        self.size_combo.setToolTip("Sets the saved PNG resolution. The on-screen preview fits the panel.")
        for value in (8, 10, 12, 16):
            self.size_combo.addItem(f"Saved PNG: {value} px / module", value)
        controls.addWidget(self.size_combo)

        self.border_width_combo = PlaceholderComboBox()
        self.border_width_combo.setPlaceholder("Choose border width")
        self.border_width_combo.setObjectName("appearanceBorderWidth")
        self.border_width_combo.setAccessibleName("Custom border width")
        self.border_width_combo.setToolTip(
            "Outer decorative band outside the quiet zone, shown when a border picture is chosen. "
            "Without a picture it sets the thickness of the thin outline.")
        for value in (3, 5, 7, 9):
            self.border_width_combo.addItem(f"Border width: {value} modules", value)
        controls.addWidget(self.border_width_combo)

        # Zhang Yuehan (2026-12-26): image filters act on an exported PNG copy.
        self.filter_combo = PlaceholderComboBox()
        self.filter_combo.setPlaceholder("Choose image filter")
        self.filter_combo.setObjectName("appearanceFilter")
        self.filter_combo.setAccessibleName("Image filter")
        for key in FILTER_NAMES:
            self.filter_combo.addItem(FILTER_TITLES[key], key)
        controls.addWidget(self.filter_combo)

        # Zhang Yuehan (2026-12-26): local background and border pictures share
        # one grid so both Choose buttons and both Clear buttons have identical
        # widths and align vertically.
        image_actions = QGridLayout()
        image_actions.setSpacing(8)
        image_actions.setColumnStretch(0, 3)
        image_actions.setColumnStretch(1, 2)
        self.background_button = QPushButton("Choose background")
        self.background_button.setObjectName("appearanceBackground")
        self.background_button.setAccessibleName("Choose a background image")
        self.background_button.setMinimumWidth(0)
        self.background_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.clear_background_button = QPushButton("Clear background")
        self.clear_background_button.setObjectName("appearanceClearBackground")
        self.clear_background_button.setAccessibleName("Remove the background image")
        self.clear_background_button.setMinimumWidth(0)
        self.clear_background_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        _fit_button_text(self.clear_background_button, "Clear background")
        self.clear_background_button.setEnabled(False)
        image_actions.addWidget(self.background_button, 0, 0)
        image_actions.addWidget(self.clear_background_button, 0, 1)

        self.frame_check = QCheckBox("Draw a frame outside the quiet zone")
        self.frame_check.setObjectName("appearanceFrame")
        image_actions.addWidget(self.frame_check, 1, 0, 1, 2)

        # The frame colour is never random: without a picture it is dark or
        # gold, with a picture it is the uploaded artwork.
        self.border_button = QPushButton("Choose border")
        self.border_button.setObjectName("appearanceBorder")
        self.border_button.setAccessibleName("Choose a border image")
        self.border_button.setMinimumWidth(0)
        self.border_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.clear_border_button = QPushButton("Clear border")
        self.clear_border_button.setObjectName("appearanceClearBorder")
        self.clear_border_button.setAccessibleName("Remove the border image")
        self.clear_border_button.setMinimumWidth(0)
        self.clear_border_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        _fit_button_text(self.clear_border_button, "Clear border")
        image_actions.addWidget(self.border_button, 2, 0)
        image_actions.addWidget(self.clear_border_button, 2, 1)
        controls.addLayout(image_actions)

        # Zhang Yuehan (2026-12-26): a fixed-width options column guarantees a
        # constant 34:66 left-to-right ratio even after long filenames appear.
        self.controls_widget = QWidget()
        self.controls_widget.setLayout(controls)
        columns.addWidget(self.controls_widget)

        preview = QVBoxLayout()
        preview.setSpacing(10)
        # Zhang Yuehan (2026-12-26): keep the section title at its natural
        # height so extra column space cannot push the QR preview downward.
        preview_title = _label("Styled preview", "sectionTitle")
        preview_title.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        preview.addWidget(preview_title)
        # Zhang Yuehan (2026-12-26): a fixed-height scrollable risk notice
        # above the QR keeps the layout stable and prevents long warning and
        # fix lists from overlapping the preview.
        self.risk_box = QFrame()
        self.risk_box.setFixedHeight(150)
        risk_box_layout = QVBoxLayout(self.risk_box)
        risk_box_layout.setContentsMargins(0, 0, 0, 0)
        risk_scroll = QScrollArea()
        risk_scroll.setWidgetResizable(True)
        risk_scroll.setFrameShape(QFrame.NoFrame)
        risk_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        risk_content = QWidget()
        risk_layout = QVBoxLayout(risk_content)
        risk_layout.setContentsMargins(0, 0, 0, 0)
        risk_layout.setSpacing(4)
        self.warning_label = _label(name="resultWarnings")
        self.warning_label.setStyleSheet(tone_stylesheet("warning"))
        risk_layout.addWidget(self.warning_label)
        self.fix_label = _label(name="fixAdvice")
        self.fix_label.setStyleSheet(tone_stylesheet("warning"))
        risk_layout.addWidget(self.fix_label)
        risk_scroll.setWidget(risk_content)
        risk_box_layout.addWidget(risk_scroll)
        preview.addWidget(self.risk_box)
        self.figure = Figure(figsize=(3.8, 3.8), dpi=128, facecolor="white", layout="none")
        self.axes = self.figure.add_axes((0, 0, 1, 1))
        self.axes.set_axis_off()
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.canvas.setAccessibleName("Styled QR preview")
        self.canvas.setFixedHeight(240)
        preview.addWidget(self.canvas)
        self.placeholder = _label("Your styled QR will appear here after you generate one.", name="placeholder")
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.placeholder.setMinimumHeight(240)
        self.placeholder.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        preview.addWidget(self.placeholder)
        self.info_card = QFrame()
        self.info_card.setObjectName("presetDescription")
        info_layout = QVBoxLayout(self.info_card)
        info_layout.setContentsMargins(10, 10, 10, 10)
        info_layout.setSpacing(4)
        self.summary = _label(name="appearanceSummary")
        info_layout.addWidget(self.summary)
        self.export_label = _label(name="exportStatus")
        info_layout.addWidget(self.export_label)
        self.description = _label(name="presetDetail")
        info_layout.addWidget(self.description)
        self.scenarios_label = _label(name="presetScenarios")
        info_layout.addWidget(self.scenarios_label)
        preview.addWidget(self.info_card)
        self.save_button = QPushButton("Save styled PNG")
        self.save_button.setObjectName("appearanceSave")
        self.save_button.setEnabled(False)
        preview.addWidget(self.save_button, alignment=Qt.AlignLeft)
        self.validation_label = _label(name="validationResult")
        self.validation_label.setStyleSheet(tone_stylesheet("success"))
        preview.addWidget(self.validation_label)
        self.preview_spacer = QWidget()
        self.preview_spacer.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        preview.addWidget(self.preview_spacer)
        columns.addLayout(preview, stretch=5)
        outer.addWidget(splitter, stretch=1)
        guide = QFrame()
        guide.setObjectName("inputGuide")
        guidance = QVBoxLayout(guide)
        guidance.setContentsMargins(16, 14, 16, 14)
        guidance.setSpacing(8)
        guidance.addWidget(_label("Good to know", name="guideTitle"))
        guidance.addWidget(_label("Module size sets the saved PNG resolution. "
                                  "Risk levels are heuristic checks.",
                                  name="fieldHint"))
        self.rules_button = QPushButton("Appearance rules  →")
        self.rules_button.setObjectName("appearanceRulesButton")
        self.rules_button.setAccessibleName("Read appearance rules")
        self.rules_button.clicked.connect(lambda: self.information_requested.emit("appearance"))
        guidance.addWidget(self.rules_button, alignment=Qt.AlignLeft)
        outer.addWidget(guide)

        self.preset_combo.currentIndexChanged.connect(self._preset_changed)
        self.shape_combo.currentIndexChanged.connect(self._shape_changed)
        self.quiet_combo.currentIndexChanged.connect(self._quiet_changed)
        self.size_combo.currentIndexChanged.connect(self._size_changed)
        self.border_width_combo.currentIndexChanged.connect(self._border_width_changed)
        self.filter_combo.currentIndexChanged.connect(self._filter_changed)
        self.frame_check.toggled.connect(self._frame_changed)
        self.dark_button.clicked.connect(lambda: self._choose_color("dark_color"))
        self.light_button.clicked.connect(lambda: self._choose_color("light_color"))
        self.background_button.clicked.connect(self._choose_background)
        self.clear_background_button.clicked.connect(self._clear_background)
        self.border_button.clicked.connect(self._choose_border)
        self.clear_border_button.clicked.connect(self._clear_border)
        self.save_button.clicked.connect(self.save_current)
        self._sync_controls()
        self._redraw()

    def update_result(self, request, result, *, stale=False):
        self.request = request
        self.result = result if result is not None and result.generation_success else None
        self._last_validation = None
        self.validation_label.clear()
        if request is None:
            return
        status = "Submitted text: " + json.dumps(request.text, ensure_ascii=True)
        if stale:
            status += "\nInput changed, not regenerated. This preview uses the previous submission."
        if self.result is None:
            status += "\nNo successful QR result is available yet."
        else:
            status += "\nPreviewing the actual matrix from the latest successful generation."
        self.status.setText(status)
        self._redraw()

    def _customise(self, **changes):
        self.options = replace(self.options, preset="custom", **changes)
        self._sync_controls()
        self._redraw()

    def _choose_preset(self, name):
        index = self.preset_combo.findData(name)
        if index >= 0:
            self.preset_combo.setCurrentIndex(index)

    def _preset_changed(self):
        if self._syncing:
            return
        name = self.preset_combo.currentData()
        if name == "custom":
            self.options = replace(self.options, preset="custom")
            self._sync_controls()
            self._redraw()
            return
        self.options = preset_options(name)
        self._sync_controls()
        self._redraw()

    def _shape_changed(self):
        if not self._syncing:
            self._customise(module_shape=self.shape_combo.currentData())

    def _quiet_changed(self):
        if not self._syncing:
            self._customise(quiet_zone_modules=self.quiet_combo.currentData())

    def _size_changed(self):
        if not self._syncing:
            self._customise(module_pixels=self.size_combo.currentData())

    def _border_width_changed(self):
        if not self._syncing:
            self._customise(frame_width_modules=self.border_width_combo.currentData())

    def _filter_changed(self):
        if not self._syncing:
            self._customise(image_filter=self.filter_combo.currentData())

    def _frame_changed(self):
        if not self._syncing:
            self._customise(frame=self.frame_check.isChecked())

    def _choose_color(self, field):
        current = getattr(self.options, field)
        chosen = QColorDialog.getColor(QColor(current), self.window(), "Choose colour")
        if chosen.isValid():
            self._customise(**{field: chosen.name().upper()})

    def _choose_background(self):
        filename, _ = QFileDialog.getOpenFileName(
            self.window(), "Choose a background image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp);;All files (*)")
        if not filename:
            return
        try:
            with Image.open(filename) as probe:
                probe.verify()
        except (OSError, ValueError):
            QMessageBox.information(self.window(), "Invalid image",
                                    "This file could not be read as an image. Choose a PNG or JPG file.")
            return
        self._customise(background_image=filename)

    def _clear_background(self):
        self._customise(background_image=None)

    def _choose_border(self):
        filename, _ = QFileDialog.getOpenFileName(
            self.window(), "Choose a border image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp);;All files (*)")
        if not filename:
            return
        try:
            with Image.open(filename) as probe:
                probe.verify()
        except (OSError, ValueError):
            QMessageBox.information(self.window(), "Invalid image",
                                    "This file could not be read as an image. Choose a PNG or JPG file.")
            return
        self._customise(frame=True, frame_image=filename)

    def _clear_border(self):
        self._customise(frame_image=None)

    def _sync_controls(self):
        self._syncing = True
        try:
            self.preset_combo.setCurrentIndex(self.preset_combo.findData(self.options.preset))
            for key, card in self.preset_cards.items():
                card.setChecked(key == self.options.preset)
            self.shape_combo.setCurrentIndex(self.shape_combo.findData(self.options.module_shape))
            self.quiet_combo.setCurrentIndex(self.quiet_combo.findData(self.options.quiet_zone_modules))
            self.size_combo.setCurrentIndex(self.size_combo.findData(self.options.module_pixels))
            self.border_width_combo.setCurrentIndex(
                self.border_width_combo.findData(self.options.frame_width_modules))
            self.filter_combo.setCurrentIndex(self.filter_combo.findData(self.options.image_filter))
            # Zhang Yuehan (2026-12-26): a selected filter replaces the closed-state prompt.
            if self.options.image_filter != "none" and hasattr(self.filter_combo, "_clear_placeholder"):
                self.filter_combo._clear_placeholder()
            self.frame_check.setChecked(self.options.frame)
            self.dark_button.setText("Module colour")
            self.light_button.setText("Background colour")
            self.dark_button.setToolTip(f"QR module colour: {self.options.dark_color}")
            self.light_button.setToolTip(f"Background and quiet-zone colour: {self.options.light_color}")
            background = self.options.background_image
            _fit_button_text(
                self.background_button,
                f"BG: {Path(background).name}" if background else "Choose background",
                middle=background is not None)
            self.background_button.setToolTip(
                "Pictures stay on this computer. The quiet zone stays solid and a light wash protects contrast."
                if background else "Place a local picture behind the QR modules.")
            self.clear_background_button.setEnabled(background is not None)
            border = self.options.frame_image
            _fit_button_text(
                self.border_button,
                f"Border: {Path(border).name}" if border else "Choose border",
                middle=border is not None)
            self.border_button.setToolTip(
                "Pictures stay on this computer. The quiet zone stays solid."
                if border else "Place a local picture around the quiet zone as a border.")
            self.border_button.setEnabled(self.options.frame)
            self.clear_border_button.setEnabled(self.options.frame and border is not None)
            self.summary.setText(appearance_summary(self.options))
            scenarios = preset_scenarios(self.options.preset)
            self.description.setText(preset_description(self.options.preset))
            self.scenarios_label.setText(scenarios)
            self.export_label.setText(self._export_size_text())
            report = assess_risk(self.options)
            self.warning_label.setText("\n".join(report.problems))
            self.warning_label.setVisible(not report.safe)
            fixes = list(dict.fromkeys(f"Fix: {finding.fix}" for finding in report.findings))
            self.fix_label.setText("\n".join(fixes) if fixes else "")
            self.fix_label.setVisible(bool(fixes))
            # Zhang Yuehan (2026-12-26): hide the empty warning band when there
            # are no findings, and size it to its content otherwise so there is
            # neither an awkward blank gap nor overlapping text.
            has_result = self.result is not None and self.result.matrix is not None
            self.risk_box.setVisible(has_result and not report.safe)
            if has_result and not report.safe:
                needed = (self.warning_label.sizeHint().height()
                          + (self.fix_label.sizeHint().height() if fixes else 0) + 12)
                self.risk_box.setFixedHeight(min(150, max(46, needed)))
        finally:
            self._syncing = False

    def _export_size_text(self) -> str:
        """Show the concrete exported PNG size so module-size changes are visible."""
        text = f"Saved PNG: {self.options.module_pixels} px per module"
        if self.result is None or self.result.matrix is None:
            return text + "."
        side = self.result.matrix.shape[0] + 2 * (
            self.options.quiet_zone_modules + frame_margin_modules(self.options))
        pixels = side * self.options.module_pixels
        return f"{text} ({pixels} x {pixels} px)."

    def _redraw(self):
        self._sync_controls()
        ready = self.result is not None and self.result.matrix is not None
        self.preview_spacer.setVisible(ready)
        self.canvas.setVisible(ready)
        self.placeholder.setVisible(not ready)
        self.info_card.setVisible(ready)
        self.summary.setVisible(ready)
        self.export_label.setVisible(ready)
        self.description.setVisible(ready)
        self.scenarios_label.setVisible(ready and bool(self.scenarios_label.text()))
        if not ready:
            self.warning_label.setVisible(False)
            self.fix_label.setVisible(False)
            self.validation_label.setVisible(False)
            self.axes.clear()
            self.axes.set_axis_off()
            self.canvas.draw()
            self.save_button.setEnabled(False)
            return
        try:
            if self.options.image_filter == "none":
                draw_appearance(self.axes, self.result.matrix, self.options)
            else:
                rendered = render_filtered_image(self.result.matrix, self.options)
                self.axes.clear()
                self.axes.imshow(rendered.image)
                self.axes.set_axis_off()
        except (OSError, ValueError) as error:
            self.warning_label.setText(f"Background image could not be loaded: {error}")
            self.warning_label.setVisible(True)
            self.axes.clear()
            self.axes.set_axis_off()
            self.canvas.draw()
            self.save_button.setEnabled(False)
            return
        self.canvas.draw()
        self.save_button.setEnabled(True)

    def save_current(self):
        if self.result is None or self.result.matrix is None:
            return None
        if self.options.image_filter == "none":
            figure = render_appearance(self.result.matrix, self.options)
        else:
            figure = render_filtered_figure(self.result.matrix, self.options)
        try:
            artifact = save_png_dialog(self.window(), figure)
        finally:
            figure.clear()
        if artifact is not None:
            path = Path(artifact) if isinstance(artifact, (str, Path)) else Path(artifact.path)
            if path.is_file():
                expected = self.request.text if self.request is not None else ""
                self._last_validation = validate_styled_png(path, expected)
                self.validation_label.setText(self._last_validation.note)
                self.validation_label.setStyleSheet(
                    tone_stylesheet("success" if self._last_validation.passed else "warning"))
                self.validation_label.setVisible(True)
        return artifact

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "controls_widget"):
            # Keep the left options column at 34% of the card width regardless
            # of button labels or uploaded picture paths.
            left = max(280, int((self.width() - 48) * 0.34))
            self.controls_widget.setFixedWidth(left)
            _refit_buttons((self.background_button, self.clear_background_button,
                            self.border_button, self.clear_border_button))

    def dispose(self):
        self.canvas.close()
        self.figure.clear()

    def closeEvent(self, event):
        self.dispose()
        super().closeEvent(event)
