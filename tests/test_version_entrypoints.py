"""Version selection in CLI/GUI requests, stale images, baseline compatibility and PNG readback."""

import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np

from qr_app.extensions.mask_selector import select_mask
from qr_app.extensions.version_selector import select_version
from qr_app.presentation.cli import main
from qr_app.service import QRService


def service_spy():
    service = Mock(wraps=QRService(version_selector=select_version, mask_selector=select_mask))
    service.capabilities = frozenset({"version_ecc", "mask_selection"})
    return service


def invoke_cli(text, flags, service=None):
    output, errors = io.StringIO(), io.StringIO()
    code = main(["--text", text, *flags], service=service,
                output_stream=output, error_stream=errors)
    return code, output.getvalue(), errors.getvalue()


class VersionCLITests(unittest.TestCase):
    def test_real_default_cli_auto_and_locked_errors(self):
        code, output, errors = invoke_cli("a" * 18, ["--version", "auto"])
        self.assertEqual(code, 0, errors)
        self.assertIn('"version": 2', output)
        self.assertIn('"capacity_bytes": 32', output)
        self.assertIn("Mask  N1", output)
        for text, flags, capacity in (("a" * 18, ["--version", "1", "--ecc", "L"], 17),
                                       ("a" * 15, ["--ecc", "H"], 14)):
            code, output, errors = invoke_cli(text, flags)
            self.assertEqual(code, 1)
            self.assertIn("CAPACITY_EXCEEDED", errors)
            self.assertIn(str(capacity), errors)
            self.assertIn("Final matrix: null", output)

    def test_request_defaults_preserve_baseline_and_mask_only(self):
        for flags, expected in (([], ("baseline", 1, "L", 0)),
                                (["--mask", "auto"], ("extended", 1, "L", "auto")),
                                (["--version", "2"], ("extended", 2, "auto", "auto")),
                                (["--ecc", "Q", "--mask", "3"], ("extended", "auto", "Q", 3))):
            with self.subTest(flags=flags):
                spy = service_spy()
                code, _, errors = invoke_cli("known", flags, spy)
                self.assertEqual(code, 0, errors)
                spy.generate_qr.assert_called_once()
                request = spy.generate_qr.call_args.args[0]
                self.assertEqual((request.mode, request.version, request.ecc_level, request.mask_id), expected)

    def test_invalid_flags_never_submit(self):
        for flags in (["--version", "3"], ["--version", "True"], ["--ecc", "h"], ["--ecc", "X"]):
            spy = service_spy()
            self.assertEqual(invoke_cli("known", flags, spy)[0], 2)
            spy.generate_qr.assert_not_called()


class VersionGUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from qr_app.presentation.qt_environment import configure_qt_environment
        configure_qt_environment()
        try:
            from PyQt5.QtWidgets import QApplication
            from qr_app.presentation.main_window import MainWindow
        except ImportError:
            raise unittest.SkipTest("GUI dependencies unavailable")
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)
        cls.window_class = MainWindow

    def setUp(self):
        self.service = service_spy()
        self.window = self.window_class(service=self.service)
        self.panel = self.window.generation_panel
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def choose(self, combo, data):
        combo.setCurrentIndex(combo.findData(data))

    def test_default_auto_and_same_cli_request_produce_same_matrix(self):
        panel = self.panel
        self.assertTrue(panel.version_combo.isEnabled())
        self.assertEqual(panel.version_combo.currentData(), "auto")
        self.assertEqual(panel.ecc_combo.currentData(), "auto")
        self.assertIn("0 / 32", panel.byte_hint.text())
        panel.text_input.setPlainText("a" * 18)
        result = panel.generate()
        self.assertTrue(result.generation_success)
        self.assertEqual((result.plan.version, result.plan.ecc_level), (2, "L"))
        self.assertIn("Capacity: 32 bytes", panel.details_label.text())
        self.assertIn("Bytes: 18", panel.details_label.text())
        captured = []
        def generate(request):
            value = QRService(version_selector=select_version, mask_selector=select_mask).generate_qr(request)
            captured.append(value)
            return value
        code, _, errors = invoke_cli("a" * 18, ["--version", "auto", "--ecc", "auto"],
                                     Mock(generate_qr=generate))
        self.assertEqual(code, 0, errors)
        self.assertEqual(captured[0].plan, result.plan)
        np.testing.assert_array_equal(captured[0].matrix, result.matrix)
        self.window.resize(480, 720)
        self.app.processEvents()
        self.assertEqual(self.window.generation_scroll.horizontalScrollBar().maximum(), 0)
        for first, second in ((panel.mode_combo, panel.version_combo),
                              (panel.version_combo, panel.ecc_combo)):
            self.assertLess(first.parentWidget().geometry().bottom(),
                            second.parentWidget().geometry().top())

    def test_settings_mark_old_result_stale_and_block_export_without_regenerating(self):
        panel = self.panel
        panel.text_input.setPlainText("known")
        result = panel.generate()
        original_details = panel.details_label.text()
        for combo, value in ((panel.version_combo, 2), (panel.ecc_combo, "H")):
            with self.subTest(control=combo.accessibleName()):
                self.choose(combo, value)
                self.assertEqual(panel.state, "editing")
                self.assertFalse(panel.save_button.isEnabled())
                self.assertIs(panel.last_result, result)
                self.assertEqual(panel.details_label.text(), original_details)
                self.assertIn("not regenerated", self.window.mask_panel.status.text())
                with patch("qr_app.presentation.generation_panel.save_png_dialog") as save:
                    self.assertIsNone(panel.save_current())
                    save.assert_not_called()
                self.assertEqual(self.service.generate_qr.call_count, 1)
                self.choose(combo, "auto")
                self.assertTrue(panel.save_button.isEnabled())

    def test_rounded_popup_keyboard_cancel_and_commit_keep_request_semantics(self):
        from PyQt5.QtCore import Qt
        from PyQt5.QtTest import QSignalSpy, QTest
        panel = self.panel
        panel.text_input.setPlainText("known")
        result = panel.generate()
        combo = panel.version_combo
        changed = QSignalSpy(combo.currentIndexChanged)
        combo.showPopup()
        self.app.processEvents()
        QTest.keyClick(combo.view(), Qt.Key_Down)
        QTest.keyClick(combo.view(), Qt.Key_Escape)
        self.assertEqual(combo.currentData(), "auto")
        self.assertEqual(len(changed), 0)
        self.assertTrue(panel.save_button.isEnabled())
        combo.showPopup()
        self.app.processEvents()
        QTest.keyClick(combo.view(), Qt.Key_Down)
        QTest.keyClick(combo.view(), Qt.Key_Return)
        self.assertEqual(combo.currentData(), 1)
        self.assertEqual(len(changed), 1)
        self.assertIs(panel.last_result, result)
        self.assertFalse(panel.save_button.isEnabled())
        self.assertEqual(self.service.generate_qr.call_count, 1)
        self.assertFalse(combo.view().window().isVisible())

    def test_capacity_failures_clear_old_image_and_keep_manual_choices(self):
        panel = self.panel
        panel.text_input.setPlainText("known")
        panel.generate()
        for text, version, ecc, capacity in (("a" * 18, 1, "L", 17),
                                             ("a" * 15, "auto", "H", 14)):
            self.choose(panel.version_combo, version)
            self.choose(panel.ecc_combo, ecc)
            panel.text_input.setPlainText(text)
            self.assertIn(f"/ {capacity}", panel.byte_hint.text())
            result = panel.generate()
            self.assertFalse(result.generation_success)
            self.assertEqual(result.error_code, "CAPACITY_EXCEEDED")
            self.assertIn(f"at most {capacity}", panel.status_label.text())
            self.assertEqual(panel.version_combo.currentData(), version)
            self.assertEqual(panel.ecc_combo.currentData(), ecc)
            self.assertEqual(len(panel.axes.images), 0)
            self.assertEqual(len(self.window.mask_panel.cards), 0)
            self.assertFalse(panel.save_button.isEnabled())

    def test_baseline_locks_controls_and_extended_restores_auto_without_submitting(self):
        panel = self.panel
        self.choose(panel.mode_combo, "baseline")
        self.assertFalse(panel.version_combo.isEnabled())
        self.assertFalse(panel.ecc_combo.isEnabled())
        self.assertEqual((panel.version_combo.currentData(), panel.ecc_combo.currentData()), (1, "L"))
        self.assertIn("0 / 17", panel.byte_hint.text())
        self.service.generate_qr.assert_not_called()
        panel.text_input.setPlainText("known")
        result = panel.generate()
        request = panel.submitted_request
        self.assertEqual((request.mode, request.version, request.ecc_level, request.mask_id),
                         ("baseline", 1, "L", 0))
        self.assertFalse(result.penalty_scores)
        self.choose(panel.mode_combo, "extended")
        self.assertEqual((panel.version_combo.currentData(), panel.ecc_combo.currentData()), ("auto", "auto"))
        self.assertTrue(panel.version_combo.isEnabled())
        self.assertFalse(panel.save_button.isEnabled())
        self.assertEqual(self.service.generate_qr.call_count, 1)

    def test_controls_lock_during_generation_and_saving(self):
        panel = self.panel
        real = QRService(version_selector=select_version, mask_selector=select_mask)
        def generate(request):
            self.assertFalse(panel.mode_combo.isEnabled())
            self.assertFalse(panel.version_combo.isEnabled())
            self.assertFalse(panel.ecc_combo.isEnabled())
            return real.generate_qr(request)
        self.service.generate_qr.side_effect = generate
        panel.text_input.setPlainText("known")
        panel.generate()
        def save(*args):
            self.assertFalse(panel.version_combo.isEnabled())
            self.assertFalse(panel.ecc_combo.isEnabled())
        with patch("qr_app.presentation.generation_panel.save_png_dialog", side_effect=save):
            panel.save_current()
        self.assertTrue(panel.version_combo.isEnabled())
        self.assertTrue(panel.save_button.isEnabled())

    def test_all_eight_gui_outputs_save_and_read_through_existing_reader(self):
        from qr_app.presentation.image_export import save_figure
        from qr_app.reading import decoder_available
        if not decoder_available():
            self.skipTest("zxing-cpp is not installed")
        panel = self.panel
        with tempfile.TemporaryDirectory() as directory:
            for version, capacities in ((1, (17, 14, 11, 7)), (2, (32, 26, 20, 14))):
                for level, capacity in zip("LMQH", capacities):
                    with self.subTest(version=version, level=level):
                        self.choose(panel.version_combo, version)
                        self.choose(panel.ecc_combo, level)
                        text = "A" * capacity
                        panel.text_input.setPlainText(text)
                        result = panel.generate()
                        self.assertTrue(result.generation_success, result.error_message)
                        self.assertEqual((result.plan.version, result.plan.ecc_level), (version, level))
                        self.assertEqual(len(self.window.mask_panel.cards), 8)
                        path = Path(directory) / f"v{version}_{level}.png"
                        with patch("qr_app.presentation.generation_panel.save_png_dialog",
                                   side_effect=lambda parent, figure: save_figure(figure, path)):
                            self.assertIsNotNone(panel.save_current())
                        read = self.window.read_panel.load_image(path)
                        self.assertTrue(read.ok)
                        self.assertEqual((read.text, read.ecc_level), (text, level))
                        self.assertEqual(self.window.read_panel.text_output.toPlainText(), text)
                        self.assertEqual(panel.input_text(), text)
                        self.assertIs(panel.last_result, result)
            self.assertEqual(self.service.generate_qr.call_count, 8)

    def test_baseline_only_service_does_not_expose_unavailable_controls(self):
        from qr_app.presentation.generation_panel import GenerationPanel
        panel = GenerationPanel(service=QRService())
        try:
            self.assertTrue(panel.encoding_controls.isHidden())
            self.assertFalse(panel.version_combo.isEnabled())
            self.assertFalse(panel.ecc_combo.isEnabled())
            self.assertIn("0 / 17", panel.byte_hint.text())
        finally:
            panel.close()
