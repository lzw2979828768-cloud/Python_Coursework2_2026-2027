"""Read-only views of candidates from the generator's latest submission."""

import json

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from .controls import PreviewLabel


def label(text="", name=None):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setWordWrap(True)
    if name:
        widget.setObjectName(name)
    return widget


def preview(matrix):
    """Integer-scale preview with a four-module quiet zone."""
    side = matrix.shape[0]
    image = QImage(side + 8, side + 8, QImage.Format_RGB32)
    image.fill(Qt.white)
    for row in range(side):
        for col in range(side):
            if matrix[row, col]:
                image.setPixelColor(col + 4, row + 4, Qt.black)
    return QPixmap.fromImage(image).scaled((side + 8) * 5, (side + 8) * 5,
                                         Qt.KeepAspectRatio, Qt.FastTransformation)


class MaskAnalysisPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.result = None
        self.cards = {}
        self._columns = 0
        self.setMinimumWidth(280)
        self.setObjectName("maskAnalysisPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.setSpacing(16)
        outer.addWidget(label("Mask Analysis", "pageTitle"))
        outer.addWidget(label("Eight candidates from the latest Generate QR submission. No separate generation.", "subtitle"))
        self.status = label("No submission yet.")
        outer.addWidget(self.status)
        self.summary = label("Generate a QR code in Generate QR to see its eight masks.")
        self.summary.setObjectName("maskSummary")
        outer.addWidget(self.summary)
        self.placeholder = PreviewLabel("Your eight mask candidates will appear here.", "mask", "emptyPreview")
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.placeholder.setMinimumHeight(200)
        self.placeholder.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        outer.addWidget(self.placeholder)
        self.grid = QGridLayout()
        self.grid.setSpacing(12)
        outer.addLayout(self.grid)
        outer.addWidget(label("N1: long runs · N2: 2×2 blocks · N3: finder-like patterns · N4: dark/light balance.\n"
                              "N4 adds 10 per full 5 percentage points away from 50%; the quiet zone is excluded.\n"
                              "Recommended means lowest penalty, not a measured guarantee of scan reliability.", "fieldHint"))

    def update_result(self, request, result, *, stale=False):
        if request is None:
            return
        self.status.setText("Submitted text: " + json.dumps(request.text, ensure_ascii=False)
                            + ("\nInput changed, not regenerated. These are the previous submission's results." if stale else ""))
        has_candidates = bool(result is not None and result.generation_success and result.mask_candidates)
        self.placeholder.setVisible(not has_candidates)
        if result is self.result:
            return
        self.result = result
        for card in self.cards.values():
            self.grid.removeWidget(card)
            card.hide()
            card.deleteLater()
        self.cards.clear()
        if result is None or not result.generation_success or not result.mask_candidates:
            self.summary.setText("No eight-mask result available. Generate a valid QR code in Generate QR.")
            return
        ranked = sorted(result.penalty_scores, key=lambda m: (result.penalty_scores[m].total, m))
        best, runner_up = ranked[:2]
        total = result.penalty_scores[best].total
        tied = [m for m in ranked if result.penalty_scores[m].total == total]
        reason = (f"Masks {', '.join(map(str, tied))} tie for lowest score; the smallest ID wins."
                  if len(tied) > 1 else
                  f"Lowest of all eight scores; {result.penalty_scores[runner_up].total - total} points below runner-up Mask {runner_up}.")
        self.summary.setText(f"Recommended: Mask {best} · {total} points\n{reason}\n"
                             f"Generator used Mask {result.mask_id}.")
        for mask, matrix in result.mask_candidates.items():
            score = result.penalty_scores[mask]
            card = QFrame()
            card.setProperty("recommended", mask == best)
            card.setObjectName("maskCandidate")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(14, 14, 14, 14)
            layout.setSpacing(5)
            head = QHBoxLayout()
            head.addWidget(label(f"Mask {mask}", "sectionTitle"))
            head.addStretch()
            head.setSpacing(6)
            if mask == best or mask == result.mask_id:
                tag = "Best" if mask == best else "Used"
                if mask == best == result.mask_id:
                    tag = "Best · Used"
                head.addWidget(label(tag, "modeBadge"))
            head.setContentsMargins(0, 0, 0, 0)
            layout.addLayout(head)
            picture = QLabel()
            picture.setAlignment(Qt.AlignCenter)
            picture.setPixmap(preview(matrix))
            picture.setAccessibleName(f"Mask {mask} QR preview")
            layout.addWidget(picture)
            scores = QGridLayout()
            scores.setHorizontalSpacing(14)
            for i, value in enumerate((score.n1, score.n2, score.n3, score.n4)):
                scores.addWidget(label(f"N{i + 1}", "fieldHint"), i // 2, 2 * (i % 2), Qt.AlignLeft)
                scores.addWidget(label(str(value)), i // 2, 2 * (i % 2) + 1, Qt.AlignRight)
            layout.addLayout(scores)
            layout.addWidget(label(f"Dark modules  {100 * matrix.mean():.2f}%", "fieldHint"))
            total_row = QHBoxLayout()
            total_row.addWidget(label("Total", "fieldLabel"))
            total_row.addWidget(label(str(score.total), "sectionTitle"), alignment=Qt.AlignRight)
            layout.addLayout(total_row)
            self.cards[mask] = card
        self._reflow()

    def _reflow(self):
        self._columns = max(1, min(4, (self.width() - 48) // 235))
        for index, card in enumerate(self.cards.values()):
            self.grid.addWidget(card, index // self._columns, index % self._columns)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "grid"):
            self._reflow()
