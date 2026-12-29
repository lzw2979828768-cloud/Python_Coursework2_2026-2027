"""Generation history: pandas storage, summaries and the statistics page."""

import importlib.util
import os
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from qr_app.errors import UsageReadError
from qr_app.extensions.mask_selector import select_mask
from qr_app.models import LogState, QRRequest, Source
from qr_app.service import QRService
from qr_app.usage_log import COLUMNS, GenerationLog, default_log_path
from qr_app.usage_stats import summarize

HAS_GUI = (importlib.util.find_spec("PyQt5") is not None
           and importlib.util.find_spec("matplotlib") is not None)


def _rows(entries):
    return pd.DataFrame(entries, columns=list(COLUMNS))


class GenerationLogTests(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.directory = Path(self._directory.name)

    def tearDown(self):
        self._directory.cleanup()

    def test_append_records_settings_and_keeps_the_column_order(self):
        log = GenerationLog(self.directory / "usage.csv")
        service = QRService(mask_selector=select_mask, usage_logger=log)
        result = service.generate_qr(QRRequest(text="known", source=Source.GUI,
                                               mode="extended", mask_id=3))
        self.assertTrue(result.generation_success)
        self.assertEqual(result.logging_status.state, LogState.WRITTEN)
        frame = log.load()
        self.assertEqual(len(frame), 1)
        row = frame.iloc[0]
        self.assertEqual(row["text"], "known")
        self.assertEqual(row["source"], "gui")
        self.assertEqual(int(row["bytes"]), 5)
        self.assertEqual(int(row["mask_id"]), 3)
        self.assertEqual(str(row["ecc_level"]), "L")
        self.assertEqual(int(row["version"]), 1)
        self.assertEqual(str(row["success"]).lower(), "true")
        self.assertEqual(int(row["characters"]), 5)
        header = log.path.read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(header.split(","), list(COLUMNS))

    def test_log_records_version_and_ecc_selected_by_the_version_extension(self):
        from qr_app.extensions.version_selector import select_version
        log = GenerationLog(self.directory / "usage.csv")
        service = QRService(version_selector=select_version, mask_selector=select_mask,
                            usage_logger=log)
        result = service.generate_qr(QRRequest(text="A" * 30, source=Source.GUI,
                                               mode="extended", version="auto",
                                               ecc_level="auto", mask_id="auto"))
        self.assertTrue(result.generation_success)
        self.assertEqual((result.plan.version, str(result.plan.ecc_level)), (2, "L"))
        row = log.load().iloc[0]
        self.assertEqual(int(row["version"]), 2)
        self.assertEqual(str(row["ecc_level"]), "L")
        self.assertEqual(int(row["bytes"]), 30)
        self.assertEqual(str(row["success"]).lower(), "true")

    def test_duplicate_request_and_failed_attempts(self):
        log = GenerationLog(self.directory / "usage.csv")
        service = QRService(mask_selector=select_mask, usage_logger=log)
        request = QRRequest(text="known", source=Source.GUI, mode="extended", mask_id=0)
        first = service.generate_qr(request)
        again = log.append_attempt(request, first)
        self.assertEqual(again.state, LogState.ALREADY_RECORDED)
        self.assertEqual(len(log.load()), 1)

        failed = service.generate_qr(QRRequest(text="", source=Source.GUI))
        self.assertFalse(failed.generation_success)
        self.assertEqual(failed.logging_status.state, LogState.WRITTEN)
        frame = log.load()
        self.assertEqual(len(frame), 2)
        row = frame.iloc[1]
        self.assertEqual(str(row["success"]).lower(), "false")
        self.assertEqual(row["error_code"], "EMPTY_INPUT")

    def test_write_failure_is_reported_instead_of_raised(self):
        log = GenerationLog(self.directory)
        service = QRService(usage_logger=log)
        result = service.generate_qr(QRRequest(text="known", source=Source.GUI))
        self.assertTrue(result.generation_success)
        self.assertEqual(result.logging_status.state, LogState.FAILED)
        self.assertIn("Usage log could not be written", " ".join(result.warnings))

    def test_corrupt_file_is_unreadable_and_blocks_appends(self):
        path = self.directory / "usage.csv"
        path.write_text("not,a,valid,header\n", encoding="utf-8")
        log = GenerationLog(path)
        with self.assertRaises(UsageReadError):
            log.load()
        status = log.append_attempt(QRRequest(text="known", source=Source.GUI),
                                    QRService().generate_qr(
                                        QRRequest(text="known", source=Source.GUI)))
        self.assertEqual(status.state, LogState.FAILED)

    def test_default_path_stays_in_the_ignored_data_folder(self):
        path = default_log_path()
        self.assertEqual(path.parts[-3:], ("data", "usage", "generations.csv"))
        self.assertEqual(path.parents[2], Path(__file__).resolve().parents[1])


class UsageSummaryTests(unittest.TestCase):
    NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)

    def test_counts_days_masks_and_recent_rows(self):
        frame = _rows([
            {"timestamp": "2026-12-11T09:00:00+00:00", "request_id": "a", "source": "gui",
             "success": True, "text": "one", "characters": 3, "bytes": 3,
             "version": 1, "ecc_level": "L", "mask_id": 3, "penalty_total": 900,
             "error_code": ""},
            {"timestamp": "2026-12-12T10:00:00+00:00", "request_id": "b", "source": "gui",
             "success": False, "text": "two", "characters": 3, "bytes": 3,
             "version": 1, "ecc_level": "L", "mask_id": 3, "penalty_total": "",
             "error_code": "CAPACITY_EXCEEDED"},
            {"timestamp": "2026-12-13T11:00:00+00:00", "request_id": "c", "source": "gui",
             "success": True, "text": "three", "characters": 5, "bytes": 5,
             "version": 1, "ecc_level": "L", "mask_id": 7, "penalty_total": 800,
             "error_code": ""},
        ])
        summary = summarize(frame, days=3, now=self.NOW)
        self.assertEqual((summary.total, summary.successes, summary.failures), (3, 2, 1))
        self.assertAlmostEqual(summary.success_rate, 2 / 3)
        self.assertAlmostEqual(summary.average_bytes, 11 / 3)
        self.assertEqual(summary.top_mask, 3)
        self.assertEqual(dict(summary.mask_counts)[3], 2)
        self.assertEqual(dict(summary.mask_counts)[7], 1)
        self.assertEqual([count for _, count in summary.daily], [1, 1, 1])
        self.assertEqual([day for day, _ in summary.daily],
                         ["2026-12-11", "2026-12-12", "2026-12-13"])
        self.assertEqual(summary.recent[0]["text"], "three")
        self.assertFalse(summary.recent[1]["success"])
        self.assertEqual(summary.recent[0]["mask"], "7")

    def test_empty_log_has_zero_counts_and_full_day_range(self):
        summary = summarize(_rows([]), days=5, now=self.NOW)
        self.assertEqual(summary.total, 0)
        self.assertEqual(summary.success_rate, 0.0)
        self.assertIsNone(summary.top_mask)
        self.assertEqual(len(summary.daily), 5)
        self.assertEqual(len(summary.mask_counts), 8)
        self.assertEqual(summary.recent, ())

    def test_day_window_must_be_positive(self):
        with self.assertRaises(ValueError):
            summarize(_rows([]), days=0)


@unittest.skipUnless(HAS_GUI, "Statistics tests require requirements-gui.txt")
class StatisticsPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from qr_app.presentation.qt_environment import configure_qt_environment
        configure_qt_environment()
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(["statistics-tests"])
        cls.app.setQuitOnLastWindowClosed(False)
        from qr_app.presentation.main_window import MainWindow
        cls.window_class = MainWindow

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.directory = Path(self._directory.name)
        self.log = GenerationLog(self.directory / "usage.csv")
        self.window = None

    def tearDown(self):
        if self.window is not None:
            self.window.close()
            self.window.deleteLater()
            self.app.processEvents()
        self._directory.cleanup()

    def open_window(self, **kwargs):
        self.window = self.window_class(**kwargs)
        self.window.show()
        self.app.processEvents()
        return self.window

    def open_statistics(self):
        button = next(button for button in self.window.sidebar.buttons
                      if button.accessibleName() == "Statistics")
        button.click()
        self.app.processEvents()
        return self.window.stats_panel

    def seed(self, masks=(3, 3, 7), texts=("one", "two", "three")):
        service = QRService(mask_selector=select_mask, usage_logger=self.log)
        for text, mask in zip(texts, masks):
            service.generate_qr(QRRequest(text=text, source=Source.GUI,
                                          mode="extended", mask_id=mask))

    def test_statistics_page_shows_totals_charts_and_recent_rows(self):
        self.seed()
        self.open_window(usage_log=self.log)
        panel = self.open_statistics()
        self.assertEqual(panel.total_value.text(), "3")
        self.assertEqual(panel.rate_value.text(), "100%")
        self.assertTrue(panel.mask_value.text().startswith("Mask 3"))
        self.assertFalse(panel.empty_label.isVisible())
        self.assertEqual(len(panel.daily_canvas.figure.axes[0].patches), 14)
        self.assertEqual(len(panel.mask_canvas.figure.axes[0].patches), 8)
        self.assertEqual(panel.table.rowCount(), 3)
        self.assertIn("Log file:", panel.path_label.text())
        self.assertEqual(self.window.stats_scroll.verticalScrollBar().value(), 0)

    def test_page_without_a_log_explains_why(self):
        self.open_window()
        panel = self.open_statistics()
        self.assertIn("No generation log is enabled", panel.empty_label.text())
        self.assertTrue(panel.empty_label.isVisible())
        self.assertEqual(panel.total_value.text(), "0")

    def test_gui_generation_with_version_selector_is_logged(self):
        from qr_app.extensions.version_selector import select_version
        service = QRService(version_selector=select_version, mask_selector=select_mask,
                            usage_logger=self.log)
        self.open_window(service=service, usage_log=self.log)
        panel = self.window.generation_panel
        panel.text_input.setPlainText("A" * 30)
        result = panel.generate()
        self.assertTrue(result.generation_success)
        self.assertEqual(result.logging_status.state, LogState.WRITTEN)
        row = self.log.load().iloc[0]
        self.assertEqual(int(row["version"]), 2)
        self.assertEqual(str(row["ecc_level"]), "L")
        self.assertEqual(str(row["source"]), "gui")

    def test_generation_is_logged_and_visible_after_switching_pages(self):
        service = QRService(mask_selector=select_mask, usage_logger=self.log)
        self.open_window(service=service, usage_log=self.log)
        panel = self.window.generation_panel
        panel.text_input.setPlainText("known")
        result = panel.generate()
        self.assertEqual(result.logging_status.state, LogState.WRITTEN)
        stats = self.open_statistics()
        self.assertEqual(stats.total_value.text(), "1")
        self.assertEqual(stats.table.rowCount(), 1)
        self.assertEqual(stats.table.item(0, 1).text(), "known")
        self.assertEqual(len(self.log.load()), 1)

    def test_refresh_picks_up_rows_written_after_the_page_opened(self):
        self.open_window(usage_log=self.log)
        panel = self.open_statistics()
        self.assertEqual(panel.total_value.text(), "0")
        self.seed(texts=("later",), masks=(5,))
        panel.refresh_button.click()
        self.app.processEvents()
        self.assertEqual(panel.total_value.text(), "1")

    def test_unreadable_log_is_reported(self):
        path = self.directory / "usage.csv"
        path.write_text("broken\n", encoding="utf-8")
        self.open_window(usage_log=GenerationLog(path))
        panel = self.open_statistics()
        self.assertIn("could not be read", panel.empty_label.text())
        self.assertEqual(panel.total_value.text(), "0")


if __name__ == "__main__":
    unittest.main()
