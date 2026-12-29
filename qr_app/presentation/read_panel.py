"""Import a QR image and show its content; no generation and no file writes."""

from enum import StrEnum
import logging
from pathlib import Path

from PyQt5.QtCore import QPointF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import (
    QApplication, QBoxLayout, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QPlainTextEdit, QPushButton, QSizePolicy, QSplitter, QVBoxLayout, QWidget,
)

from ..reading import ReadResult, ReadStatus, read_qr_image
from .controls import PreviewLabel
from .jelly_button import JellyButton
from .theme import TOKENS, tone_stylesheet

_LOGGER = logging.getLogger(__name__)
_LOGGER.addHandler(logging.NullHandler())

IMAGE_FILTER = ("Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff);;"
                "All files (*)")


class ReadState(StrEnum):
    EMPTY = "empty"
    READING = "reading"
    READ = "read"
    NO_CODE = "no_code"
    INVALID = "invalid"
    MISSING = "missing"


_STATE_TEXT = {
    ReadState.EMPTY: ("Ready", "Import a QR image to read its content.", "muted"),
    ReadState.READING: ("Reading", "Reading the selected image...", "muted"),
    ReadState.READ: ("Read", "QR content read. Check the content before using it.", "success"),
    ReadState.NO_CODE: ("No QR", "No QR code was found in this image. "
                                "Try a sharper, straight-on picture.", "warning"),
    ReadState.INVALID: ("Error", "This file could not be read as an image. "
                                 "Choose a PNG, JPG or BMP file.", "error"),
    ReadState.MISSING: ("Unavailable", "The QR reader is not installed. "
                                       "Reinstall requirements-gui.txt.", "error"),
}


def _label(text="", *, name=None):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    if name:
        label.setObjectName(name)
    return label


def _tone(label, tone):
    label.setStyleSheet(tone_stylesheet(tone, badge=label.objectName() == "stateLabel"))


def _restyle(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def _looks_like_link(text):
    lowered = text.strip().lower()
    return lowered.startswith(("http://", "https://", "www.")) or "://" in lowered[:16]


class ReadPanel(QWidget):
    """One import per Choose action; reading never generates or saves."""

    information_requested = pyqtSignal(str)

    def __init__(self, reader=None, parent=None):
        super().__init__(parent)
        self.reader = reader if reader is not None else read_qr_image
        self.state = ReadState.EMPTY
        self.last_result = None
        self.last_path = None
        self.busy = False
        self._preview = None
        self._corners = ()
        self.setObjectName("readPanel")
        # A neutral, non-Tab-stop focus target while actions are locked.
        self.setFocusPolicy(Qt.ClickFocus)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumSize(316, 520)
        self.setAcceptDrops(True)
        outer = QVBoxLayout(self)
        margin = TOKENS["space_page"]
        outer.setContentsMargins(margin, margin, margin, 24)
        outer.setSpacing(TOKENS["space_card"])
        heading = QVBoxLayout()
        heading.setSpacing(8)
        self.header_row = QBoxLayout(QBoxLayout.LeftToRight)
        self.header_row.addWidget(_label("Read QR", name="pageTitle"), stretch=1)
        heading.addLayout(self.header_row)
        heading.addWidget(_label("Open an existing QR image and read the text it contains.",
                                 name="subtitle"))
        outer.addLayout(heading)

        splitter = QSplitter(Qt.Horizontal)
        self.splitter = splitter
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(20)
        outer.addWidget(splitter, stretch=1)

        image_card = QFrame()
        self.image_card = image_card
        image_card.setObjectName("inputCard")
        image_card.setMinimumWidth(230)
        left = QVBoxLayout(image_card)
        left.setContentsMargins(24, 24, 24, 24)
        left.setSpacing(16)
        left.addWidget(_label("QR image", name="sectionTitle"))
        left.addWidget(_label("PNG, JPG or BMP · decoded locally, never uploaded.",
                              name="fieldHint"))
        self.drop_zone = PreviewLabel("Drop a QR image here\nor choose a file.", "read", "dropZone")
        self.drop_zone.setAlignment(Qt.AlignCenter)
        self.drop_zone.setMinimumHeight(180)
        self.drop_zone.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.drop_zone.setAccessibleName("Imported QR image")
        self.drop_zone.setProperty("hasImage", False)
        left.addWidget(self.drop_zone, stretch=1)
        buttons = QHBoxLayout()
        self.choose_button = JellyButton("Choose image…", primary=True)
        self.choose_button.setObjectName("readButton")
        self.choose_button.setAccessibleName("Choose a QR image")
        self.clear_button = JellyButton("Clear")
        self.clear_button.setObjectName("clearReadButton")
        self.clear_button.setAccessibleName("Clear the imported image")
        buttons.addWidget(self.choose_button, stretch=1)
        buttons.addWidget(self.clear_button)
        left.addLayout(buttons)
        guide = QFrame()
        guide.setObjectName("inputGuide")
        guidance = QVBoxLayout(guide)
        guidance.setContentsMargins(16, 14, 16, 14)
        guidance.setSpacing(8)
        guidance.addWidget(_label("Good to know", name="guideTitle"))
        guidance.addWidget(_label("Links are never opened here.\n"
                                  "Only the chosen image is decoded.", name="fieldHint"))
        self.rules_button = QPushButton("Reading rules  →")
        self.rules_button.setObjectName("readRulesButton")
        self.rules_button.setAccessibleName("Read the QR reading rules")
        self.rules_button.clicked.connect(lambda: self.information_requested.emit("reading"))
        guidance.addWidget(self.rules_button, alignment=Qt.AlignLeft)
        left.addWidget(guide)
        splitter.addWidget(image_card)

        content_card = QFrame()
        self.content_card = content_card
        content_card.setObjectName("resultCard")
        content_card.setMinimumWidth(240)
        right = QVBoxLayout(content_card)
        right.setContentsMargins(24, 24, 24, 24)
        right.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(_label("Content", name="sectionTitle"), stretch=1)
        self.state_label = _label("Ready", name="stateLabel")
        self.state_label.setAlignment(Qt.AlignCenter)
        self.state_label.setWordWrap(False)
        self.state_label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        top.addWidget(self.state_label)
        right.addLayout(top)
        self.status_label = _label(name="statusLabel")
        right.addWidget(self.status_label)
        self.text_output = QPlainTextEdit()
        self.text_output.setObjectName("decodedText")
        self.text_output.setAccessibleName("Decoded QR content")
        self.text_output.setReadOnly(True)
        self.text_output.setPlaceholderText("Decoded content appears here.")
        self.text_output.setMinimumHeight(160)
        self.text_output.setAcceptDrops(False)
        right.addWidget(self.text_output, stretch=1)
        self.meta_label = _label(name="resultDetails")
        self.meta_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        right.addWidget(self.meta_label)
        self.warning_label = _label(name="resultWarnings")
        _tone(self.warning_label, "warning")
        self.warning_label.hide()
        right.addWidget(self.warning_label)
        self.copy_button = JellyButton("Copy text")
        self.copy_button.setObjectName("copyButton")
        self.copy_button.setAccessibleName("Copy the decoded content")
        right.addWidget(self.copy_button)
        self.copy_status = _label(name="exportStatus")
        self.copy_status.hide()
        right.addWidget(self.copy_status)
        splitter.addWidget(content_card)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 5)
        splitter.setSizes([380, 500])
        outer.addWidget(_label("Decoding is local and does not open links. "
                               "Read a code only when you trust where it came from.",
                               name="privacyNote"))

        self.choose_button.clicked.connect(self.choose_image)
        self.clear_button.clicked.connect(self.clear)
        self.copy_button.clicked.connect(self.copy_text)
        self._set_state(ReadState.EMPTY)
        self._update_controls()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "splitter"):
            orientation = Qt.Vertical if self.width() < 740 else Qt.Horizontal
            if self.splitter.orientation() != orientation:
                self.splitter.setOrientation(orientation)
            self.header_row.setDirection(
                QBoxLayout.TopToBottom if self.width() < 520 else QBoxLayout.LeftToRight)
            self._paint_preview()

    def choose_image(self):
        if self.busy:
            return None
        filename, _ = QFileDialog.getOpenFileName(
            self.window(), "Choose a QR image", "", IMAGE_FILTER)
        if not filename:
            return None
        return self.load_image(filename)

    def load_image(self, source):
        """Read one image and show the result; returns the ReadResult or None."""
        if self.busy:
            return None
        path = Path(source)
        self.busy = True
        self.copy_status.hide()
        self.copy_status.clear()
        self._set_state(ReadState.READING)
        self._update_controls()
        try:
            try:
                result = self.reader(path)
                if not isinstance(result, ReadResult):
                    raise TypeError("reader must return ReadResult")
            except Exception:
                _LOGGER.debug("QR reading failed", exc_info=True)
                result = ReadResult(ReadStatus.INVALID_IMAGE)
            self._show_result(result, path)
            return result
        finally:
            self.busy = False
            self._update_controls()
            # Zhang Yuehan (2026-12-26): disabling Choose image during loading
            # can move keyboard focus onto Reading rules and light up its border.
            if self.rules_button.hasFocus():
                self.setFocus(Qt.OtherFocusReason)

    def _show_result(self, result, path):
        self.last_result = result
        self.last_path = path
        content = result.text if result.status is ReadStatus.READ else ""
        self.text_output.setPlainText(content)
        self._preview = None
        self._corners = ()
        if result.status in (ReadStatus.READ, ReadStatus.NO_CODE):
            self._preview = QPixmap(str(path))
            if self._preview.isNull():
                self._preview = None
            elif result.status is ReadStatus.READ:
                self._corners = result.corners
        if self._preview is None:
            self.drop_zone.setPixmap(QPixmap())
            self.drop_zone.setText("Drop a QR image here\nor choose a file.")
            self.drop_zone.setProperty("hasImage", False)
        else:
            self.drop_zone.setProperty("hasImage", True)
            if result.status is ReadStatus.NO_CODE:
                self.drop_zone.setToolTip("No QR code was detected in this image")
            else:
                self.drop_zone.setToolTip(path.name)
            self._paint_preview()
        _restyle(self.drop_zone)
        self._set_state({
            ReadStatus.READ: ReadState.READ,
            ReadStatus.NO_CODE: ReadState.NO_CODE,
            ReadStatus.INVALID_IMAGE: ReadState.INVALID,
            ReadStatus.DECODER_MISSING: ReadState.MISSING,
        }[result.status])
        self.meta_label.setText("\n".join(self._details(result, path)))
        warning = ""
        if result.status is ReadStatus.READ:
            if _looks_like_link(content):
                warning = ("This content is a link. Inspect the domain before opening it; "
                           "this app never opens decoded links.")
            elif not content:
                warning = "The QR code contains no text characters."
        self.warning_label.setText(warning)
        self.warning_label.setVisible(bool(warning))

    @staticmethod
    def _details(result, path):
        lines = [f"File: {path.name}", f"Image: {result.width} × {result.height} px"]
        if result.status is ReadStatus.READ:
            lines.append(f"Characters: {len(result.text)}  |  Bytes: {result.byte_length}")
            if result.ecc_level:
                lines.append(f"Error correction: {result.ecc_level}")
            if result.count > 1:
                lines.append(f"{result.count} QR codes found; showing the first.")
        return lines

    def _paint_preview(self):
        if self._preview is None:
            return None
        area = self.drop_zone.contentsRect().size() - QSize(16, 16)
        if area.width() < 40 or area.height() < 40:
            return None
        scaled = self._preview.scaled(area, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        if self._corners:
            canvas = QPixmap(scaled)
            painter = QPainter(canvas)
            try:
                painter.setRenderHint(QPainter.Antialiasing)
                pen = QPen(QColor(TOKENS["mint_ink"]), max(2.0, scaled.width() * 0.008))
                pen.setJoinStyle(Qt.RoundJoin)
                painter.setPen(pen)
                painter.setBrush(Qt.NoBrush)
                scale_x = scaled.width() / self._preview.width()
                scale_y = scaled.height() / self._preview.height()
                painter.drawPolygon(QPolygonF([
                    QPointF(x * scale_x, y * scale_y) for x, y in self._corners]))
            finally:
                painter.end()
            scaled = canvas
        self.drop_zone.setPixmap(scaled)
        return None

    def copy_text(self):
        content = self.text_output.toPlainText()
        if not content:
            return None
        QApplication.clipboard().setText(content)
        self.copy_status.show()
        self.copy_status.setText("Copied to clipboard.")
        _tone(self.copy_status, "success")
        return content

    def clear(self):
        if self.busy:
            return None
        self.last_result = None
        self.last_path = None
        self._preview = None
        self._corners = ()
        self.text_output.clear()
        self.meta_label.clear()
        self.warning_label.clear()
        self.warning_label.hide()
        self.copy_status.hide()
        self.copy_status.clear()
        self.drop_zone.setPixmap(QPixmap())
        self.drop_zone.setText("Drop a QR image here\nor choose a file.")
        self.drop_zone.setToolTip("")
        self.drop_zone.setProperty("hasImage", False)
        _restyle(self.drop_zone)
        self._set_state(ReadState.EMPTY)
        self._update_controls()
        return None

    def _set_state(self, state):
        self.state = state
        badge, text, tone = _STATE_TEXT[state]
        self.state_label.setText(badge)
        self.status_label.setText(text)
        _tone(self.state_label, tone)
        _tone(self.status_label, tone)

    def _update_controls(self):
        has_content = bool(self.text_output.toPlainText())
        for button in (self.choose_button, self.clear_button, self.copy_button):
            button.set_busy(self.busy)
        self.choose_button.setEnabled(not self.busy)
        self.clear_button.setEnabled(not self.busy and self.last_result is not None)
        self.copy_button.setEnabled(not self.busy and has_content)

    def dragEnterEvent(self, event):
        if not self.busy and any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()
            self.drop_zone.setProperty("dragActive", True)
            _restyle(self.drop_zone)
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.drop_zone.setProperty("dragActive", False)
        _restyle(self.drop_zone)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        self.drop_zone.setProperty("dragActive", False)
        _restyle(self.drop_zone)
        if self.busy:
            event.ignore()
            return
        for url in event.mimeData().urls():
            if url.isLocalFile():
                event.acceptProposedAction()
                self.load_image(url.toLocalFile())
                return
        event.ignore()
