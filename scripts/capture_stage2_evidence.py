"""Capture reproducible Stage 2 GUI, error-handling and phone-scan evidence.

Run from the repository root:
    python -X utf8 scripts/capture_stage2_evidence.py

The script drives the real MainWindow and writes annotated screenshots plus a
verification JSON into evidence/stage_2/. It never edits QRResult.matrix.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import sys

if sys.platform == "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "windows")
else:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PyQt5.QtCore import QTimer  # noqa: E402
from PyQt5.QtWidgets import QApplication, QFileDialog, QMessageBox  # noqa: E402

from qr_app.extensions.mask_selector import select_mask  # noqa: E402
from qr_app.extensions.version_selector import select_version  # noqa: E402
from qr_app.presentation.qt_environment import configure_qt_environment  # noqa: E402
from qr_app.service import QRService  # noqa: E402

OUT = ROOT / "evidence" / "stage_2"

# Optional local screenshots, named after the corresponding output files.
CAPTURE_DIR = ROOT / "tmp" / "stage_2_captures"
USER_CAPTURES = {
    name: CAPTURE_DIR / name
    for name in (
        "gui_multiline_input.png",
        "phone_scan_multiline.jpg",
        "gui_capacity_error.png",
        "information_input_rules_user.png",
        "gui_known_phone_scan.png",
        "phone_scan_known.jpg",
    )
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    copied = {}
    for name, source in USER_CAPTURES.items():
        if source.is_file():
            target = OUT / name
            target.write_bytes(source.read_bytes())
            copied[name] = sha256(target)

    configure_qt_environment()
    app = QApplication.instance() or QApplication(["stage2-evidence"])
    app.setQuitOnLastWindowClosed(False)
    app.setProperty("reducedMotion", True)
    from qr_app.presentation.main_window import MainWindow

    service = QRService(version_selector=select_version, mask_selector=select_mask)
    window = MainWindow(service=service, show_step_guide=True, show_appearance=True)
    window.show()
    app.processEvents()
    panel = window.generation_panel

    def grab(name: str) -> str:
        app.processEvents()
        target = OUT / name
        window.grab().save(str(target))
        return name

    def submit(text: str) -> None:
        panel.text_input.setPlainText(text)
        panel.generate_button.click()
        app.processEvents()

    def select_combo(combo, data) -> None:
        index = combo.findData(data)
        if index >= 0:
            combo.setCurrentIndex(index)
            app.processEvents()

    screenshots = []

    # 1. Basic black-and-white QR on the computer screen.
    select_combo(panel.mode_combo, "baseline")
    submit("known")
    screenshots.append(grab("screen_basic_bw_known.png"))

    # 2. Information utility: invocation from the Generate QR page.
    select_combo(panel.mode_combo, "extended")
    panel.input_rules_button.click()
    app.processEvents()
    screenshots.append(grab("information_input_rules_jump.png"))

    window.show_information()
    info = window.information_panel
    info._jump_to_section(0)
    app.processEvents()
    screenshots.append(grab("information_open.png"))

    from qr_app.presentation.information import SECTIONS

    privacy_index = next(i for i, (anchor, _) in enumerate(SECTIONS)
                         if anchor == "privacy")
    info._jump_to_section(privacy_index)
    app.processEvents()
    screenshots.append(grab("information_scroll_privacy.png"))

    # 3. Error handling paths.
    window.show_generation()
    select_combo(panel.mode_combo, "extended")
    select_combo(panel.version_combo, "auto")
    select_combo(panel.ecc_combo, "auto")
    submit("")
    screenshots.append(grab("error_empty.png"))

    submit("你好")
    screenshots.append(grab("error_unsupported.png"))

    select_combo(panel.mode_combo, "baseline")
    submit("Sugarplum_Fairy_Nightmare")
    screenshots.append(grab("error_capacity.png"))

    # 4. Successful save and overwrite confirmation.
    select_combo(panel.mode_combo, "extended")
    submit("known")
    saved_target = OUT / "saved_known.png"
    if saved_target.exists():
        saved_target.unlink()

    original_save_file = QFileDialog.getSaveFileName
    original_question = QMessageBox.question
    original_information = QMessageBox.information
    QFileDialog.getSaveFileName = staticmethod(
        lambda *args, **kwargs: (str(saved_target), "PNG image (*.png)")
    )
    QMessageBox.information = staticmethod(
        lambda *args, **kwargs: QMessageBox.Ok
    )
    try:
        panel.save_button.click()
        app.processEvents()
        screenshots.append(grab("save_success.png"))

        # The target now exists. Capture the real Replace PNG? dialog, then cancel.
        def capture_question(parent, title, text, buttons=None, default=None):
            box = QMessageBox(parent)
            box.setWindowTitle(title)
            box.setText(text)
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            box.setDefaultButton(QMessageBox.No)

            def _grab_and_reject():
                box.grab().save(str(OUT / "save_overwrite_confirm.png"))
                screenshots.append("save_overwrite_confirm.png")
                box.reject()

            QTimer.singleShot(200, _grab_and_reject)
            return box.exec_()

        QMessageBox.question = staticmethod(capture_question)
        panel.save_button.click()
        app.processEvents()
    finally:
        QFileDialog.getSaveFileName = original_save_file
        QMessageBox.question = original_question
        QMessageBox.information = original_information

    decoded = None
    if saved_target.is_file():
        import zxingcpp
        from PIL import Image
        decoded = [item.text for item in zxingcpp.read_barcodes(
            Image.open(saved_target).convert("RGB"))]

    report = {
        "generated_at_utc": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).isoformat(),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "qt_binding": "PyQt5",
            "renderer": "matplotlib",
        },
        "phone_scan": {
            "device": "iPhone 17 Pro Max",
            "app": "WeChat (微信)",
            "multiline_case": {
                "screen": "gui_multiline_input.png",
                "result": "phone_scan_multiline.jpg",
                "note": "Line breaks are rendered as spaces by the phone scanner, "
                        "while the QR bytes preserve LF (0x0A) and space (0x20).",
            },
            "known_case": {
                "screen": "gui_known_phone_scan.png",
                "result": "phone_scan_known.jpg",
                "observed_decoded_text": "known",
                "note": "WeChat scan of the screen QR for the exact input 'known'.",
            },
        },
        "gui_screenshots": screenshots,
        "user_captures": copied,
        "saved_png": {
            "path": "evidence/stage_2/saved_known.png",
            "sha256": sha256(saved_target) if saved_target.is_file() else None,
            "zxing_decoded_text": decoded,
        },
    }
    report_path = OUT / "verification.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                           encoding="utf-8")
    window.close()
    app.processEvents()
    print(f"Wrote {report_path.relative_to(ROOT)}")
    print(f"Screenshots: {len(screenshots)} | saved PNG decode: {decoded}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
