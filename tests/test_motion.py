"""Motion must not change requests, focus, page state or action timing."""

import os
import unittest
from unittest.mock import Mock

from qr_app.service import QRService


class MotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from qr_app.presentation.qt_environment import configure_qt_environment
        configure_qt_environment()
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        from qr_app.presentation.main_window import MainWindow
        self.app.setProperty("reducedMotion", False)
        self.service = Mock(wraps=QRService())
        self.window = MainWindow(self.service)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        from PyQt5.QtCore import QCoreApplication, QEvent
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()
        self.app.setProperty("reducedMotion", False)

    def test_rapid_navigation_preserves_result_and_only_last_page_survives(self):
        from PyQt5.QtTest import QTest
        panel = self.window.generation_panel
        panel.text_input.setPlainText("known")
        panel.generate_button.click()
        result = panel.last_result
        for index in (1, 2, 0, 2, 1, 0):
            self.window.sidebar.buttons[index].click()
            self.assertEqual(self.window.tabs.currentIndex(), index)
            QTest.qWait(35)
        QTest.qWait(820)
        self.assertFalse(self.window.tabs.overlay.isVisible())
        self.assertIsNone(self.window.tabs.overlay.old)
        self.assertIsNone(self.window.tabs.overlay.new)
        self.assertIs(panel.last_result, result)
        self.assertEqual(panel.input_text(), "known")
        self.assertTrue(panel.save_button.isEnabled())
        self.service.generate_qr.assert_called_once()

    def test_typing_during_transition_reveals_live_editor_immediately(self):
        from PyQt5.QtTest import QTest
        self.window.show_information()
        QTest.qWait(40)
        self.window.show_generation()
        self.app.processEvents()
        self.assertTrue(self.window.tabs.overlay.isVisible())
        QTest.keyClicks(self.window.generation_panel.text_input, "draft")
        self.assertFalse(self.window.tabs.overlay.isVisible())
        self.assertEqual(self.window.generation_panel.input_text(), "draft")
        self.service.generate_qr.assert_not_called()

    def test_keyboard_navigation_and_help_anchor_do_not_wait_for_animation(self):
        from PyQt5.QtCore import Qt
        from PyQt5.QtTest import QTest
        button = self.window.sidebar.buttons[1]
        button.setFocus()
        QTest.keyClick(button, Qt.Key_Space)
        self.assertEqual(self.window.tabs.currentIndex(), 1)
        self.window.show_information_section("privacy")
        self.app.processEvents()
        self.assertEqual(self.window.information_panel.section_selector.currentData(), "privacy")
        self.assertGreater(self.window.information_panel.browser.verticalScrollBar().value(), 0)
        QTest.qWait(820)
        self.assertEqual(self.window.tabs.currentIndex(), 2)
        self.service.generate_qr.assert_not_called()

    def test_sidebar_reversal_finishes_at_latest_width_without_changing_page(self):
        from PyQt5.QtTest import QTest
        self.window.show_read()
        self.window.toggle_navigation()
        QTest.qWait(75)
        self.assertGreater(self.window.sidebar.width(), 72)
        self.assertLess(self.window.sidebar.width(), 216)
        self.window.toggle_navigation()
        QTest.qWait(280)
        self.assertEqual(self.window.sidebar.width(), 216)
        self.assertFalse(self.window.sidebar.compact)
        self.assertEqual(self.window.tabs.currentIndex(), 1)
        self.assertTrue(self.window.sidebar.brand_text.isVisible())

    def test_reduced_motion_interrupts_every_transition_and_keeps_actions_live(self):
        from PyQt5.QtTest import QTest
        self.window.show_read()
        QTest.qWait(30)
        self.window.toggle_navigation()
        self.app.setProperty("reducedMotion", True)
        self.assertFalse(self.window.tabs.overlay.isVisible())
        self.assertEqual(self.window.sidebar.width(), 72)
        self.window.show_information()
        self.assertFalse(self.window.tabs.overlay.isVisible())
        self.window.toggle_navigation()
        self.assertEqual(self.window.sidebar.width(), 216)
        self.assertEqual(self.window.tabs.currentIndex(), 2)

    def test_resize_and_close_cancel_pending_frames(self):
        from PyQt5.QtTest import QTest
        self.window.show_information()
        self.window.resize(480, 400)
        self.app.processEvents()
        self.assertFalse(self.window.tabs.overlay.isVisible())
        self.assertEqual(self.window.sidebar.width(), 72)
        self.window.show_generation()
        self.window.close()
        QTest.qWait(820)
        self.assertFalse(self.window.tabs.overlay.isVisible())
        self.assertIsNone(self.window.tabs.overlay.old)
        self.service.generate_qr.assert_not_called()

    def test_popup_opening_keeps_keyboard_commit_single_and_immediate(self):
        from PyQt5.QtCore import Qt
        from PyQt5.QtTest import QSignalSpy, QTest
        self.window.show_information()
        self.app.setProperty("reducedMotion", True)
        self.app.setProperty("reducedMotion", False)
        combo = self.window.information_panel.section_selector
        changed = QSignalSpy(combo.currentIndexChanged)
        combo.showPopup()
        self.assertFalse(combo._popup.mask().isEmpty())
        self.assertLess(combo._popup.mask().boundingRect().height(), combo._popup.height())
        QTest.keyClick(combo.view(), Qt.Key_Down)
        QTest.keyClick(combo.view(), Qt.Key_Return)
        self.assertEqual(combo.currentData(), "reading")
        self.assertEqual(len(changed), 1)
        self.assertFalse(combo._popup.isVisible())
        self.assertTrue(combo._popup.mask().isEmpty())
        self.service.generate_qr.assert_not_called()

    def test_popup_cancel_reopen_and_reduced_motion_leave_no_clip(self):
        from PyQt5.QtCore import Qt
        from PyQt5.QtTest import QTest
        self.window.show_information()
        combo = self.window.information_panel.section_selector
        combo.showPopup()
        QTest.qWait(40)
        QTest.keyClick(combo.view(), Qt.Key_Escape)
        self.assertEqual(combo.currentData(), "start")
        combo.showPopup()
        self.app.setProperty("reducedMotion", True)
        self.assertTrue(combo._popup.mask().isEmpty())
        self.assertTrue(combo._popup.isVisible())
        combo.hidePopup()
        combo.showPopup()
        self.assertTrue(combo._popup.mask().isEmpty())
        self.window.close()
        QTest.qWait(230)
        self.assertFalse(combo._popup.isVisible())


if __name__ == "__main__":
    unittest.main()
