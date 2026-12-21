"""Import a QR image and read it back through the decoder and the desktop page."""

import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from qr_app.models import QRRequest, Source
from qr_app.presentation.image_export import save_figure
from qr_app.presentation.renderer import render_qr
from qr_app.reading import ReadResult, ReadStatus, decoder_available, read_qr_image
from qr_app.service import QRService

HAS_GUI = (importlib.util.find_spec("PyQt5") is not None
           and importlib.util.find_spec("matplotlib") is not None)
ROOT = Path(__file__).resolve().parents[1]


class ReadModuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = QRService()
        cls._directory = tempfile.TemporaryDirectory()
        cls.directory = Path(cls._directory.name)

    @classmethod
    def tearDownClass(cls):
        cls._directory.cleanup()

    def qr_png(self, text="known", name=None):
        request = QRRequest(text=text, source=Source.GUI)
        result = self.service.generate_qr(request)
        self.assertTrue(result.generation_success)
        target = self.directory / (name or f"{text[:6].strip().replace(' ', '_')}.png")
        save_figure(render_qr(result.matrix), target)
        return target

    def test_wrong_argument_type_is_a_caller_error(self):
        with self.assertRaises(TypeError):
            read_qr_image(42)

    def test_missing_text_and_directory_inputs_are_unreadable(self):
        missing = self.directory / "absent.png"
        text_file = self.directory / "notes.png"
        text_file.write_text("not an image", encoding="utf-8")
        for source in (missing, text_file, self.directory):
            with self.subTest(source=source.name):
                self.assertEqual(read_qr_image(source).status, ReadStatus.INVALID_IMAGE)

    def test_image_without_a_qr_code_reports_no_code(self):
        blank = self.directory / "blank.png"
        Image.new("RGB", (320, 320), "white").save(blank)
        result = read_qr_image(blank)
        self.assertEqual(result.status, ReadStatus.NO_CODE)
        self.assertEqual((result.width, result.height), (320, 320))
        self.assertEqual(result.text, "")

    @unittest.skipUnless(decoder_available(), "zxing-cpp is not installed")
    def test_generated_png_round_trips_with_corners_and_level(self):
        result = read_qr_image(self.qr_png())
        self.assertEqual(result.status, ReadStatus.READ)
        self.assertTrue(result.ok)
        self.assertEqual(result.text, "known")
        self.assertEqual(result.byte_length, 5)
        self.assertEqual(result.ecc_level, "L")
        self.assertEqual(len(result.corners), 4)
        self.assertEqual(result.count, 1)
        self.assertGreater(result.width, 0)

    @unittest.skipUnless(decoder_available(), "zxing-cpp is not installed")
    def test_latin1_text_and_binary_are_returned_unchanged(self):
        text = "caf\u00e9 \u00f1"
        result = read_qr_image(self.qr_png(text, "latin1.png"))
        self.assertEqual(result.status, ReadStatus.READ)
        self.assertEqual(result.text, text)
        self.assertEqual(result.byte_length, len(text.encode("iso-8859-1")))

    @unittest.skipUnless(decoder_available(), "zxing-cpp is not installed")
    def test_rotated_and_inverted_copies_are_still_read(self):
        original = self.qr_png("rotate", "rotate.png")
        with Image.open(original) as image:
            rotated = image.convert("RGB").rotate(90, expand=True)
        rotated_path = self.directory / "rotated.png"
        rotated.save(rotated_path)
        inverted_path = self.directory / "inverted.png"
        Image.fromarray(255 - np.asarray(rotated.convert("L"))).save(inverted_path)
        self.assertEqual(read_qr_image(rotated_path).text, "rotate")
        self.assertEqual(read_qr_image(inverted_path).text, "rotate")

    def test_missing_decoder_is_reported_without_raising(self):
        image = self.qr_png("decoder", "decoder.png")
        with patch("qr_app.reading._zxing", return_value=None):
            result = read_qr_image(image)
        self.assertEqual(result.status, ReadStatus.DECODER_MISSING)
        self.assertFalse(result.ok)
        self.assertEqual(ReadResult(ReadStatus.DECODER_MISSING).text, "")


@unittest.skipUnless(HAS_GUI, "Desktop reading tests require requirements-gui.txt")
class ReadPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from qr_app.presentation.qt_environment import configure_qt_environment
        configure_qt_environment()
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(["read-panel-tests"])
        cls.app.setQuitOnLastWindowClosed(False)
        from qr_app.presentation.main_window import MainWindow
        cls.window_class = MainWindow
        cls._directory = tempfile.TemporaryDirectory()
        cls.directory = Path(cls._directory.name)
        cls.service = QRService()
        result = cls.service.generate_qr(QRRequest(text="known", source=Source.GUI))
        cls.png = cls.directory / "known.png"
        save_figure(render_qr(result.matrix), cls.png)
        blank = cls.directory / "blank.png"
        Image.new("RGB", (240, 240), "white").save(blank)
        cls.blank = blank

    @classmethod
    def tearDownClass(cls):
        cls._directory.cleanup()

    def setUp(self):
        self.window = self.window_class()
        self.panel = self.window.read_panel
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_read_page_sits_directly_under_generate(self):
        names = [button.accessibleName() for button in self.window.sidebar.buttons]
        self.assertEqual(names, ["Generate QR", "Read QR", "Information", "Statistics"])
        self.assertEqual(self.window.tabs.count(), 4)
        self.window.sidebar.buttons[1].click()
        self.assertIs(self.window.tabs.currentWidget(), self.window.read_scroll)
        self.assertTrue(self.window.sidebar.buttons[1].isChecked())
        self.assertEqual(self.window.tabs.tabText(1), "Read QR")

    def test_mask_selector_keeps_read_qr_second(self):
        from qr_app.extensions.mask_selector import select_mask
        window = self.window_class(service=QRService(mask_selector=select_mask))
        try:
            names = [button.accessibleName() for button in window.sidebar.buttons]
            self.assertEqual(names, ["Generate QR", "Read QR", "Information",
                                     "Mask Analysis", "Statistics"])
            self.assertEqual(window.tabs.count(), 5)
            self.assertEqual(window.tabs.tabText(1), "Read QR")
            window.sidebar.buttons[1].click()
            self.assertIs(window.tabs.currentWidget(), window.read_scroll)
            next(button for button in window.sidebar.buttons
                 if button.accessibleName() == "Mask Analysis").click()
            self.assertIs(window.tabs.currentWidget(), window.mask_scroll)
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    @unittest.skipUnless(decoder_available(), "zxing-cpp is not installed")
    def test_chosen_image_shows_text_metadata_and_copies_it(self):
        from PyQt5.QtWidgets import QApplication
        with patch("qr_app.presentation.read_panel.QFileDialog.getOpenFileName",
                   return_value=(str(self.png), "")):
            self.panel.choose_button.click()
        self.assertEqual(self.panel.state, "read")
        self.assertEqual(self.panel.text_output.toPlainText(), "known")
        self.assertIn("known.png", self.panel.meta_label.text())
        self.assertIn("Error correction: L", self.panel.meta_label.text())
        self.assertTrue(self.panel.copy_button.isEnabled())
        preview = self.panel.drop_zone.pixmap()
        self.assertIsNotNone(preview)
        self.assertFalse(preview.isNull())
        self.panel.copy_button.click()
        self.assertEqual(self.panel.copy_status.text(), "Copied to clipboard.")
        self.assertEqual(QApplication.clipboard().text(), "known")

    def test_clearing_removes_the_image_and_the_content(self):
        self.panel.load_image(self.png)
        self.panel.clear()
        self.assertEqual(self.panel.state, "empty")
        self.assertEqual(self.panel.text_output.toPlainText(), "")
        self.assertEqual(self.panel.meta_label.text(), "")
        self.assertFalse(self.panel.copy_button.isEnabled())
        self.assertFalse(self.panel.clear_button.isEnabled())
        preview = self.panel.drop_zone.pixmap()
        self.assertTrue(preview is None or preview.isNull())

    def test_image_without_a_qr_code_warns_and_keeps_copy_disabled(self):
        self.panel.load_image(self.blank)
        self.assertEqual(self.panel.state, "no_code")
        self.assertTrue(self.panel.warning_label.isHidden())
        self.assertFalse(self.panel.copy_button.isEnabled())

    def test_unreadable_file_reports_an_error(self):
        broken = self.directory / "broken.png"
        broken.write_text("not an image", encoding="utf-8")
        self.panel.load_image(broken)
        self.assertEqual(self.panel.state, "invalid")
        self.assertIn("could not be read", self.panel.status_label.text())
        self.assertFalse(self.panel.copy_button.isEnabled())

    def test_cancelled_dialog_changes_nothing(self):
        with patch("qr_app.presentation.read_panel.QFileDialog.getOpenFileName",
                   return_value=("", "")):
            self.assertIsNone(self.panel.choose_image())
        self.assertEqual(self.panel.state, "empty")

    def test_reading_does_not_touch_the_generation_page(self):
        panel = self.window.generation_panel
        panel.text_input.setPlainText("known")
        generated = panel.generate()
        self.panel.load_image(self.png)
        self.assertIs(panel.last_result, generated)
        self.assertEqual(panel.state, "success")
        self.assertTrue(panel.save_button.isEnabled())

    def test_reading_rules_link_opens_the_reading_section(self):
        self.panel.rules_button.click()
        self.app.processEvents()
        self.assertIs(self.window.tabs.currentWidget(), self.window.information_panel)
        self.assertEqual(self.window.information_panel.section_selector.currentData(), "reading")


class ReadEntryTests(unittest.TestCase):
    @unittest.skipUnless(HAS_GUI, "Read entry tests require requirements-gui.txt")
    def test_read_image_argument_opens_the_page_without_generating(self):
        code = (
            "import sys; from unittest.mock import patch; "
            "from qr_app.presentation.gui import main; "
            "loader = patch('qr_app.presentation.read_panel.ReadPanel.load_image'); "
            "generator = patch('qr_app.service.QRService.generate_qr', "
            "side_effect=AssertionError('must not auto-generate')); "
            "loaded = loader.start(); generated = generator.start(); "
            "code = main(['--offscreen', '--read-image', 'known.png', '--close-after-ms', '300']); "
            "loaded.assert_called_once(); "
            "assert loaded.call_args[0][0] == 'known.png', loaded.call_args; "
            "generated.assert_not_called(); sys.exit(code)"
        )
        result = subprocess.run([sys.executable, "-X", "utf8", "-c", code], cwd=ROOT,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
