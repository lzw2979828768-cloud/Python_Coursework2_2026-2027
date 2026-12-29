"""E03 step-by-step teaching module and desktop integration."""

import importlib.util
import os
import unittest
from unittest.mock import Mock, patch

import numpy as np

from qr_app.extensions.step_explainer import build_step_views, last_matrix_at, render_step_card
from qr_app.models import QRRequest, Source
from qr_app.service import QRService

HAS_GUI = importlib.util.find_spec("PyQt5") is not None


class StepExplainerModuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = QRService()

    def test_successful_generation_produces_25_english_views(self):
        result = self.service.generate_qr(QRRequest(text="known", source=Source.GUI))
        self.assertTrue(result.generation_success)
        views = build_step_views(result)
        self.assertEqual(len(views), 25)
        self.assertTrue(all(view.title.isascii() and view.explanation.isascii() for view in views))
        self.assertEqual(views[0].step_id, "input.iso_8859_1")
        self.assertIn("Byte-mode", views[2].title)
        self.assertIn("0100", views[2].payload_text)
        matrix, source = last_matrix_at(views, len(views) - 1)
        self.assertEqual(source, 25)
        self.assertEqual(matrix.shape, (21, 21))
        np.testing.assert_array_equal(matrix, result.matrix)

    def test_partial_failures_are_teachable_without_fabricating_steps(self):
        empty = self.service.generate_qr(QRRequest(text="", source=Source.GUI))
        self.assertEqual(len(build_step_views(empty)), 0)
        too_long = self.service.generate_qr(QRRequest(text="Sugarplum_Fairy_Nightmare", source=Source.GUI))
        views = build_step_views(too_long)
        self.assertEqual(len(views), 1)
        self.assertEqual(views[0].step_id, "input.iso_8859_1")
        matrix, source = last_matrix_at(views, 0)
        self.assertIsNone(matrix)
        self.assertIsNone(source)

    def test_bit_and_codeword_payloads_are_readable(self):
        result = self.service.generate_qr(QRRequest(text="known", source=Source.GUI))
        views = {view.step_id: view for view in build_step_views(result)}
        self.assertIn("40 56 B6 E6 F7 76 E0", views["data.data_codewords"].payload_text)
        self.assertIn("208 bits", views["ecc.bitstream"].payload_text)

    def test_every_step_without_matrix_can_render_an_exportable_card(self):
        result = self.service.generate_qr(QRRequest(text="known", source=Source.GUI))
        views = build_step_views(result)
        cards = [view for view in views if view.matrix is None]
        self.assertEqual(len(cards), 17)
        for view in cards:
            figure = render_step_card(view, total=len(views))
            text = " ".join(t.get_text() for t in figure.axes[0].texts)
            self.assertIn(view.title, text)
            self.assertIn(view.payload_text.splitlines()[0].strip(), text)
            figure.clear()


@unittest.skipUnless(HAS_GUI, "GUI dependencies unavailable")
class StepGuideGUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from qr_app.presentation.qt_environment import configure_qt_environment
        configure_qt_environment()
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(["step-guide-tests"])
        cls.app.setQuitOnLastWindowClosed(False)
        from qr_app.presentation.main_window import MainWindow
        cls.window_class = MainWindow

    def test_step_guide_reads_one_generation_without_resubmitting(self):
        service = Mock(wraps=QRService())
        window = self.window_class(service=service, show_step_guide=True)
        try:
            panel, steps = window.generation_panel, window.step_panel
            self.assertEqual(len(steps.views), 0)
            self.assertFalse(steps.save_button.isEnabled())
            panel.text_input.setPlainText("known")
            result = panel.generate()
            self.assertEqual(service.generate_qr.call_count, 1)
            self.assertIs(steps.result, result)
            self.assertEqual(len(steps.views), 25)
            self.assertEqual(steps.current, 0)
            self.assertTrue(steps.save_button.isEnabled())
            with patch("qr_app.presentation.steps_panel.save_png_dialog") as save_card:
                steps.save_current()
                save_card.assert_called_once()
            steps.next_button.click()
            self.assertEqual(steps.current, 1)
            self.assertIn("Confirm the encoding plan", steps.title_label.text())
            steps.last_button.click()
            self.assertEqual(steps.current, 24)
            from qr_app.presentation.theme import TOKENS
            self.assertIn(TOKENS["subtle"], steps.phase_label.styleSheet())
            self.assertEqual(steps.title_label.objectName(), "stepTitle")
            self.assertTrue(steps.save_button.isEnabled())
            self.assertIn("21 × 21", steps.matrix_note.text())
            with patch("qr_app.presentation.steps_panel.save_png_dialog") as save:
                steps.save_current()
                save.assert_called_once()
            panel.text_input.setPlainText("changed")
            self.assertIn("previous submission", steps.status.text())
            self.assertEqual(service.generate_qr.call_count, 1)
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    def test_final_window_exposes_step_guide_and_appearance_pages(self):
        window = self.window_class(service=QRService(), show_step_guide=True, show_appearance=True)
        try:
            names = [button.accessibleName() for button in window.sidebar.buttons]
            self.assertEqual(names, ["Generate QR", "Step Guide", "Appearance",
                                     "Read QR", "Statistics", "Information"])
            self.assertEqual(window.tabs.count(), 6)
            self.assertEqual(window.tabs.tabText(3), "Read QR")
            window.step_panel.rules_button.click()
            self.app.processEvents()
            self.assertIs(window.tabs.currentWidget(), window.information_panel)
            self.assertEqual(window.information_panel.section_selector.currentData(), "step_guide")
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    def test_continuous_content_block_keeps_bottom_controls_fixed(self):
        from PyQt5.QtCore import Qt, QPoint
        from PyQt5.QtTest import QTest
        from qr_app.presentation.steps_panel import StepsPanel
        panel = StepsPanel()
        panel.resize(1000, 700)
        panel.show()
        self.app.processEvents()
        try:
            self.assertIn("No captured steps yet", panel.step_list.item(0).text())
            self.assertFalse(panel.canvas.isVisible())
            request = QRRequest(text="known", source=Source.GUI)
            result = QRService().generate_qr(request)
            panel.update_result(request, result)
            self.app.processEvents()
            bottoms = set()
            for index in range(len(panel.views)):
                panel._select_index(index)
                self.app.processEvents()
                bottoms.add((panel.payload_title.y(), panel.payload_text.y(),
                             panel.progress_bar.y(), panel.save_button.y()))
                self.assertEqual(panel.canvas.isVisible(), panel.current_matrix is not None)
                if panel.canvas.isVisible():
                    self.assertGreater(panel.canvas.y(), panel.explanation_label.y())
            self.assertEqual(len(bottoms), 1)
            panel._select_index(0)
            panel.setFocus()
            QTest.keyClick(panel, Qt.Key_Right)
            self.assertEqual(panel.current, 1)
            QTest.keyClick(panel, Qt.Key_End)
            self.assertEqual(panel.current, 24)
            QTest.keyClick(panel, Qt.Key_Home)
            self.assertEqual(panel.current, 0)
            QTest.mouseClick(panel.progress_bar, Qt.LeftButton,
                             pos=QPoint(int(panel.progress_bar.width() * 0.6), 3))
            self.app.processEvents()
            self.assertGreater(panel.current, 0)
            phase_before = panel.views[panel.current].phase
            QTest.mouseClick(panel.phase_label, Qt.LeftButton, pos=QPoint(10, 10))
            self.app.processEvents()
            self.assertEqual(panel.views[panel.current].phase, phase_before)
            self.assertEqual(panel.views[panel.current].index,
                             min(v.index for v in panel.views if v.phase == phase_before))
        finally:
            panel.dispose()
            panel.close()
            self.app.processEvents()
