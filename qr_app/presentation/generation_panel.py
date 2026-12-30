"""Text submission, mask selection, result state and the caller-owned Qt canvas."""

from enum import StrEnum
import json
import logging

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QAbstractItemView, QBoxLayout, QComboBox, QHeaderView, QTableWidget, QTableWidgetItem, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSizePolicy,
    QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from ..models import QRRequest, QRResult, Source
from ..service import QRService
from ..extensions.version_selector import get_candidate_plans
from .png_dialog import save_png_dialog
from .renderer import draw_matrix
from .gui_messages import generation_error_text, generation_warning_texts
from .jelly_button import JellyButton
from .controls import PreviewLabel, RoundedComboBox, section_heading
from .icons import line_icon
from .theme import TOKENS, tone_stylesheet

_LOGGER = logging.getLogger(__name__)


class _EncodingFields(QWidget):
    """Stack selectors when the user narrows the settings pane or the window."""

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.fields = QVBoxLayout(self)
        self.fields.setContentsMargins(0, 0, 0, 0)
        self.fields.setSpacing(10)
        self.pair = QBoxLayout(QBoxLayout.LeftToRight)
        self.pair.setSpacing(12)
        self.fields.addLayout(self.pair)

    def add_selector(self, title, combo, *, full_width=False):
        field = QWidget()
        layout = QVBoxLayout(field)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        label = _label(title, name="fieldLabel")
        label.setBuddy(combo)
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(3)
        combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout.addWidget(label)
        layout.addWidget(combo)
        if full_width:
            self.fields.insertWidget(0, field)
        else:
            self.pair.addWidget(field, stretch=1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.pair.setDirection(QBoxLayout.TopToBottom if self.width() < 300 else QBoxLayout.LeftToRight)


class GenerationState(StrEnum):
    EMPTY = "empty"
    EDITING = "editing"
    GENERATING = "generating"
    SUCCESS = "success"
    FAILURE = "failure"
    DISPLAY_ERROR = "display_error"


def _label(text="", *, name=None):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    if name:
        label.setObjectName(name)
    return label


def _tone(label, tone):
    label.setStyleSheet(tone_stylesheet(tone, badge=label.objectName() == "stateLabel"))


class GenerationPanel(QWidget):
    """One submission per Generate action; editing and saving never generate."""

    CAPACITY_BYTES = 17
    information_requested = pyqtSignal(str)
    analysis_changed = pyqtSignal()

    def __init__(self, service=None, parent=None, *, show_mask_analysis=True):
        super().__init__(parent)
        self.show_mask_analysis = show_mask_analysis
        self.service = service if service is not None else QRService()
        capabilities = getattr(self.service, "capabilities", frozenset())
        self.has_mask_selection = isinstance(capabilities, (set, frozenset)) and "mask_selection" in capabilities
        self.has_version_selection = isinstance(capabilities, (set, frozenset)) and "version_ecc" in capabilities
        self.submitted_request = None
        self.last_result = None
        self.last_saved_artifact = None
        self.state = GenerationState.EMPTY
        self.busy = False
        self.saving = False
        self.display_error = False
        self._disposed = False
        self._controls_locked = False
        self._focus_before_busy = None
        self.setObjectName("generationPanel")
        # A neutral, non-Tab-stop focus target while action buttons are locked.
        self.setFocusPolicy(Qt.ClickFocus)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumSize(316, 520)
        outer = QVBoxLayout(self)
        margin = TOKENS["space_page"]
        outer.setContentsMargins(margin, margin, margin, 24)
        outer.setSpacing(TOKENS["space_card"])
        heading = QVBoxLayout()
        heading.setSpacing(8)
        self.header_row = QBoxLayout(QBoxLayout.LeftToRight)
        title = "Mask Analysis" if self.has_mask_selection and show_mask_analysis else "Generate QR"
        self.header_row.addWidget(_label(title, name="pageTitle"), stretch=1)
        heading.addLayout(self.header_row)
        subtitle = ("Compare eight masks, inspect penalty scores and choose Auto or a manual mask."
                    if self.has_mask_selection and show_mask_analysis
                    else "Turn a short message or URL into a QR code.")
        heading.addWidget(_label(subtitle, name="subtitle"))
        outer.addLayout(heading)

        splitter = QSplitter(Qt.Horizontal)
        self.splitter = splitter
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(20)
        outer.addWidget(splitter, stretch=1)
        inputs = QWidget()
        groups = QVBoxLayout(inputs)
        groups.setContentsMargins(0, 0, 0, 0)
        groups.setSpacing(16)
        input_card = QFrame()
        groups.addWidget(input_card, stretch=1)
        self.input_card = input_card
        input_card.setObjectName("inputCard")
        input_card.setMinimumWidth(230)
        left = QVBoxLayout(input_card)
        left.setContentsMargins(20, 20, 20, 20)
        left.setSpacing(12)
        text_heading = section_heading("Content", "text")
        left.addLayout(text_heading)
        self.text_input = QPlainTextEdit()
        self.text_input.setObjectName("textInput")
        self.text_input.setAccessibleName("Text to encode")
        self.text_input.setPlaceholderText("Enter a short message or URL...")
        self.text_input.setMinimumHeight(96 if self.has_version_selection else 128)
        self.text_input.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        left.addWidget(self.text_input, stretch=1)
        self.byte_hint = _label(name="byteHint")
        left.addWidget(self.byte_hint)
        # E01 controls and draft tracking: December 2026.
        if self.has_version_selection:
            options = QFrame()
            options.setObjectName("inputCard")
            groups.addWidget(options)
            left = QVBoxLayout(options)
            left.setContentsMargins(20, 20, 20, 20)
            left.setSpacing(16)
            left.addLayout(section_heading("Encoding", "tune"))
        self.encoding_controls = _EncodingFields()
        self.mode_combo = RoundedComboBox()
        self.mode_combo.setAccessibleName("QR generation mode")
        self.mode_combo.addItem("Extended", "extended")
        self.mode_combo.addItem("Baseline", "baseline")
        # Zhang Yuehan (2026-12-26): plain sentences and simple version labels.
        self.mode_combo.setToolTip("Baseline fixes V1 / L / Mask 0. Extended enables version and ECC selection.")
        self.version_combo = RoundedComboBox()
        self.version_combo.setAccessibleName("QR version")
        self.version_combo.addItem("Auto", "auto")
        self.version_combo.addItem("21 × 21", 1)
        self.version_combo.addItem("25 × 25", 2)
        self.version_combo.setToolTip("Auto chooses the smallest version that fits at the selected ECC.")
        self.ecc_combo = RoundedComboBox()
        self.ecc_combo.setAccessibleName("QR error correction level")
        self.ecc_combo.addItem("Auto", "auto")
        self.ecc_combo.setToolTip("Auto tries L, M, Q, H in that order. Manual levels are never lowered.")
        for level in ("L", "M", "Q", "H"):
            self.ecc_combo.addItem(level, level)
        self.encoding_controls.add_selector("Mode", self.mode_combo, full_width=True)
        self.encoding_controls.add_selector("Version", self.version_combo)
        self.encoding_controls.add_selector("Error correction", self.ecc_combo)
        self.encoding_controls.setVisible(self.has_version_selection)
        left.addWidget(self.encoding_controls)
        self.mask_combo = RoundedComboBox()
        self.mask_combo.setAccessibleName("QR mask selection")
        self.mask_combo.addItem("Auto · lowest penalty", "auto")
        for mask in range(8):
            self.mask_combo.addItem(f"Mask {mask}", mask)
        if not self.has_version_selection:
            self.mask_combo.addItem("Baseline · Mask 0", "baseline")
        mask_label = _label("Mask", name="fieldLabel")
        mask_label.setBuddy(self.mask_combo)
        left.addWidget(mask_label)
        left.addWidget(self.mask_combo)
        mask_label.setVisible(self.has_mask_selection and show_mask_analysis)
        self.mask_combo.setVisible(self.has_mask_selection and show_mask_analysis)
        buttons = QHBoxLayout()
        self.generate_button = JellyButton("Generate", primary=True)
        self.generate_button.setObjectName("generateButton")
        self.generate_button.setIcon(line_icon("brand"))
        self.clear_button = JellyButton("Clear input")
        self.clear_button.setObjectName("clearButton")
        buttons.addWidget(self.generate_button, stretch=1)
        buttons.addWidget(self.clear_button)
        left.addLayout(buttons)
        self.input_rules_button = QPushButton("Input rules  →")
        self.input_rules_button.setObjectName("inputRulesButton")
        self.input_rules_button.setAccessibleName("Read input rules")
        self.input_rules_button.clicked.connect(lambda: self.information_requested.emit("input"))
        text_heading.addWidget(self.input_rules_button)
        splitter.addWidget(inputs)

        result_card = QFrame()
        self.result_card = result_card
        result_card.setObjectName("resultCard")
        result_card.setMinimumWidth(240)
        right = QVBoxLayout(result_card)
        right.setContentsMargins(20, 20, 20, 20)
        right.setSpacing(16)
        top = section_heading("Preview", "qr")
        self.state_label = _label("Ready", name="stateLabel")
        self.state_label.setAlignment(Qt.AlignCenter)
        self.state_label.setWordWrap(False)
        self.state_label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        top.addWidget(self.state_label)
        right.addLayout(top)
        self.status_label = _label(name="statusLabel")
        right.addWidget(self.status_label)
        self.result_stack = QStackedWidget()
        self.result_stack.setMinimumHeight(260)
        self.result_stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.placeholder = PreviewLabel("Your QR code will appear here.", "qr", "emptyPreview")
        self.placeholder.setMinimumHeight(260)
        self.placeholder.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.result_stack.addWidget(self.placeholder)
        self.figure = Figure(figsize=(4, 4), dpi=128, facecolor="white", layout="none")
        self.axes = self.figure.add_axes((0, 0, 1, 1))
        self.axes.set_axis_off()
        self.canvas = FigureCanvasQTAgg(self.figure)
        # A canvas reports its last pixel size as sizeHint. Do not let that
        # feedback force the scroll area taller after revealing a result.
        self.canvas.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.canvas.setAccessibleName("Generated QR image")
        self.result_stack.addWidget(self.canvas)
        right.addWidget(self.result_stack, stretch=1)
        self.details_label = _label(name="resultDetails")
        self.details_label.hide()
        self.details_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        right.addWidget(self.details_label)
        self.scores_table = QTableWidget(0, 6)
        self.scores_table.setAccessibleName("Penalty scores for all eight masks")
        self.scores_table.setHorizontalHeaderLabels(["Mask", "N1", "N2", "N3", "N4", "Total"])
        self.scores_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.scores_table.verticalHeader().hide()
        self.scores_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.scores_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.scores_table.setFocusPolicy(Qt.NoFocus)
        self.scores_table.setFixedHeight(266)
        self.scores_table.hide()
        right.addWidget(self.scores_table)
        self.balance_label = _label(name="maskBalance")
        self.balance_label.hide()
        right.addWidget(self.balance_label)
        self.warning_label = _label(name="resultWarnings")
        _tone(self.warning_label, "warning")
        self.warning_label.hide()
        right.addWidget(self.warning_label)
        self.save_button = JellyButton("Save PNG")
        self.save_button.setObjectName("saveButton")
        self.save_button.setIcon(line_icon("download"))
        right.addWidget(self.save_button)
        self.export_label = _label(name="exportStatus")
        self.export_label.hide()
        right.addWidget(self.export_label)
        splitter.addWidget(result_card)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 5)
        splitter.setSizes([432, 488])
        self.setTabOrder(self.clear_button, self.input_rules_button)
        self.setTabOrder(self.input_rules_button, self.save_button)
        guide = QFrame()
        guide.setObjectName("inputGuide")
        note = QHBoxLayout(guide)
        note.setContentsMargins(0, 0, 0, 0)
        note.addWidget(_label("Processed locally. Only Generate submits your text. Saved PNGs contain the encoded content. "
                              "Check links before opening them.", name="privacyNote"))
        outer.addWidget(guide)

        self.mask_combo.currentIndexChanged.connect(self._input_changed)
        self.mode_combo.currentIndexChanged.connect(self._mode_changed)
        self.version_combo.currentIndexChanged.connect(self._input_changed)
        self.ecc_combo.currentIndexChanged.connect(self._input_changed)
        self.text_input.textChanged.connect(self._input_changed)
        self.generate_button.clicked.connect(self.generate)
        self.clear_button.clicked.connect(self.clear_input)
        self.save_button.clicked.connect(self.save_current)
        self._input_changed()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "splitter"):
            orientation = Qt.Vertical if self.width() < 740 else Qt.Horizontal
            if self.splitter.orientation() != orientation:
                self.splitter.setOrientation(orientation)
            self.header_row.setDirection(QBoxLayout.TopToBottom if self.width() < 520 else QBoxLayout.LeftToRight)

    def input_text(self):
        # QTextDocument.toPlainText replaces non-breaking spaces with ordinary
        # spaces. Reading blocks preserves Latin-1 bytes; GUI paragraphs use LF.
        lines = []
        block = self.text_input.document().firstBlock()
        while block.isValid():
            lines.append(block.text())
            block = block.next()
        return "\n".join(lines)

    def _status(self, text, badge, tone="muted"):
        self.status_label.setText(text)
        self.state_label.setText(badge)
        _tone(self.status_label, tone)
        _tone(self.state_label, tone)

    def _update_controls(self):
        locked = self.busy or self.saving
        enabled = {self.generate_button: not locked,
                   self.clear_button: not locked and bool(self.input_text()),
                   self.save_button: not locked and self.state == GenerationState.SUCCESS}
        focus = QApplication.focusWidget()
        if locked and not self._controls_locked:
            self._focus_before_busy = focus if focus in enabled else None
        self._controls_locked = locked
        for button in enabled:
            button.set_busy(locked)
        if focus in enabled and not enabled[focus] and focus.hasFocus():
            # Otherwise Qt walks through disabled actions onto Input rules.
            target = self if locked else self.text_input
            target.setFocus(Qt.OtherFocusReason)
        for button, available in enabled.items():
            button.setEnabled(available)
        self.text_input.setReadOnly(locked)
        extended = not self.has_version_selection or self.mode_combo.currentData() == "extended"
        self.mode_combo.setEnabled(not locked and self.has_version_selection)
        self.version_combo.setEnabled(not locked and extended and self.has_version_selection)
        self.ecc_combo.setEnabled(not locked and extended and self.has_version_selection)
        self.mask_combo.setEnabled(not locked and extended and self.has_mask_selection)
        if not locked:
            previous = self._focus_before_busy
            self._focus_before_busy = None
            if previous is not None and previous.isEnabled() and self.isVisible() and self.hasFocus():
                previous.setFocus(Qt.OtherFocusReason)

    def _mask_settings(self):
        if self.has_version_selection:
            if self.mode_combo.currentData() == "baseline":
                return "baseline", 0
            return "extended", self.mask_combo.currentData() if self.has_mask_selection else 0
        choice = self.mask_combo.currentData() if self.has_mask_selection else "baseline"
        return ("baseline", 0) if choice == "baseline" else ("extended", choice)

    def _version_settings(self):
        if not self.has_version_selection or self.mode_combo.currentData() == "baseline":
            return 1, "L"
        return self.version_combo.currentData(), self.ecc_combo.currentData()

    def _mode_changed(self):
        baseline = self.mode_combo.currentData() == "baseline"
        for combo, value in ((self.version_combo, 1 if baseline else "auto"),
                             (self.ecc_combo, "L" if baseline else "auto"),
                             (self.mask_combo, 0 if baseline else "auto")):
            combo.blockSignals(True)
            combo.setCurrentIndex(combo.findData(value))
            combo.blockSignals(False)
        self._input_changed()

    def _draft_matches(self):
        request = self.submitted_request
        return (request is not None and request.text == self.input_text()
                and (request.mode, request.mask_id) == self._mask_settings()
                and (request.version, request.ecc_level) == self._version_settings())

    def _input_changed(self):
        text = self.input_text()
        capacity = self.CAPACITY_BYTES
        if self.has_version_selection:
            try:
                candidates = get_candidate_plans(*self._version_settings(), self._mask_settings()[0])
                capacity = max(p.capacity_bytes for p in candidates)
            except Exception:
                # Never let a broken resource escape a Qt slot or invent a capacity.
                capacity = None
        try:
            length = len(text.encode("iso-8859-1", errors="strict"))
        except UnicodeEncodeError as error:
            self.byte_hint.setText(f"Unsupported character U+{ord(text[error.start]):04X} "
                                   f"at position {error.start}. Use ISO-8859-1 text.")
            _tone(self.byte_hint, "error")
        else:
            hint = f"{length} / {capacity} bytes" if capacity is not None else f"{length} bytes · capacity unavailable"
            over_capacity = capacity is not None and length > capacity
            if over_capacity:
                hint += f" — exceeds capacity by {length - capacity}. Shorten text or change version/ECC."
            elif text and text.isspace():
                hint += " — whitespace-only content"
            self.byte_hint.setText(hint)
            _tone(self.byte_hint, "error" if over_capacity else "muted")
        if not self.busy:
            if self.last_result is not None and self._draft_matches():
                self._show_result_status()
            elif self.submitted_request is not None:
                self.state = GenerationState.EDITING
                self._status("Input or QR settings changed. The result below belongs to the previous submission. "
                             "Click Generate to update it.", "Not updated", "warning")
            else:
                self.state = GenerationState.EDITING if text else GenerationState.EMPTY
                self._status("Click Generate to submit this text." if text else "Enter your content, then click Generate.",
                             "Editing" if text else "Ready")
        self._update_controls()

        self.analysis_changed.emit()

    def _clear_image(self, message):
        self.axes.clear()
        self.axes.set_axis_off()
        self.placeholder.setText(message)
        self.result_stack.setCurrentWidget(self.placeholder)

    def _show_result_status(self):
        result = self.last_result
        if not result.generation_success:
            self.state = GenerationState.FAILURE
            self._status(generation_error_text(result), "Could not generate", "error")
        elif self.display_error:
            self.state = GenerationState.DISPLAY_ERROR
            self._status("QR generation succeeded, but the image could not be displayed. Please try again.",
                         "Image unavailable", "error")
        else:
            self.state = GenerationState.SUCCESS
            self._status("Your QR code is ready to save.", "Generated", "success")

    def _show_details(self):
        self.details_label.show()
        result = self.last_result
        request = self.submitted_request
        # Zhang Yuehan (2026-12-26): show only parameters that help the user
        # understand the QR code. Request ID and log status stay in the CSV log.
        lines = []
        if result.plan is not None:
            lines.append(f"V{result.plan.version}  |  ECC {result.plan.ecc_level}  |  "
                         f"Mask {result.mask_id if result.mask_id is not None else 'unresolved'}  |  "
                         f"{result.plan.matrix_size} × {result.plan.matrix_size}  |  "
                         f"Capacity: {result.plan.capacity_bytes} bytes")
        byte_length = result.byte_length if result.byte_length is not None else "unresolved"
        lines.append(f"Bytes: {byte_length}  |  Completed steps: {len(result.trace_steps)}")
        lines.append("Submitted text: " + json.dumps(request.text, ensure_ascii=False))
        if result.penalty_scores and self.show_mask_analysis:
            lines.append(f"Selected mask penalty: {result.penalty_scores[result.mask_id].total} (lower is better)")
        self.scores_table.setRowCount(len(result.penalty_scores))
        for row, (mask, score) in enumerate(result.penalty_scores.items()):
            values = (f"{mask} *" if mask == result.mask_id else str(mask),
                      score.n1, score.n2, score.n3, score.n4, score.total)
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignCenter)
                font = item.font()
                font.setBold(mask == result.mask_id)
                item.setFont(font)
                self.scores_table.setItem(row, col, item)
            self.scores_table.setRowHeight(row, 28)
        self.scores_table.setVisible(bool(result.penalty_scores) and self.show_mask_analysis)
        show_balance = bool(result.penalty_scores) and self.show_mask_analysis and result.matrix is not None
        self.balance_label.setVisible(show_balance)
        if show_balance:
            dark = int(result.matrix.sum())
            total = result.matrix.size
            self.balance_label.setText(
                f"Selected mask: {dark}/{total} dark modules ({100 * dark / total:.2f}%).\n"
                "N4 adds 10 points for each full 5 percentage points away from 50%. "
                "Between 45% and 55% (exclusive), N4 is 0. The quiet zone is excluded.")
        self.details_label.setText("\n".join(lines))
        warnings = generation_warning_texts(result)
        self.warning_label.setText("\n".join(warnings))
        self.warning_label.setVisible(bool(warnings))

    def generate(self):
        if self.busy or self.saving:
            return None
        mode, mask_id = self._mask_settings()
        version, ecc_level = self._version_settings()
        request = QRRequest(text=self.input_text(), source=Source.GUI, mode=mode, mask_id=mask_id,
                            version=version, ecc_level=ecc_level)
        self.submitted_request = request
        self.last_result = None
        self.last_saved_artifact = None
        self.display_error = False
        self.busy = True
        self.state = GenerationState.GENERATING
        self.export_label.hide()
        self.export_label.clear()
        self.warning_label.hide()
        self.scores_table.hide()
        self.balance_label.hide()
        self.details_label.hide()
        self.details_label.clear()
        self._clear_image("Generating QR...")
        self._status("Generating from the submitted text...", "Generating")
        self._update_controls()
        try:
            try:
                result = self.service.generate_qr(request)
                if not isinstance(result, QRResult) or result.request_id != request.request_id:
                    raise ValueError("Service returned a mismatched request result")
            except Exception:
                _LOGGER.debug("GUI generation failed", exc_info=True)
                self.state = GenerationState.FAILURE
                self._clear_image("No QR was generated for this request.")
                self._status("Could not complete this request. Please try again.", "Could not generate", "error")
                return None
            self.last_result = result
            self._show_details()
            if result.generation_success:
                try:
                    draw_matrix(self.axes, result.matrix)
                    self.canvas.draw()
                    self.result_stack.setCurrentWidget(self.canvas)
                except Exception:
                    _LOGGER.debug("GUI rendering failed", exc_info=True)
                    self.display_error = True
                    self._clear_image("Image unavailable. Please try Generate again.")
            else:
                self._clear_image("No QR was generated for this request.")
            self._show_result_status()
            return result
        finally:
            self.busy = False
            self._update_controls()
            self.analysis_changed.emit()
            # An injected service may have changed the draft during its call.
            if not self._draft_matches():
                self._input_changed()

    def clear_input(self):
        if not self.busy and not self.saving:
            self.text_input.clear()

    def save_current(self):
        if not self.save_button.isEnabled():
            return None
        self.saving = True
        self.export_label.hide()
        self.export_label.clear()
        self._update_controls()
        try:
            artifact = save_png_dialog(self.window(), self.figure)
            if artifact is not None:
                self.last_saved_artifact = artifact
                self.export_label.show()
                self.export_label.setText(f"PNG saved: {artifact.path}")
                _tone(self.export_label, "success")
            return artifact
        except Exception:
            _LOGGER.debug("GUI PNG action failed", exc_info=True)
            self.export_label.show()
            self.export_label.setText("PNG could not be saved. Your QR is still available. Please try again.")
            _tone(self.export_label, "error")
            return None
        finally:
            self.saving = False
            self._update_controls()

    def dispose(self):
        if not self._disposed:
            self.canvas.close()
            self.figure.clear()
            self._disposed = True

    def closeEvent(self, event):
        self.dispose()
        super().closeEvent(event)
