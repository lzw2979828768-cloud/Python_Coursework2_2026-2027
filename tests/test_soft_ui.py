"""Navigation and responsive-layout behaviors introduced by the desktop theme."""

import importlib.util
import os
import unittest
from unittest.mock import Mock

from qr_app.service import QRService

HAS_GUI = (importlib.util.find_spec("PyQt5") is not None
           and importlib.util.find_spec("matplotlib") is not None)


@unittest.skipUnless(HAS_GUI, "Desktop UI tests require requirements-gui.txt")
class SoftUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from qr_app.presentation.qt_environment import configure_qt_environment
        configure_qt_environment()
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(["desktop-ui-tests"])
        cls.app.setQuitOnLastWindowClosed(False)
        from qr_app.presentation.main_window import MainWindow
        cls.window_class = MainWindow

    def setUp(self):
        self.service = Mock(wraps=QRService())
        self.window = self.window_class(service=self.service)
        self.panel = self.window.generation_panel
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def sidebar_button(self, name):
        return next(button for button in self.window.sidebar.buttons
                    if button.accessibleName() == name)

    def test_sidebar_buttons_and_existing_shortcuts_keep_selection_in_sync(self):
        generate = self.sidebar_button("Generate QR")
        information = self.sidebar_button("Information")
        self.assertTrue(generate.isChecked())
        information.click()
        self.assertIs(self.window.tabs.currentWidget(), self.window.information_panel)
        self.assertTrue(information.isChecked())
        self.window.information_panel.back_button.click()
        self.assertTrue(generate.isChecked())
        self.window.show_information()
        self.assertTrue(information.isChecked())
        generate.click()
        self.assertIs(self.window.tabs.currentWidget(), self.window.generation_scroll)
        self.service.generate_qr.assert_not_called()

    def test_resizing_preserves_full_navigation_and_submitted_result(self):
        self.panel.text_input.setPlainText("known")
        self.panel.generate_button.click()
        result = self.panel.last_result
        self.window.show_information()
        for width in (560, 1240, 700):
            self.window.resize(width, 520)
            self.app.processEvents()
            self.assertEqual(self.window.sidebar.width(), 216)
            self.assertTrue(self.window.sidebar.brand_text.isVisible())
            self.assertTrue(self.sidebar_button("Information").isChecked())
        self.assertIs(self.panel.last_result, result)
        self.window.show_generation()
        self.assertTrue(self.panel.save_button.isEnabled())
        self.service.generate_qr.assert_called_once()

    def test_narrow_window_reflows_both_pages_and_keeps_navigation_usable(self):
        from PyQt5.QtCore import QPoint, Qt
        self.window.resize(560, 520)
        self.app.processEvents()
        self.assertEqual(self.window.sidebar.width(), 216)
        self.assertEqual(self.panel.splitter.orientation(), Qt.Vertical)
        self.assertEqual(self.window.generation_scroll.horizontalScrollBar().maximum(), 0)
        self.sidebar_button("Information").click()
        self.app.processEvents()
        info = self.window.information_panel
        self.assertLess(info.section_selector.geometry().bottom(), info.browser.geometry().top())
        self.assertGreaterEqual(info.browser.width(), info.section_selector.width())
        for control in (info.back_button, info.section_selector):
            point = control.mapTo(self.window, QPoint(control.width() // 2, control.height() // 2))
            self.assertTrue(self.window.rect().contains(point))
        info.back_button.click()
        self.assertTrue(self.sidebar_button("Generate QR").isChecked())
        self.service.generate_qr.assert_not_called()

    def test_full_workspace_reflows_without_obscuring_presets_or_navigation(self):
        from qr_app.extensions.mask_selector import select_mask
        from qr_app.extensions.version_selector import select_version
        service = QRService(version_selector=select_version, mask_selector=select_mask)
        window = self.window_class(service=service, show_step_guide=True, show_appearance=True)
        try:
            window.show()
            window.tabs.setCurrentWidget(window.appearance_scroll)
            panel = window.appearance_panel
            for width, height in ((1240, 780), (560, 400), (1240, 780)):
                window.resize(width, height)
                self.app.processEvents()
                buttons = window.sidebar.buttons
                self.assertEqual(len(buttons), 7)
                for button in buttons:
                    self.assertTrue(window.sidebar.rect().contains(button.geometry()))
                for first, second in zip(buttons, buttons[1:]):
                    self.assertLess(first.geometry().bottom(), second.geometry().top())
                self.assertEqual(window.appearance_scroll.horizontalScrollBar().maximum(), 0)
                controls = panel.controls_widget.geometry()
                preview = panel.preview_card.geometry()
                if width == 560:
                    self.assertLess(controls.bottom(), preview.top())
                else:
                    self.assertLess(controls.right(), preview.left())
                for card in panel.preset_cards.values():
                    self.assertTrue(panel.controls_widget.rect().contains(card.geometry()))
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    def test_switcher_filters_and_cancels_without_losing_drafts(self):
        from PyQt5.QtCore import Qt
        from PyQt5.QtTest import QTest
        self.panel.text_input.setPlainText("draft")
        picker = self.window.switcher
        self.window.sidebar.switch_button.click()
        self.app.processEvents()
        self.assertTrue(picker.isVisible())
        picker.search.setText("missing")
        QTest.keyClick(picker.search, Qt.Key_Return)
        self.assertTrue(picker.isVisible())
        QTest.keyClick(picker.search, Qt.Key_Escape)
        self.assertFalse(picker.isVisible())
        self.assertIs(self.window.tabs.currentWidget(), self.window.generation_scroll)

        self.window.sidebar.switch_button.click()
        picker.search.setText("QR")
        QTest.keyClick(picker.search, Qt.Key_Down)
        QTest.keyClick(picker.search, Qt.Key_Return)
        self.assertIs(self.window.tabs.currentWidget(), self.window.read_scroll)
        self.assertFalse(picker.isVisible())
        self.assertEqual(self.panel.input_text(), "draft")
        self.service.generate_qr.assert_not_called()

    def test_appearance_mode_switch_keeps_the_matrix_and_style(self):
        window = self.window_class(service=self.service, show_appearance=True)
        try:
            window.show()
            window.generation_panel.text_input.setPlainText("hello")
            result = window.generation_panel.generate()
            panel = window.appearance_panel
            window.tabs.setCurrentWidget(window.appearance_scroll)
            panel.preset_cards["print_safe"].click()
            saved_options = panel.options
            panel.custom_view.click()
            self.assertTrue(panel.shape_combo.isVisible())
            self.assertEqual(panel.options, saved_options)
            panel.preset_view.click()
            self.assertTrue(panel.preset_cards["print_safe"].isChecked())
            self.assertTrue(panel.preset_cards["print_safe"].isVisible())
            panel.preset_cards["custom"].click()
            self.assertTrue(panel.custom_view.isChecked())
            self.assertIs(panel.result, result)
            self.service.generate_qr.assert_called_once()
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    def test_input_rules_link_preserves_draft_and_submitted_result(self):
        self.panel.text_input.setPlainText("known")
        self.panel.generate_button.click()
        result = self.panel.last_result
        self.panel.text_input.setPlainText("new\ndraft")
        self.panel.input_rules_button.click()
        self.app.processEvents()
        self.assertIs(self.window.tabs.currentWidget(), self.window.information_panel)
        self.assertEqual(self.window.information_panel.section_selector.currentData(), "input")
        self.window.information_panel.back_button.click()
        self.assertEqual(self.panel.input_text(), "new\ndraft")
        self.assertIs(self.panel.last_result, result)
        self.assertEqual(self.panel.state, "editing")
        self.assertFalse(self.panel.save_button.isEnabled())
        self.service.generate_qr.assert_called_once()


if __name__ == "__main__":
    unittest.main()
