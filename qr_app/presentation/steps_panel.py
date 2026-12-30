"""Step-by-step teaching view built from the latest generation trace."""

import json

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt5.QtCore import Qt, QEvent, pyqtSignal
from PyQt5.QtGui import QBrush, QColor
from PyQt5.QtWidgets import (
    QFrame, QGridLayout, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit,
    QProgressBar, QPushButton, QSizePolicy, QSplitter, QVBoxLayout, QWidget,
)

from ..extensions.step_explainer import build_step_views, last_matrix_at, render_step_card
from .png_dialog import save_png_dialog
from .renderer import draw_matrix, render_qr
from .theme import TOKENS
from .controls import section_heading
from .icons import line_icon

_STAGE_COLORS = (
    TOKENS["subtle"], TOKENS["selection"], TOKENS["mint"], TOKENS["peach"], TOKENS["subtle"],
)


def _label(text="", name=None):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setWordWrap(True)
    if name:
        widget.setObjectName(name)
    return widget


class StepsPanel(QWidget):
    """Read-only guided walkthrough; never calls the QR generation service."""

    information_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("stepsPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumWidth(320)
        self.setFocusPolicy(Qt.StrongFocus)
        self.request = None
        self.result = None
        self.views = ()
        self.current = 0
        self.current_matrix = None
        self._populating = False
        self._row_to_step = {}
        self._step_to_row = {}

        # Zhang Yuehan (2026-12-26): keep the original two-column layout in
        # every state, with compact top-aligned step content and no corner badge.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.setSpacing(10)
        outer.addWidget(_label("Step Guide", "pageTitle"))
        outer.addWidget(_label("Inspect the real steps recorded while generating the latest QR code.", "subtitle"))
        self.status = _label("Generate a QR code in Generate QR to see its step-by-step construction.")
        self.status.setObjectName("maskSummary")
        outer.addWidget(self.status)

        splitter = QSplitter(Qt.Horizontal)
        self.splitter = splitter
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(16)
        # Zhang Yuehan (2026-12-26): a fixed workspace height keeps the white
        # card still when switching between short and long step payloads or
        # between steps with and without a matrix snapshot.
        splitter.setFixedHeight(540)
        self._splitter_orientation = Qt.Horizontal
        left = QFrame()
        left.setObjectName("inputCard")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(16, 16, 16, 16)
        left_layout.setSpacing(10)
        left_layout.addLayout(section_heading("Captured steps", "steps"))
        self.step_list = QListWidget()
        self.step_list.setObjectName("stepList")
        self.step_list.setAccessibleName("Captured QR generation steps")
        self.step_list.setSelectionMode(QListWidget.SingleSelection)
        self.step_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_layout.addWidget(self.step_list, stretch=1)
        nav = QGridLayout()
        nav.setSpacing(6)
        self.first_button = QPushButton("First")
        self.prev_button = QPushButton("Previous")
        self.next_button = QPushButton("Next")
        self.last_button = QPushButton("Last")
        for button in (self.first_button, self.prev_button, self.next_button, self.last_button):
            button.setObjectName("stepNavButton")
        nav.addWidget(self.first_button, 0, 0)
        nav.addWidget(self.prev_button, 0, 1)
        nav.addWidget(self.next_button, 1, 0)
        nav.addWidget(self.last_button, 1, 1)
        left_layout.addLayout(nav)
        left.setMinimumWidth(230)
        splitter.addWidget(left)

        right = QFrame()
        right.setObjectName("resultCard")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(16, 12, 16, 12)
        right_layout.setSpacing(6)
        self.phase_label = _label(name="stepPhase")
        self.phase_label.setWordWrap(False)
        # Zhang Yuehan (2026-12-26): the phase banner keeps one fixed size on
        # every step so it never grows taller or wider between phases.
        self.phase_label.setFixedHeight(30)
        self.phase_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.phase_label.setCursor(Qt.PointingHandCursor)
        self.phase_label.setToolTip("Click to jump to the first step of this phase")
        self.phase_label.installEventFilter(self)
        right_layout.addWidget(self.phase_label)

        # Zhang Yuehan (2026-12-26): the title, explanation and matrix snapshot
        # form one continuous content block under the phase banner. Steps with
        # a matrix show it directly after the explanation. Steps without one
        # end after the explanation instead of leaving an empty slot.
        self.content_block = QWidget()
        content_layout = QVBoxLayout(self.content_block)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(6)
        content_layout.setAlignment(Qt.AlignTop)
        self.title_label = _label("No step selected", "stepTitle")
        self.explanation_label = _label()
        self.title_label.setAlignment(Qt.AlignTop)
        self.explanation_label.setAlignment(Qt.AlignTop)
        self.title_label.setWordWrap(True)
        self.explanation_label.setWordWrap(True)
        self.title_label.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.explanation_label.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        content_layout.addWidget(self.title_label)
        content_layout.addWidget(self.explanation_label)

        self.figure = Figure(figsize=(3.6, 3.6), dpi=128, facecolor="white", layout="none")
        self.axes = self.figure.add_axes((0, 0, 1, 1))
        self.axes.set_axis_off()
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.canvas.setFixedHeight(126)
        self.canvas.setAccessibleName("Step matrix preview")
        content_layout.addWidget(self.canvas)
        self.matrix_note = _label(name="stepMatrixNote")
        self.matrix_note.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        content_layout.addWidget(self.matrix_note)

        self.empty_preview_box = _label(
            "Step explanation and matrix preview\nappear here", name="placeholder")
        self.empty_preview_box.setAlignment(Qt.AlignCenter)
        self.empty_preview_box.setMinimumHeight(160)
        self.empty_preview_box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.empty_data_box = _label("Step data appears here", name="placeholder")
        self.empty_data_box.setAlignment(Qt.AlignCenter)
        self.empty_data_box.setMinimumHeight(90)
        self.empty_data_box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        content_layout.addWidget(self.empty_preview_box, stretch=4)
        content_layout.addWidget(self.empty_data_box, stretch=1)
        content_layout.addStretch(1)
        right_layout.addWidget(self.content_block, stretch=1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("stepProgress")
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setCursor(Qt.PointingHandCursor)
        self.progress_bar.setToolTip("Click to jump to a step")
        self.progress_bar.installEventFilter(self)

        self.payload_title = _label("Step data", "sectionTitle")
        self.payload_title.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        right_layout.addWidget(self.payload_title)
        self.payload_text = QPlainTextEdit()
        self.payload_text.setReadOnly(True)
        self.payload_text.setAccessibleName("Step payload")
        self.payload_text.setFixedHeight(100)
        right_layout.addWidget(self.payload_text)
        # Zhang Yuehan (2026-12-26): the progress bar sits immediately below
        # Step data and directly above Save step PNG with no flexible gap.
        right_layout.addWidget(self.progress_bar)
        self.save_button = QPushButton("Save step PNG")
        self.save_button.setObjectName("stepSaveButton")
        self.save_button.setEnabled(False)
        self.save_button.setIcon(line_icon("download"))
        right_layout.addWidget(self.save_button, alignment=Qt.AlignLeft)
        right.setMinimumWidth(300)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 5)
        outer.addWidget(splitter)
        guide = QFrame()
        guide.setObjectName("inputGuide")
        guidance = QVBoxLayout(guide)
        guidance.setContentsMargins(16, 10, 16, 10)
        guidance.setSpacing(6)
        guidance.addWidget(_label("Good to know", name="guideTitle"))
        guidance.addWidget(_label("Saved step PNGs include a four-module quiet zone. "
                                  "Reports contain the original input and reversible encoding data.",
                                  name="fieldHint"))
        guidance.addWidget(_label("Use the Left and Right arrow keys, or Home and End, to move "
                                  "between steps. Click the progress bar or the phase banner "
                                  "to jump to a step.",
                                  name="fieldHint"))
        self.rules_button = QPushButton("Step guide rules  →")
        self.rules_button.setObjectName("stepsRulesButton")
        self.rules_button.setAccessibleName("Read step guide rules")
        self.rules_button.clicked.connect(lambda: self.information_requested.emit("step_guide"))
        guidance.addWidget(self.rules_button, alignment=Qt.AlignLeft)
        outer.addWidget(guide)
        outer.addStretch(1)

        self.step_list.currentRowChanged.connect(self._select_row)
        self.first_button.clicked.connect(lambda: self._select_index(0))
        self.prev_button.clicked.connect(lambda: self._select_index(self.current - 1))
        self.next_button.clicked.connect(lambda: self._select_index(self.current + 1))
        self.last_button.clicked.connect(lambda: self._select_index(len(self.views) - 1))
        self.save_button.clicked.connect(self.save_current)
        self._set_workspace_ready(False)
        self._update_buttons()

    def _set_workspace_ready(self, ready):
        for widget in (self.progress_bar, self.payload_title,
                       self.payload_text, self.save_button):
            widget.setVisible(ready)
        self.empty_preview_box.setVisible(not ready)
        self.empty_data_box.setVisible(not ready)
        self.phase_label.setVisible(ready)
        if not ready:
            self.phase_label.clear()
            self.phase_label.setStyleSheet("")
            self.title_label.setText("No step selected")
            self.explanation_label.setText("Generate a QR code in Generate QR to see its step-by-step construction.")
            self.canvas.setVisible(False)
            self.matrix_note.setVisible(False)
            self.axes.clear()
            self.axes.set_axis_off()
            self.canvas.draw()
            self.step_list.clear()
            hint = QListWidgetItem("No captured steps yet.\nGenerate a QR code first.")
            hint.setFlags(Qt.NoItemFlags)
            hint.setForeground(QColor(TOKENS["secondary"]))
            self.step_list.addItem(hint)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "splitter"):
            orientation = Qt.Vertical if self.width() < 760 else Qt.Horizontal
            if orientation != self._splitter_orientation:
                self._splitter_orientation = orientation
                self.splitter.setOrientation(orientation)
                if orientation == Qt.Vertical:
                    self.splitter.setMinimumHeight(700)
                    self.splitter.setMaximumHeight(16777215)
                else:
                    self.splitter.setFixedHeight(540)

    def update_result(self, request, result, *, stale=False):
        self.request = request
        self.result = result
        self.views = build_step_views(result)
        if request is None:
            self._set_workspace_ready(False)
            self._update_buttons()
            return
        self._set_workspace_ready(bool(self.views))
        status = "Submitted text: " + json.dumps(request.text, ensure_ascii=True)
        if stale:
            status += "\nInput changed, not regenerated. These steps belong to the previous submission."
        status += (f"\nCaptured steps: {len(self.views)}"
                   if result is not None else "\nNo completed generation result yet.")
        if result is not None and not result.generation_success:
            status += f"\nGeneration failed: {result.error_code}. Partial steps are preserved."
        self.status.setText(status)
        self._populating = True
        self.step_list.clear()
        self._row_to_step = {}
        self._step_to_row = {}
        last_phase = None
        stage = -1
        for view in self.views:
            if view.phase != last_phase:
                stage += 1
                heading = QListWidgetItem(view.phase)
                heading.setFlags(Qt.ItemIsEnabled)
                heading.setBackground(QBrush(QColor(_STAGE_COLORS[stage % len(_STAGE_COLORS)])))
                font = heading.font()
                font.setBold(True)
                heading.setFont(font)
                self.step_list.addItem(heading)
                last_phase = view.phase
            row = self.step_list.count()
            item = QListWidgetItem(f"    {view.index:02d}. {view.title}")
            item.setToolTip(view.title)
            self.step_list.addItem(item)
            self._row_to_step[row] = view.index - 1
            self._step_to_row[view.index - 1] = row
        self._populating = False
        if self.views:
            self._select_index(0)
        else:
            self.current = 0
            self.current_matrix = None
            self.title_label.setText("No step available")
            self.phase_label.clear()
            self.phase_label.setStyleSheet("")
            self.explanation_label.setText("Generate a valid QR code to inspect its real steps.")
            self.payload_text.clear()
            self.matrix_note.setText("No matrix preview.")
            self.axes.clear()
            self.axes.set_axis_off()
            self.canvas.draw()
            self._update_buttons()

    def _stage_index(self, index):
        """Return the same zero-based stage index used by the left grouped list."""
        stage = -1
        last_phase = None
        for view in self.views[:index + 1]:
            if view.phase != last_phase:
                stage += 1
                last_phase = view.phase
        return max(0, stage)

    def _select_row(self, row):
        step_index = self._row_to_step.get(row)
        if not self._populating and step_index is not None:
            self._select_index(step_index)

    def _select_index(self, index):
        if not self.views:
            self._update_buttons()
            return
        self.current = max(0, min(index, len(self.views) - 1))
        self.step_list.setCurrentRow(self._step_to_row.get(self.current, -1))
        view = self.views[self.current]
        stage = self._stage_index(self.current)
        self.phase_label.setText(view.phase)
        self.phase_label.setStyleSheet(f"background-color: {_STAGE_COLORS[stage % len(_STAGE_COLORS)]};")
        self.title_label.setText(f"{view.index:02d}. {view.title}")
        self.explanation_label.setText(view.explanation)
        self.progress_bar.setMaximum(len(self.views))
        self.progress_bar.setValue(self.current + 1)
        self.payload_text.setPlainText(view.payload_text)
        if view.matrix is not None:
            matrix, source = view.matrix, view.index
        else:
            matrix, source = last_matrix_at(self.views, self.current)
        self.current_matrix = matrix
        if matrix is None:
            self.canvas.setVisible(False)
            self.matrix_note.setVisible(False)
            self.axes.clear()
            self.axes.set_axis_off()
            self.canvas.draw()
        else:
            self.canvas.setVisible(True)
            self.matrix_note.setVisible(True)
            draw_matrix(self.axes, matrix)
            self.canvas.draw()
            if source == view.index:
                self.matrix_note.setText(f"Matrix snapshot from step {source}: {matrix.shape[0]} × {matrix.shape[1]}.")
            else:
                self.matrix_note.setText(f"Latest matrix state carried from step {source}: "
                                         f"{matrix.shape[0]} × {matrix.shape[1]}.")
        self._update_buttons()

    def _update_buttons(self):
        count = len(self.views)
        self.first_button.setEnabled(count > 0 and self.current > 0)
        self.prev_button.setEnabled(count > 0 and self.current > 0)
        self.next_button.setEnabled(count > 0 and self.current < count - 1)
        self.last_button.setEnabled(count > 0 and self.current < count - 1)
        self.save_button.setEnabled(bool(self.views))

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress and self.views:
            if obj is self.progress_bar and self.progress_bar.width() > 0:
                ratio = max(0.0, min(1.0, event.pos().x() / self.progress_bar.width()))
                target = min(len(self.views) - 1, int(ratio * len(self.views)))
                self._select_index(target)
                return True
            if obj is self.phase_label:
                phase = self.views[self.current].phase
                target = next(i for i, view in enumerate(self.views) if view.phase == phase)
                self._select_index(target)
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        if self.views:
            if event.key() == Qt.Key_Right:
                self._select_index(self.current + 1)
                return
            if event.key() == Qt.Key_Left:
                self._select_index(self.current - 1)
                return
            if event.key() == Qt.Key_Home:
                self._select_index(0)
                return
            if event.key() == Qt.Key_End:
                self._select_index(len(self.views) - 1)
                return
        super().keyPressEvent(event)

    def save_current(self):
        if not self.views:
            return None
        if self.current_matrix is not None:
            figure = render_qr(self.current_matrix)
        else:
            figure = render_step_card(self.views[self.current], total=len(self.views))
        try:
            return save_png_dialog(self.window(), figure)
        finally:
            figure.clear()

    def dispose(self):
        self.canvas.close()
        self.figure.clear()

    def closeEvent(self, event):
        self.dispose()
        super().closeEvent(event)
