"""Exercise extension 2 through CLI and real desktop controls."""

import io
import os
import unittest

from qr_app.extensions.mask_selector import select_mask
from qr_app.presentation.cli import main
from qr_app.service import QRService


class MaskCLITests(unittest.TestCase):
    def test_auto_and_all_manual_masks_report_scores(self):
        for mask in ("auto", *map(str, range(8))):
            output, errors = io.StringIO(), io.StringIO()
            code = main(["--text", "known", "--mask", mask],
                        output_stream=output, error_stream=errors)
            self.assertEqual(code, 0, errors.getvalue())
            self.assertIn("Mask  N1  N2  N3  N4  Total", output.getvalue())
            if mask != "auto":
                self.assertIn(f"Actual mask: {mask}", output.getvalue())

    def test_invalid_mask_is_rejected_before_generation(self):
        for value in ("8", "-1", "False"):
            self.assertEqual(main(["--text", "known", "--mask", value],
                                  output_stream=io.StringIO(), error_stream=io.StringIO()), 2)


class MaskGUITests(unittest.TestCase):
    def test_analysis_reads_one_generation_without_resubmitting(self):
        from unittest.mock import Mock
        from PyQt5.QtWidgets import QPlainTextEdit, QPushButton
        from qr_app.presentation.main_window import MainWindow
        from qr_app.extensions.mask_selector import score_matrix
        service = Mock(wraps=QRService(mask_selector=select_mask))
        service.capabilities = frozenset({"mask_selection"})
        window = MainWindow(service=service)
        try:
            panel, analysis = window.generation_panel, window.mask_panel
            self.assertFalse(analysis.findChildren(QPlainTextEdit))
            self.assertFalse(analysis.findChildren(QPushButton))
            self.assertIn("Generate QR", analysis.summary.text())
            panel.text_input.setPlainText("known")
            result = panel.generate()
            next(button for button in window.sidebar.buttons
                 if button.accessibleName() == "Mask Analysis").click()
            self.assertEqual(service.generate_qr.call_count, 1)
            self.assertIs(analysis.result, result)
            self.assertEqual(len(analysis.cards), 8)
            self.assertIn("1085", analysis.summary.text())
            self.assertIn("22", analysis.summary.text())
            self.assertTrue(analysis.cards[7].property("recommended"))
            for mask, matrix in result.mask_candidates.items():
                self.assertEqual(score_matrix(matrix), result.penalty_scores[mask])
                self.assertFalse(matrix.flags.writeable)
            panel.text_input.setPlainText("changed")
            self.assertIn("not regenerated", analysis.status.text())
            self.assertEqual(service.generate_qr.call_count, 1)
            panel.text_input.clear()
            panel.generate()
            self.assertEqual(len(analysis.cards), 0)
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from qr_app.presentation.qt_environment import configure_qt_environment
        configure_qt_environment()
        try:
            from PyQt5.QtWidgets import QApplication
        except ImportError:
            raise unittest.SkipTest("GUI dependencies unavailable")
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def test_selection_scores_stale_result_and_baseline(self):
        from qr_app.presentation.generation_panel import GenerationPanel
        panel = GenerationPanel(service=QRService(mask_selector=select_mask))
        try:
            panel.text_input.setPlainText("known")
            result = panel.generate()
            self.assertTrue(result.generation_success)
            self.assertEqual(panel.submitted_request.mask_id, "auto")
            self.assertEqual(panel.scores_table.rowCount(), 8)
            self.assertFalse(panel.scores_table.isHidden())
            for mask in range(8):
                panel.mask_combo.setCurrentIndex(panel.mask_combo.findData(mask))
                self.assertEqual(panel.state, "editing")
                self.assertFalse(panel.save_button.isEnabled())
                result = panel.generate()
                self.assertEqual(result.mask_id, mask)
                self.assertEqual(panel.scores_table.item(mask, 0).text(), f"{mask} *")
                self.assertEqual(int(panel.scores_table.item(mask, 5).text()),
                                 result.penalty_scores[mask].total)
                self.assertTrue(panel.save_button.isEnabled())
            panel.mask_combo.setCurrentIndex(panel.mask_combo.findData("baseline"))
            result = panel.generate()
            self.assertEqual((result.mask_id, dict(result.penalty_scores)), (0, {}))
            self.assertTrue(panel.scores_table.isHidden())
        finally:
            panel.close()
            panel.deleteLater()
            self.app.processEvents()
