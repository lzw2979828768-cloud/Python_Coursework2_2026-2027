"""Read-only statistics page fed by the pandas generation log."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractItemView, QAbstractScrollArea, QBoxLayout, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QPushButton, QSizePolicy, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from ..errors import UsageReadError
from ..usage_stats import DEFAULT_DAYS, UsageSummary, summarize
from .theme import TOKENS, tone_stylesheet
from .controls import section_heading, PreviewLabel

_BARS = TOKENS["mint_ink"]
_MASKS = TOKENS["action"]


def _label(text="", *, name=None):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    if name:
        label.setObjectName(name)
    return label


def _tone(label, tone):
    label.setStyleSheet(tone_stylesheet(tone))


class StatsPanel(QWidget):
    """Local history, KPI counts and two small charts; never writes the log."""

    DAYS = DEFAULT_DAYS

    def __init__(self, log=None, parent=None):
        super().__init__(parent)
        self.log = log
        self.last_summary = None
        self._disposed = False
        # Charts are built on first use: a matplotlib canvas costs far more
        # than the rest of this page and most visits start with an empty log.
        self._charts_built = False
        self.daily_canvas = None
        self.mask_canvas = None
        self._kpi_columns = 4
        self.setObjectName("statsPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumSize(316, 520)
        outer = QVBoxLayout(self)
        margin = TOKENS["space_page"]
        outer.setContentsMargins(margin, margin, margin, 24)
        outer.setSpacing(TOKENS["space_card"])

        heading = QVBoxLayout()
        heading.setSpacing(8)
        heading.addWidget(_label("Statistics", name="pageTitle"))
        # Zhang Yuehan (2026-12-26): plain sentences without semicolons.
        heading.addWidget(_label("Each Generate attempt is recorded on this computer. "
                                 "These charts are computed with pandas.", name="subtitle"))
        outer.addLayout(heading)

        self.kpi_grid = QGridLayout()
        self.kpi_grid.setHorizontalSpacing(12)
        self.kpi_grid.setVerticalSpacing(12)
        self.total_value, self.total_card = self._stat_card("Submissions")
        self.rate_value, self.rate_card = self._stat_card("Success rate")
        self.bytes_value, self.bytes_card = self._stat_card("Average bytes")
        self.mask_value, self.mask_card = self._stat_card("Most used mask")
        for column, card in enumerate((self.total_card, self.rate_card,
                                       self.bytes_card, self.mask_card)):
            self.kpi_grid.addWidget(card, 0, column)
        outer.addLayout(self.kpi_grid)

        charts_card = QFrame()
        charts_card.setObjectName("inputCard")
        charts_layout = QVBoxLayout(charts_card)
        charts_layout.setContentsMargins(24, 22, 24, 20)
        charts_layout.setSpacing(14)
        charts_layout.addLayout(section_heading("Activity", "stats"))
        self.charts_row = QBoxLayout(QBoxLayout.LeftToRight)
        self.daily_box, self._daily_layout = self._chart_box(
            f"Submissions per day (last {self.DAYS} days)")
        self.mask_box, self._mask_layout = self._chart_box("Mask usage")
        self.charts_row.addWidget(self.daily_box, stretch=1)
        self.charts_row.addWidget(self.mask_box, stretch=1)
        charts_layout.addLayout(self.charts_row)
        self.empty_label = PreviewLabel(
            "No generations recorded yet.\nGenerate a QR code and this page will fill in.",
            "stats", "emptyPreview")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setMinimumHeight(190)
        charts_layout.addWidget(self.empty_label)
        outer.addWidget(charts_card)

        self.recent_card = QFrame()
        self.recent_card.setObjectName("inputCard")
        recent_layout = QVBoxLayout(self.recent_card)
        recent_layout.setContentsMargins(24, 22, 24, 20)
        recent_layout.setSpacing(12)
        recent_layout.addLayout(section_heading("Recent generations", "steps"))
        self.table = QTableWidget(0, 5)
        self.table.setObjectName("recentGenerations")
        self.table.setAccessibleName("Recent generation attempts")
        self.table.setHorizontalHeaderLabels(["Time", "Text", "Mask", "Bytes", "Result"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        header = self.table.horizontalHeader()
        header.setMinimumSectionSize(60)
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for column in (0, 2, 3, 4):
            self.table.horizontalHeaderItem(column).setTextAlignment(Qt.AlignCenter)
        header.setSectionResizeMode(0, QHeaderView.Interactive)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Interactive)
        header.setSectionResizeMode(3, QHeaderView.Interactive)
        header.setSectionResizeMode(4, QHeaderView.Interactive)
        header.resizeSection(0, 110)
        header.resizeSection(2, 56)
        header.resizeSection(3, 56)
        header.resizeSection(4, 70)
        self.table.setSizeAdjustPolicy(QAbstractScrollArea.AdjustIgnored)
        self.table.setMinimumWidth(0)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(190)
        self.table.setMaximumHeight(250)
        recent_layout.addWidget(self.table)
        outer.addWidget(self.recent_card)
        outer.addStretch(1)

        footer = QHBoxLayout()
        self.path_label = _label(name="fieldHint")
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        footer.addWidget(self.path_label, stretch=1)
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("refreshStatsButton")
        self.refresh_button.setAccessibleName("Reload the generation log")
        footer.addWidget(self.refresh_button)
        outer.addLayout(footer)

        self.refresh_button.clicked.connect(self.refresh)
        self.refresh()

    def _stat_card(self, caption):
        card = QFrame()
        card.setObjectName("statCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(2)
        value = _label("0", name="statValue")
        value.setWordWrap(False)
        layout.addWidget(value)
        label = _label(caption, name="statCaption")
        label.setWordWrap(False)
        layout.addWidget(label)
        return value, card

    def _chart_box(self, caption):
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(_label(caption, name="chartCaption"))
        holder = QWidget()
        holder.setMinimumHeight(172)
        holder_layout = QVBoxLayout(holder)
        holder_layout.setContentsMargins(0, 0, 0, 0)
        holder_layout.setSpacing(0)
        layout.addWidget(holder, stretch=1)
        return box, holder_layout

    def _ensure_charts(self):
        if self._charts_built:
            return
        self._charts_built = True
        self.daily_canvas = self._new_canvas(self._daily_layout)
        self.mask_canvas = self._new_canvas(self._mask_layout)

    @staticmethod
    def _new_canvas(layout):
        figure = Figure(figsize=(4.2, 2.0), dpi=110, facecolor="white", layout="none")
        figure.add_axes((0.10, 0.20, 0.86, 0.72))
        canvas = FigureCanvasQTAgg(figure)
        canvas.setAccessibleName("Generation statistics chart")
        canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        canvas.setMinimumHeight(172)
        layout.addWidget(canvas)
        return canvas

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "charts_row"):
            direction = QBoxLayout.TopToBottom if self.width() < 820 else QBoxLayout.LeftToRight
            if self.charts_row.direction() != direction:
                self.charts_row.setDirection(direction)
                if self.daily_canvas is not None and self.last_summary is not None \
                        and self.last_summary.total:
                    self._draw_daily(self.last_summary)
                    self._draw_masks(self.last_summary)
        if hasattr(self, "kpi_grid"):
            columns = 2 if self.width() < 720 else 4
            if getattr(self, "_kpi_columns", None) != columns:
                self._kpi_columns = columns
                for index, card in enumerate((self.total_card, self.rate_card,
                                              self.bytes_card, self.mask_card)):
                    self.kpi_grid.addWidget(card, index // columns, index % columns)

    def refresh(self):
        """Reload the CSV and redraw; returns the new summary or None."""
        if self._disposed:
            return None
        if self.log is None:
            self._show_message("No generation log is enabled for this session.",
                              path="", tone="muted")
            return None
        try:
            frame = self.log.load()
        except UsageReadError:
            self._show_message("The generation log could not be read. "
                               "It may be open in another program.",
                               path=f"Log file: {self.log.path}", tone="error")
            return None
        summary = summarize(frame, days=self.DAYS)
        self.last_summary = summary
        self._render(summary)
        return summary

    def _render(self, summary):
        self._set_kpis(summary)
        self.path_label.setText(f"Log file: {self.log.path}")
        _tone(self.path_label, "muted")
        has_data = summary.total > 0
        self.empty_label.setVisible(not has_data)
        for widget in (self.daily_box, self.mask_box, self.recent_card):
            widget.setVisible(has_data)
        if not has_data:
            self.empty_label.setText("No generations recorded yet.\n"
                                     "Generate a QR code and this page will fill in.")
        else:
            self._ensure_charts()
            self._draw_daily(summary)
            self._draw_masks(summary)
            self._fill_table(summary)

    def _show_message(self, message, *, path, tone):
        self.last_summary = None
        self._set_kpis(UsageSummary())
        self.empty_label.setText(message)
        self.empty_label.setVisible(True)
        self.daily_box.setVisible(False)
        self.mask_box.setVisible(False)
        self.recent_card.setVisible(False)
        self.path_label.setText(path)
        _tone(self.path_label, tone)

    def _set_kpis(self, summary):
        self.total_value.setText(str(summary.total))
        self.rate_value.setText(f"{summary.success_rate * 100:.0f}%")
        self.bytes_value.setText(f"{summary.average_bytes:.1f}")
        self.mask_value.setText("—" if summary.top_mask is None else f"Mask {summary.top_mask}")
        failed = summary.total - summary.successes
        self.total_card.setToolTip(f"{summary.successes} succeeded, {failed} failed")
        self.rate_card.setToolTip(f"{summary.successes} of {summary.total} attempts succeeded")
        self.bytes_card.setToolTip("Mean byte length of the submitted text")
        self.mask_card.setToolTip("Most frequent mask in the recorded attempts")

    def _draw_daily(self, summary):
        axes = self.daily_canvas.figure.axes[0]
        axes.clear()
        labels = [day[5:] for day, _ in summary.daily]
        counts = [count for _, count in summary.daily]
        positions = list(range(len(counts)))
        axes.bar(positions, counts, color=_BARS, width=0.52)
        # Keep roughly one date label per 34 px so narrow charts stay readable.
        available = max(120, self.daily_canvas.width() - 36)
        step = max(1, -(-len(labels) * 34 // available))
        axes.set_xticks(positions)
        axes.set_xticklabels([text if index % step == 0 else ""
                              for index, text in enumerate(labels)])
        axes.set_ylim(0, max(counts + [1]) * 1.28)
        axes.set_yticks(_ticks(max(counts + [1])))
        for position, count in zip(positions, counts):
            if count:
                axes.text(position, count, str(count), ha="center", va="bottom",
                          fontsize=7, color=TOKENS["secondary"])
        self._style_axes(axes)
        self.daily_canvas.draw_idle()

    def _draw_masks(self, summary):
        axes = self.mask_canvas.figure.axes[0]
        axes.clear()
        labels = [str(mask) for mask, _ in summary.mask_counts]
        counts = [count for _, count in summary.mask_counts]
        positions = list(range(len(counts)))
        axes.barh(positions, counts, color=_MASKS, height=0.48)
        axes.set_yticks(positions)
        axes.set_yticklabels(labels)
        axes.set_xlim(0, max(counts + [1]) * 1.24)
        axes.set_xticks(_ticks(max(counts + [1])))
        axes.invert_yaxis()
        for position, count in zip(positions, counts):
            if count:
                axes.text(count, position, f" {count}", va="center", ha="left",
                          fontsize=7, color=TOKENS["secondary"])
        self._style_axes(axes)
        self.mask_canvas.draw_idle()

    def _style_axes(self, axes):
        axes.set_facecolor("white")
        axes.tick_params(labelsize=7, colors=TOKENS["secondary"], length=0)
        for side in ("top", "right"):
            axes.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            axes.spines[side].set_color(TOKENS["border"])
        axes.grid(axis="x", color=TOKENS["subtle"], linewidth=0.8)
        axes.grid(axis="y", color=TOKENS["subtle"], linewidth=0.8)
        axes.set_axisbelow(True)

    def _fill_table(self, summary):
        rows = summary.recent
        self.table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            values = (row["time"], row["text"], row["mask"], row["bytes"],
                      "OK" if row["success"] else "Failed")
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignCenter if column != 1
                                      else Qt.AlignLeft | Qt.AlignVCenter)
                item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                if column == 0:
                    item.setToolTip(row.get("full_time", str(value)))
                if column == 1:
                    item.setToolTip(str(value))
                self.table.setItem(index, column, item)
            self.table.setRowHeight(index, 32)
        # Grow to the rows actually shown, capped so the page stays compact.
        self.table.setFixedHeight(min(54 + 32 * len(rows), 250))

    def dispose(self):
        if not self._disposed:
            for canvas in (self.daily_canvas, self.mask_canvas):
                if canvas is not None:
                    canvas.close()
                    canvas.figure.clear()
            self._disposed = True

    def closeEvent(self, event):
        self.dispose()
        super().closeEvent(event)


def _ticks(top):
    """At most four integer ticks so small counts stay readable."""
    top = max(1, int(top))
    step = max(1, top // 4)
    return list(range(0, top + 1, step)) or [0, 1]
