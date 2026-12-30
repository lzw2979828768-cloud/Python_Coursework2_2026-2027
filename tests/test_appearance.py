"""Accessible appearance presets, risk assessment, filters and validation."""

from dataclasses import replace
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from matplotlib.colors import to_rgba
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from qr_app.extensions.appearance import (
    AppearanceOptions, PRESET_SCENARIOS, RiskLevel, USER_CONDITIONS,
    appearance_summary, assess_risk, assess_scannability, contrast_ratio,
    preset_description, preset_options, preset_scenarios, render_appearance,
)
from qr_app.extensions.filtering import FILTER_NAMES, FILTER_TITLES, FILTER_DESCRIPTIONS, render_filtered_figure
from qr_app.extensions.validation import validate_styled_png
from qr_app.models import QRRequest, Source
from qr_app.presentation.image_export import save_figure
from qr_app.reading import decoder_available, read_qr_image
from qr_app.service import QRService

HAS_GUI = importlib.util.find_spec("PyQt5") is not None


class AppearanceModuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = QRService()
        cls.result = cls.service.generate_qr(QRRequest(text="known", source=Source.GUI))
        cls.matrix = cls.result.matrix.copy()

    def test_presets_keep_high_contrast_and_do_not_mutate_matrix(self):
        for name in ("standard", "high_contrast", "colorblind_safe", "low_glare", "print_safe"):
            with self.subTest(name=name):
                options = preset_options(name)
                self.assertGreaterEqual(contrast_ratio(options.dark_color, options.light_color), 7.0)
                safe, warnings = assess_scannability(options)
                self.assertTrue(safe, warnings)
                figure = render_appearance(self.matrix, options)
                try:
                    np.testing.assert_array_equal(self.matrix, self.result.matrix)
                    self.assertFalse(self.result.matrix.flags.writeable)
                finally:
                    figure.clear()

    def test_every_preset_has_a_distinct_english_explanation(self):
        descriptions = [preset_description(name) for name in
                        ("standard", "high_contrast", "colorblind_safe",
                         "low_glare", "print_safe", "custom")]
        self.assertEqual(len(set(descriptions)), len(descriptions))
        self.assertTrue(all(text.isascii() and len(text) > 40 for text in descriptions))
        self.assertIn("colour-vision", preset_description("colorblind_safe"))

    def test_shapes_and_frame_change_patches_without_changing_modules(self):
        dark_count = int(self.matrix.sum())
        for shape, patch_type in (("square", Rectangle), ("rounded", FancyBboxPatch), ("circle", Circle)):
            with self.subTest(shape=shape):
                options = AppearanceOptions(preset="custom", module_shape=shape, frame=True,
                                            quiet_zone_modules=6, module_pixels=12)
                figure = render_appearance(self.matrix, options)
                try:
                    axes = figure.axes[0]
                    dark_rgba = to_rgba(options.dark_color)
                    dark_patches = [p for p in axes.patches
                                    if isinstance(p, patch_type) and p.get_facecolor() == dark_rgba]
                    self.assertEqual(len(dark_patches), dark_count)
                    side = self.matrix.shape[0] + 2 * (6 + 1)
                    self.assertAlmostEqual(figure.get_figwidth() * figure.dpi, side * 12)
                finally:
                    figure.clear()
        np.testing.assert_array_equal(self.matrix, self.result.matrix)

    def test_low_contrast_and_rounding_produce_scannability_warnings(self):
        poor = AppearanceOptions(preset="custom", dark_color="#777777", light_color="#FFFFFF",
                                 module_shape="circle", module_pixels=4)
        safe, warnings = assess_scannability(poor)
        self.assertFalse(safe)
        self.assertTrue(any("Contrast is below" in warning for warning in warnings))
        self.assertTrue(any("Rounded or circular" in warning for warning in warnings))
        self.assertTrue(any("Small module size" in warning for warning in warnings))

    def test_three_level_risk_assessment_has_a_fix_for_every_finding(self):
        low = assess_risk(preset_options("standard"))
        medium = assess_risk(AppearanceOptions(preset="custom", dark_color="#666666",
                                               module_shape="rounded", module_pixels=7))
        high_options = AppearanceOptions(preset="custom", dark_color="#FFFFFF",
                                         light_color="#000000", image_filter="invert")
        high = assess_risk(high_options)
        self.assertEqual(low.level, RiskLevel.LOW)
        self.assertEqual(medium.level, RiskLevel.MEDIUM)
        self.assertEqual(high.level, RiskLevel.HIGH)
        self.assertTrue(low.safe)
        self.assertTrue(low.is_heuristic)
        for report in (medium, high):
            self.assertTrue(report.findings)
            self.assertEqual(len(report.findings), len(set(report.problems)))
            for finding in report.findings:
                self.assertTrue(finding.fix)
                self.assertTrue(finding.impact)
                self.assertTrue(finding.problem.isascii())
                self.assertNotIn(";", finding.fix)
        self.assertTrue(any("Inverted colours" in p for p in high.problems))
        self.assertTrue(any("Colour inversion filter" in p for p in high.problems))
        self.assertIn("Risk level: HIGH", appearance_summary(high_options))

    def test_five_user_conditions_and_low_glare_guidance(self):
        mapped = {condition for conditions in PRESET_SCENARIOS.values() for condition in conditions}
        for condition in USER_CONDITIONS:
            self.assertIn(condition, mapped)
        self.assertIn("low screen brightness", PRESET_SCENARIOS["high_contrast"])
        self.assertNotIn("low screen brightness", PRESET_SCENARIOS["low_glare"])
        self.assertIn("strong ambient light", PRESET_SCENARIOS["low_glare"])
        self.assertIn("low screen brightness", preset_description("low_glare"))
        self.assertTrue(preset_scenarios("colorblind_safe").isascii())

    def test_filters_and_custom_styles_never_mutate_the_matrix(self):
        original = bytes(self.matrix.tobytes())
        for name in FILTER_NAMES:
            with self.subTest(filter=name):
                options = replace(preset_options("colorblind_safe"), image_filter=name,
                                  module_shape="circle", frame=True)
                figure = render_filtered_figure(self.matrix, options)
                try:
                    self.assertEqual(bytes(self.matrix.tobytes()), original)
                    self.assertFalse(self.result.matrix.flags.writeable)
                finally:
                    figure.clear()

    @unittest.skipUnless(decoder_available(), "zxing-cpp is not installed")
    def test_filtered_exports_decode_and_validation_reports_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in FILTER_NAMES:
                with self.subTest(filter=name):
                    options = replace(preset_options("standard"), image_filter=name)
                    path = Path(directory) / f"{name}.png"
                    figure = render_filtered_figure(self.matrix, options)
                    try:
                        save_figure(figure, path)
                    finally:
                        figure.clear()
                    result = validate_styled_png(path, "known")
                    self.assertTrue(result.passed, result.note)
                    self.assertEqual(result.decoder, "zxing-cpp")
                    self.assertEqual(result.decoded_text, "known")
                    mismatch = validate_styled_png(path, "other")
                    self.assertEqual(mismatch.status, "mismatch")
                    self.assertFalse(mismatch.passed)
                    self.assertNotIn(";", mismatch.note)

    @unittest.skipUnless(decoder_available(), "zxing-cpp is not installed")
    def test_custom_background_image_keeps_quiet_zone_and_decodes(self):
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as directory:
            background = Path(directory) / "tree.png"
            image = Image.new("RGB", (240, 240), "#EAF4FB")
            draw = ImageDraw.Draw(image)
            draw.polygon([(120, 20), (40, 180), (200, 180)], fill="#2E7D4F")
            draw.rectangle((110, 180, 130, 220), fill="#6B4423")
            image.save(background)
            options = AppearanceOptions(preset="custom", background_image=str(background))
            report = assess_risk(options)
            self.assertEqual(report.level, RiskLevel.MEDIUM)
            self.assertIn("background picture", report.problems[0])
            self.assertTrue(all(f.fix for f in report.findings))
            target = Path(directory) / "background_qr.png"
            figure = render_appearance(self.matrix, options)
            try:
                save_figure(figure, target)
                with Image.open(target) as exported:
                    rgb = exported.convert("RGB")
                    corner = rgb.getpixel((2, 2))
                    self.assertEqual(corner, (255, 255, 255))
            finally:
                figure.clear()
            result = validate_styled_png(target, "known")
            self.assertTrue(result.passed, result.note)
            np.testing.assert_array_equal(self.matrix, self.result.matrix)
            self.assertFalse(self.result.matrix.flags.writeable)

    @unittest.skipUnless(decoder_available(), "zxing-cpp is not installed")
    def test_custom_border_image_surrounds_solid_quiet_zone_and_decodes(self):
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as directory:
            border = Path(directory) / "gold_border.png"
            image = Image.new("RGB", (240, 240), "#D4A72C")
            draw = ImageDraw.Draw(image)
            draw.rectangle((12, 12, 228, 228), outline="#5C3A00", width=10)
            image.save(border)
            options = AppearanceOptions(preset="custom", frame=True, frame_image=str(border))
            report = assess_risk(options)
            self.assertEqual(report.level, RiskLevel.MEDIUM)
            self.assertTrue(any("custom border picture" in problem for problem in report.problems))
            self.assertTrue(all(f.fix for f in report.findings))
            target = Path(directory) / "border_qr.png"
            figure = render_appearance(self.matrix, options)
            try:
                save_figure(figure, target)
                with Image.open(target) as exported:
                    rgb = exported.convert("RGB")
                    self.assertNotEqual(rgb.getpixel((2, 2)), (255, 255, 255))
                    self.assertEqual(rgb.getpixel((60, 60)), (255, 255, 255))
            finally:
                figure.clear()
            result = validate_styled_png(target, "known")
            self.assertTrue(result.passed, result.note)
            np.testing.assert_array_equal(self.matrix, self.result.matrix)
            self.assertFalse(self.result.matrix.flags.writeable)

    def test_uploaded_picture_is_fitted_at_export_resolution(self):
        from qr_app.extensions.appearance import load_picture_array
        from PIL import Image
        with tempfile.TemporaryDirectory() as directory:
            picture = Path(directory) / "scene.png"
            gradient = Image.new("RGB", (64, 64))
            for x in range(64):
                for y in range(64):
                    gradient.putpixel((x, y), (x * 4, y * 4, 128))
            gradient.save(picture)
            crisp = load_picture_array(str(picture), 480, "#FFFFFF", 0.0)
            self.assertEqual(crisp.shape, (480, 480, 3))
            self.assertAlmostEqual(float(crisp[0, 0, 2]), 128 / 255, places=2)
            self.assertAlmostEqual(float(crisp[-1, -1, 0]), 252 / 255, places=2)
            self.assertAlmostEqual(float(crisp[-1, -1, 1]), 252 / 255, places=2)

    def test_frame_stroke_is_symmetric_and_border_width_changes_qr_share(self):
        from qr_app.extensions.appearance import frame_margin_modules, render_appearance
        from qr_app.extensions.filtering import render_filtered_image
        from PIL import Image

        def stroke_geometry(path, *, inverted=False):
            with Image.open(path) as exported:
                rgb = np.asarray(exported.convert("RGB"), dtype=np.float32)
            height, width, _ = rgb.shape
            luminance = rgb.mean(axis=2)
            hit = luminance > 200 if inverted else luminance < 100
            top = next(y for y in range(height // 4) if hit[y, :].mean() > 0.8)
            bottom = next(y for y in range(height // 4) if hit[height - 1 - y, :].mean() > 0.8)
            left = next(x for x in range(width // 4) if hit[:, x].mean() > 0.8)
            right = next(x for x in range(width // 4) if hit[:, width - 1 - x].mean() > 0.8)
            thickness = sum(1 for y in range(height // 4) if hit[y, :].mean() > 0.8)
            return top, bottom, left, right, thickness

        narrow = AppearanceOptions(preset="custom", frame=True, frame_width_modules=3)
        self.assertEqual(frame_margin_modules(narrow), 1)
        self.assertEqual(frame_margin_modules(AppearanceOptions(
            preset="custom", frame=True, frame_image="border.png", frame_width_modules=3)), 3)
        self.assertEqual(frame_margin_modules(AppearanceOptions(
            preset="custom", frame=True, frame_image="border.png", frame_width_modules=9)), 9)
        with tempfile.TemporaryDirectory() as directory:
            stroke_thicknesses = []
            for name, width in (("thin", 3), ("thick", 9)):
                options = AppearanceOptions(preset="custom", frame=True,
                                            module_pixels=12, frame_width_modules=width)
                outline = Path(directory) / f"{name}.png"
                figure = render_appearance(self.matrix, options)
                try:
                    save_figure(figure, outline)
                finally:
                    figure.clear()
                top, bottom, left, right, thickness = stroke_geometry(outline)
                # The axes span (-0.5, side - 0.5), so a centred outline has
                # equal distances from all four image edges, before and after
                # colour inversion.
                self.assertLessEqual(abs(top - bottom), 1)
                self.assertLessEqual(abs(left - right), 1)
                self.assertLessEqual(abs(top - left), 1)
                stroke_thicknesses.append(thickness)
                inverted = replace(options, image_filter="invert")
                inverted_path = Path(directory) / f"{name}_inverted.png"
                render_filtered_image(self.matrix, inverted).image.save(inverted_path)
                top, bottom, left, right, _ = stroke_geometry(inverted_path, inverted=True)
                self.assertLessEqual(abs(top - bottom), 1)
                self.assertLessEqual(abs(left - right), 1)
                self.assertLessEqual(abs(top - left), 1)
            self.assertGreater(stroke_thicknesses[1], stroke_thicknesses[0])
            border = Path(directory) / "sample_border.png"
            Image.new("RGB", (64, 64), "#D4A72C").save(border)
            for name, width in (("narrow", 3), ("wide", 9)):
                options = AppearanceOptions(preset="custom", frame=True,
                                            frame_image=str(border), frame_width_modules=width)
                target = Path(directory) / f"{name}.png"
                figure = render_appearance(self.matrix, options)
                try:
                    save_figure(figure, target)
                    with Image.open(target) as exported:
                        rgb = exported.convert("RGB")
                        # The solid quiet zone stays centred inside the border
                        # band, so edge pixels remain symmetric.
                        self.assertEqual(rgb.getpixel((10, 10)), rgb.getpixel((rgb.width - 11, 10)))
                        self.assertEqual(rgb.getpixel((10, 10)), rgb.getpixel((10, rgb.height - 11)))
                finally:
                    figure.clear()
            with Image.open(Path(directory) / "narrow.png") as a, \
                    Image.open(Path(directory) / "wide.png") as b:
                self.assertLess(a.width, b.width)
                self.assertTrue(validate_styled_png(Path(directory) / "wide.png", "known").passed)
        with self.assertRaises(ValueError):
            AppearanceOptions(frame_width_modules=2)

    @unittest.skipUnless(decoder_available(), "zxing-cpp is not installed")
    def test_colorblind_safe_preset_still_decodes(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "colorblind_safe.png"
            figure = render_appearance(self.matrix, preset_options("colorblind_safe"))
            try:
                save_figure(figure, target)
            finally:
                figure.clear()
            decoded = read_qr_image(target)
            self.assertEqual(decoded.text, "known")


@unittest.skipUnless(HAS_GUI, "GUI dependencies unavailable")
class AppearanceGUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from qr_app.presentation.qt_environment import configure_qt_environment
        configure_qt_environment()
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(["appearance-tests"])
        cls.app.setQuitOnLastWindowClosed(False)
        from qr_app.presentation.main_window import MainWindow
        cls.window_class = MainWindow

    def test_appearance_panel_reads_one_generation_without_resubmitting(self):
        service = Mock(wraps=QRService())
        window = self.window_class(service=service, show_appearance=True)
        try:
            panel, appearance = window.generation_panel, window.appearance_panel
            self.assertFalse(appearance.save_button.isEnabled())
            panel.text_input.setPlainText("known")
            result = panel.generate()
            self.assertEqual(service.generate_qr.call_count, 1)
            self.assertIs(appearance.result, result)
            self.assertTrue(appearance.save_button.isEnabled())
            self.assertIn("Standard preset", appearance.summary.text())
            self.assertIn("Risk level: LOW", appearance.summary.text())
            self.assertEqual(appearance.dark_button.text(), "Module colour")
            self.assertEqual(appearance.light_button.text(), "Background colour")
            appearance.preset_combo.setCurrentIndex(appearance.preset_combo.findData("colorblind_safe"))
            self.assertEqual(appearance.options.dark_color, "#0B2545")
            self.assertIn("colour-vision", appearance.description.text())
            self.assertEqual(result.matrix.sum(), int(self._dark_count(result.matrix)))
            appearance.shape_combo.setCurrentIndex(appearance.shape_combo.findData("rounded"))
            self.assertIn("Rounded or circular", appearance.warning_label.text())
            self.assertIn("Fix: Use square modules", appearance.fix_label.text())
            appearance.filter_combo.setCurrentIndex(appearance.filter_combo.findData("invert"))
            self.assertIn("Risk level: HIGH", appearance.summary.text())
            self.assertIn("Fix: Use no filter", appearance.fix_label.text())
            with patch("qr_app.presentation.appearance_panel.save_png_dialog") as save:
                appearance.save_current()
                save.assert_called_once()
            panel.text_input.setPlainText("changed")
            self.assertIn("previous submission", appearance.status.text())
            self.assertEqual(service.generate_qr.call_count, 1)
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    def test_appearance_user_messages_use_plain_sentences_without_semicolons(self):
        from qr_app.extensions.appearance import appearance_summary, assess_risk, preset_options
        from qr_app.extensions.validation import validate_styled_png
        options = preset_options("standard")
        self.assertNotIn(";", appearance_summary(options))
        self.assertTrue(appearance_summary(options).startswith("Standard preset."))
        custom = replace(options, preset="custom", module_shape="circle", frame=True,
                         image_filter="invert")
        texts = [appearance_summary(custom), *assess_risk(custom).problems,
                 *(f.fix for f in assess_risk(custom).findings),
                 *FILTER_DESCRIPTIONS.values(), *FILTER_TITLES.values(),
                 preset_scenarios("custom"),
                 validate_styled_png("missing.png", "known").note]
        background_finding = next(f for f in assess_risk(
            AppearanceOptions(background_image="scene.png")).findings
            if "background picture" in f.problem)
        texts.extend([background_finding.problem, background_finding.impact, background_finding.fix])
        border_finding = next(f for f in assess_risk(
            AppearanceOptions(frame=True, frame_image="border.png")).findings
            if "custom border picture" in f.problem)
        texts.extend([border_finding.problem, border_finding.impact, border_finding.fix])
        for text in texts:
            self.assertNotIn(";", text)
        window = self.window_class(service=Mock(wraps=QRService()), show_appearance=True)
        try:
            appearance = window.appearance_panel
            for widget in (appearance.size_combo, appearance.quiet_combo,
                           appearance.filter_combo, appearance.dark_button, appearance.light_button,
                           appearance.background_button, appearance.clear_background_button,
                           appearance.border_button, appearance.clear_border_button):
                self.assertNotIn(";", widget.toolTip())
            self.assertNotIn(";", appearance.dark_button.text())
            self.assertNotIn(";", appearance.light_button.text())
            self.assertNotIn(";", appearance.background_button.text())
            self.assertNotIn(";", appearance.clear_background_button.text())
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    def test_preset_cards_are_exclusive_and_hover_is_not_checked_blue(self):
        from qr_app.presentation.theme import TOKENS, application_stylesheet
        style = application_stylesheet()
        hover = next(line for line in style.splitlines() if line.startswith("QPushButton#presetCard:hover"))
        self.assertIn(TOKENS["action_soft"], hover)
        self.assertNotIn("3px solid " + TOKENS["action"], hover)
        window = self.window_class(service=Mock(wraps=QRService()), show_appearance=True)
        try:
            appearance = window.appearance_panel
            for key in ("standard", "print_safe", "custom"):
                appearance._choose_preset(key)
                checked = [name for name, card in appearance.preset_cards.items() if card.isChecked()]
                self.assertEqual(checked, [key])
            appearance.size_combo.setCurrentIndex(appearance.size_combo.findData(8))
            self.assertEqual(appearance.options.preset, "custom")
            self.assertEqual([name for name, card in appearance.preset_cards.items() if card.isChecked()],
                             ["custom"])
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    def test_selected_preset_export_size_and_good_to_know_link(self):
        from qr_app.presentation.theme import TOKENS, application_stylesheet
        checked = next(line for line in application_stylesheet().splitlines()
                       if line.startswith("QPushButton#presetCard:checked"))
        self.assertIn("3px solid " + TOKENS["action"], checked)
        window = self.window_class(service=Mock(wraps=QRService()), show_appearance=True)
        try:
            panel, appearance = window.generation_panel, window.appearance_panel
            panel.text_input.setPlainText("known")
            panel.generate()
            self.app.processEvents()
            card = appearance.preset_cards["standard"]
            self.assertEqual((card.main_text, card.detail_text), ("Standard", "Black / white"))
            self.assertNotIn("✓", card.text())
            self.assertIn("3px solid " + TOKENS["action"], checked)
            appearance.size_combo.setCurrentIndex(appearance.size_combo.findData(16))
            self.assertIn("16 px per module", appearance.export_label.text())
            self.assertIn("464 x 464 px", appearance.export_label.text())
            from PyQt5.QtWidgets import QFrame
            guide = window.generation_panel.findChild(QFrame, "inputGuide")
            self.assertFalse(guide.isHidden())
            appearance.rules_button.click()
            self.app.processEvents()
            self.assertIs(window.tabs.currentWidget(), window.information_panel)
            self.assertEqual(window.information_panel.section_selector.currentData(), "appearance")
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    def test_background_image_choose_and_clear(self):
        from PIL import Image
        from PyQt5.QtWidgets import QFileDialog
        with tempfile.TemporaryDirectory() as directory:
            background = Path(directory) / "scene.png"
            Image.new("RGB", (64, 64), "#EAF4FB").save(background)
            window = self.window_class(service=Mock(wraps=QRService()), show_appearance=True)
            try:
                panel, appearance = window.generation_panel, window.appearance_panel
                panel.text_input.setPlainText("known")
                panel.generate()
                self.app.processEvents()
                with patch.object(QFileDialog, "getOpenFileName",
                                  return_value=(str(background), "Images (*.png)")):
                    appearance.background_button.click()
                self.assertEqual(appearance.options.background_image, str(background))
                self.assertEqual(appearance.options.preset, "custom")
                self.assertIn("scene.png", appearance.background_button.text())
                self.assertTrue(appearance.clear_background_button.isEnabled())
                self.assertFalse(appearance.warning_label.isHidden())
                appearance.clear_background_button.click()
                self.assertIsNone(appearance.options.background_image)
                self.assertEqual(appearance.background_button.text(), "Choose background")
                self.assertFalse(appearance.clear_background_button.isEnabled())
            finally:
                window.close()
                window.deleteLater()
                self.app.processEvents()

    def test_save_current_validates_saved_artifact_returned_by_dialog(self):
        service = QRService()
        request = QRRequest(text="known", source=Source.GUI)
        result = service.generate_qr(request)
        window = self.window_class(service=service, show_appearance=True)
        try:
            appearance = window.appearance_panel
            appearance.update_result(request, result)
            with tempfile.TemporaryDirectory() as folder:
                target = Path(folder) / "styled.png"
                figure = render_appearance(result.matrix, appearance.options)
                try:
                    artifact = save_figure(figure, target)
                finally:
                    figure.clear()
                with patch("qr_app.presentation.appearance_panel.save_png_dialog",
                           return_value=artifact):
                    appearance.save_current()
                self.assertIsNotNone(appearance._last_validation)
                self.assertTrue(appearance._last_validation.passed)
                self.assertEqual(appearance._last_validation.decoded_text, "known")
                self.assertIn("Decoder check passed", appearance.validation_label.text())
        finally:
            window.close()
            window.deleteLater()
            self.app.processEvents()

    @staticmethod
    def _dark_count(matrix):
        return int(np.asarray(matrix).sum())
