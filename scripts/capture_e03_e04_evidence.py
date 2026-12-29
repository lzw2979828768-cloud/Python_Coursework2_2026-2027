"""Capture reproducible E03/E04 GUI screenshots and scannability evidence.

Run from the repository root:
    ./.venv/Scripts/python.exe -X utf8 scripts/capture_e03_e04_evidence.py

The script uses an offscreen Qt platform and the Agg matplotlib backend, so it
does not require a visible desktop. It writes annotated screenshots and a JSON
verification report into evidence/integration/. It never modifies QRResult.matrix.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime, timezone

# On Windows, the native platform renders text correctly in QWidget.grab();
# the offscreen plugin drops font glyphs in some Qt builds.
if sys.platform == "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "windows")
else:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")

from matplotlib import __version__ as mpl_version
from PIL import Image, ImageDraw
from PyQt5.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from qr_app.extensions.appearance import (  # noqa: E402
    appearance_summary, assess_risk, assess_scannability, contrast_ratio,
    preset_options, render_appearance,
)
from qr_app.extensions.mask_selector import select_mask  # noqa: E402
from qr_app.extensions.step_explainer import build_step_views, render_step_card  # noqa: E402
from qr_app.extensions.validation import validate_styled_png  # noqa: E402
from qr_app.extensions.version_selector import select_version  # noqa: E402
from qr_app.presentation.main_window import MainWindow  # noqa: E402
from qr_app.reading import read_qr_image  # noqa: E402
from qr_app.service import QRService  # noqa: E402
from qr_app.usage_log import GenerationLog  # noqa: E402

OUT = ROOT / "evidence" / "integration"
OUT.mkdir(parents=True, exist_ok=True)


def _matrix_digest(matrix) -> str:
    return hashlib.sha256(matrix.tobytes()).hexdigest()


def _save_widget(widget, name: str) -> str:
    path = OUT / name
    if not widget.grab().save(str(path), "PNG"):
        raise RuntimeError(f"Could not save widget screenshot: {path}")
    return str(path.relative_to(ROOT)).replace("\\", "/")


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    # Disable decorative page-transition overlays so screenshots show the live page.
    app.setProperty("reducedMotion", True)
    # Mirror the integrated service assembled by qr_app/presentation/gui.py so
    # every page and sidebar entry matches the delivered application.
    log = GenerationLog()
    service = QRService(version_selector=select_version, mask_selector=select_mask,
                        usage_logger=log)
    window = MainWindow(service=service, usage_log=log,
                        show_step_guide=True, show_appearance=True)
    window.show()
    app.processEvents()

    screenshots = {}
    # Empty states before submission, so the customer-facing workspace is documented.
    window.tabs.setCurrentWidget(window.step_scroll)
    app.processEvents()
    screenshots["step_guide_empty"] = _save_widget(window, "e03_step_guide_empty.png")
    window.tabs.setCurrentWidget(window.appearance_scroll)
    app.processEvents()
    screenshots["appearance_empty"] = _save_widget(window, "e04_appearance_empty.png")
    window.tabs.setCurrentWidget(window.generation_scroll)
    app.processEvents()

    # Generate the public 'known' test string through the real desktop flow.
    panel = window.generation_panel
    panel.text_input.setPlainText("known")
    panel.generate()
    app.processEvents()
    result = panel.last_result
    if result is None or not result.generation_success:
        raise RuntimeError("Baseline generation of 'known' failed")

    screenshots["generate"] = _save_widget(window, "gui_generate_known.png")

    # E03: Step Guide with real captured trace steps.
    window.tabs.setCurrentWidget(window.step_scroll)
    app.processEvents()
    screenshots["step_guide_first"] = _save_widget(window, "e03_step_guide_first.png")
    window.step_panel.last_button.click()
    app.processEvents()
    screenshots["step_guide_last"] = _save_widget(window, "e03_step_guide_last.png")
    views = build_step_views(result)
    if len(views) != 25:
        raise RuntimeError(f"Expected 25 trace steps, got {len(views)}")
    card_png = OUT / "e03_step_01_card.png"
    card_figure = render_step_card(views[0], total=len(views))
    card_figure.savefig(card_png, dpi=128)
    card_figure.clear()

    # E03: export the final matrix snapshot PNG and decode it independently.
    e03_png = OUT / "e03_final_step_matrix.png"
    figure = render_appearance(result.matrix, preset_options("standard"))
    figure.savefig(e03_png, dpi=150)
    figure.clear()
    e03_decode = read_qr_image(e03_png)

    # E04: Appearance page, presets and scannability warnings.
    window.tabs.setCurrentWidget(window.appearance_scroll)
    app.processEvents()
    screenshots["appearance_standard"] = _save_widget(window, "e04_appearance_standard.png")

    def _choose_preset(key: str) -> int:
        index = window.appearance_panel.preset_combo.findData(key)
        if index < 0:
            raise RuntimeError(f"Unknown preset: {key}")
        window.appearance_panel.preset_combo.setCurrentIndex(index)
        app.processEvents()
        return index

    _choose_preset("colorblind_safe")
    screenshots["appearance_colorblind_safe"] = _save_widget(
        window, "e04_appearance_colorblind_safe.png"
    )

    window.appearance_panel.shape_combo.setCurrentIndex(1)  # rounded
    app.processEvents()
    screenshots["appearance_rounded_warning"] = _save_widget(
        window, "e04_appearance_rounded_warning.png"
    )
    rounded_warning = window.appearance_panel.warning_label.text()
    rounded_fixes = window.appearance_panel.fix_label.text()
    window.appearance_panel.shape_combo.setCurrentIndex(0)  # back to square

    # Show the three-level risk summary and concrete fixes after a HIGH risk choice.
    window.appearance_panel.filter_combo.setCurrentIndex(
        window.appearance_panel.filter_combo.findData("invert"))
    app.processEvents()
    scrollbar = window.appearance_scroll.verticalScrollBar()
    scrollbar.setValue(scrollbar.maximum())
    app.processEvents()
    screenshots["appearance_risk_fixes"] = _save_widget(window, "e04_appearance_risk_fixes.png")
    high_risk_summary = window.appearance_panel.summary.text()
    high_risk_fixes = window.appearance_panel.fix_label.text()
    scrollbar.setValue(0)
    window.appearance_panel.filter_combo.setCurrentIndex(
        window.appearance_panel.filter_combo.findData("none"))
    app.processEvents()

    # Export every preset and decode each PNG with the independent reader.
    presets = {}
    for key in ("standard", "high_contrast", "colorblind_safe", "low_glare", "print_safe"):
        options = preset_options(key)
        path = OUT / f"e04_preset_{key}.png"
        figure = render_appearance(result.matrix, options)
        figure.savefig(path, dpi=150)
        figure.clear()
        decoded = read_qr_image(path)
        ok, warnings = assess_scannability(options)
        presets[key] = {
            "png": str(path.relative_to(ROOT)).replace("\\", "/"),
            "options": {
                "dark_color": options.dark_color,
                "light_color": options.light_color,
                "module_shape": options.module_shape,
                "quiet_zone_modules": options.quiet_zone_modules,
                "module_pixels": options.module_pixels,
                "frame": options.frame,
            },
            "contrast_ratio": round(contrast_ratio(options.dark_color, options.light_color), 2),
            "summary": appearance_summary(options),
            "risk_level": assess_risk(options).level.value,
            "risk_fixes": [f.fix for f in assess_risk(options).findings],
            "scannability_assessment_pass": ok,
            "warnings": list(warnings),
            "zxing_decoded_text": decoded.text,
            "zxing_decode_ok": decoded.ok and decoded.text == "known",
        }

    # E04: custom local background picture behind the same immutable matrix.
    background_path = OUT / "background_christmas_tree.png"
    tree = Image.new("RGB", (420, 420), "#EAF4FB")
    draw = ImageDraw.Draw(tree)
    draw.polygon([(210, 40), (115, 220), (305, 220)], fill="#2E7D4F")
    draw.polygon([(210, 115), (95, 315), (325, 315)], fill="#2E7D4F")
    draw.rectangle((195, 315, 225, 355), fill="#6B4423")
    for x, y, colour in ((170, 190, "#E53935"), (250, 240, "#FDD835"),
                         (205, 285, "#E53935"), (145, 280, "#FDD835")):
        draw.ellipse((x - 9, y - 9, x + 9, y + 9), fill=colour)
    tree.save(background_path)
    window.appearance_panel._customise(background_image=str(background_path))
    app.processEvents()
    screenshots["appearance_background"] = _save_widget(window, "e04_background_tree.png")
    background_options = window.appearance_panel.options
    background_report = assess_risk(background_options)
    background_png = OUT / "e04_background_tree_qr.png"
    background_figure = render_appearance(result.matrix, background_options)
    background_figure.savefig(background_png, dpi=150,
                              facecolor=background_figure.get_facecolor())
    background_figure.clear()
    background_validation = validate_styled_png(background_png, "known")
    background_evidence = {
        "background_png": str(background_path.relative_to(ROOT)).replace("\\", "/"),
        "exported_png": str(background_png.relative_to(ROOT)).replace("\\", "/"),
        "risk_level": background_report.level.value,
        "risk_problems": list(background_report.problems),
        "risk_fixes": [f.fix for f in background_report.findings],
        "zxing_decoded_text": background_validation.decoded_text,
        "zxing_decode_ok": background_validation.passed,
        "matrix_sha256": _matrix_digest(result.matrix),
    }
    # E04: background picture plus the rounded gold frame option.
    window.appearance_panel.frame_check.setChecked(True)
    app.processEvents()
    screenshots["appearance_background_frame"] = _save_widget(window, "e04_background_frame.png")
    frame_options = window.appearance_panel.options
    frame_png = OUT / "e04_background_frame_qr.png"
    frame_figure = render_appearance(result.matrix, frame_options)
    frame_figure.savefig(frame_png, dpi=150, facecolor=frame_figure.get_facecolor())
    frame_figure.clear()
    frame_validation = validate_styled_png(frame_png, "known")
    background_evidence["with_frame"] = {
        "exported_png": str(frame_png.relative_to(ROOT)).replace("\\", "/"),
        "risk_level": assess_risk(frame_options).level.value,
        "zxing_decoded_text": frame_validation.decoded_text,
        "zxing_decode_ok": frame_validation.passed,
    }
    # E04: custom uploaded border picture around the solid quiet zone.
    window.appearance_panel._customise(background_image=None, frame=True,
                                       frame_image=str(background_path))
    app.processEvents()
    screenshots["appearance_border_image"] = _save_widget(window, "e04_border_image.png")
    border_options = window.appearance_panel.options
    border_png = OUT / "e04_border_image_qr.png"
    border_figure = render_appearance(result.matrix, border_options)
    border_figure.savefig(border_png, dpi=150, facecolor=border_figure.get_facecolor())
    border_figure.clear()
    border_validation = validate_styled_png(border_png, "known")
    background_evidence["custom_border"] = {
        "border_png": str(background_path.relative_to(ROOT)).replace("\\", "/"),
        "exported_png": str(border_png.relative_to(ROOT)).replace("\\", "/"),
        "risk_level": assess_risk(border_options).level.value,
        "zxing_decoded_text": border_validation.decoded_text,
        "zxing_decode_ok": border_validation.passed,
    }
    (OUT / "e04_background_tree_decode.json").write_text(
        json.dumps(background_evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    window.appearance_panel.frame_check.setChecked(False)
    app.processEvents()

    matrix_hash = _matrix_digest(result.matrix)
    report = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": _git_head(),
        "branch": subprocess.check_output(
            ["git", "branch", "--show-current"], cwd=ROOT, text=True
        ).strip(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "matplotlib": mpl_version,
        "input_text": "known",
        "step_view_count": len(views),
        "matrix_sha256": matrix_hash,
        "matrix_writeable": bool(result.matrix.flags.writeable),
        "screenshots": screenshots,
        "e03_export": {
            "png": "evidence/integration/e03_final_step_matrix.png",
            "zxing_decoded_text": e03_decode.text,
            "zxing_decode_ok": e03_decode.ok and e03_decode.text == "known",
        },
        "e03_step_card_example": "evidence/integration/e03_step_01_card.png",
        "e03_exportable_steps": 25,
        "e04_rounded_warning": rounded_warning,
        "e04_rounded_fixes": rounded_fixes,
        "e04_high_risk_summary": high_risk_summary,
        "e04_high_risk_fixes": high_risk_fixes,
        "e04_presets": presets,
        "e04_background": background_evidence,
        "all_presets_decode_ok": all(p["zxing_decode_ok"] for p in presets.values()),
    }
    report_path = OUT / "e03_e04_verification.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    window.close()
    app.processEvents()
    print(f"Wrote {report_path.relative_to(ROOT)}")
    print(f"Steps: {len(views)} | all presets decode: {report['all_presets_decode_ok']} "
          f"| background decode: {background_validation.passed}")
    return 0 if (report["all_presets_decode_ok"] and report["e03_export"]["zxing_decode_ok"]
                 and background_validation.passed and frame_validation.passed
                 and border_validation.passed) else 1


if __name__ == "__main__":
    raise SystemExit(main())
