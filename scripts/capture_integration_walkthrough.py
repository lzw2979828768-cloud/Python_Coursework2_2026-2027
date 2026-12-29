"""Capture one continuous E01-E06 walkthrough on the final merged application.

Run from the repository root:
    python -X utf8 scripts/capture_integration_walkthrough.py

The script drives the real MainWindow assembled by qr_app/presentation/gui.py
with a single QRService and a single GenerationLog. Every screenshot comes from
the same session, the same input text and the same underlying QRResult.matrix,
so the images document the data flow across all four members' extensions.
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

# On Windows the native Qt platform renders font glyphs in QWidget.grab().
if sys.platform == "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "windows")
else:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")

from PIL import Image, ImageDraw
from PyQt5.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from qr_app.extensions.appearance import assess_risk, render_appearance  # noqa: E402
from qr_app.extensions.mask_selector import select_mask  # noqa: E402
from qr_app.extensions.validation import validate_styled_png  # noqa: E402
from qr_app.extensions.version_selector import select_version  # noqa: E402
from qr_app.presentation.main_window import MainWindow  # noqa: E402
from qr_app.service import QRService  # noqa: E402
from qr_app.usage_log import GenerationLog  # noqa: E402

OUT = ROOT / "evidence" / "integration" / "walkthrough"
OUT.mkdir(parents=True, exist_ok=True)
TEXT = "Merry Christmas"


def _digest(matrix) -> str:
    return hashlib.sha256(matrix.tobytes()).hexdigest()


def _rel(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def _shot(window, name: str) -> str:
    path = OUT / name
    if not window.grab().save(str(path), "PNG"):
        raise RuntimeError(f"Could not save {path}")
    return _rel(path)


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _paint() -> None:
    QApplication.processEvents()


def _select(combo, value) -> None:
    index = combo.findData(value)
    if index < 0:
        raise RuntimeError(f"Option {value!r} not found in {combo.accessibleName()}")
    combo.setCurrentIndex(index)
    # The customer-facing placeholder clears on user activation. Programmatic
    # selection in this capture script must clear it too so screenshots show
    # the real selected option.
    if hasattr(combo, "_clear_placeholder"):
        combo._clear_placeholder()
    _paint()


def _nav(window, label: str) -> None:
    for button in window.sidebar.buttons:
        if button.accessibleName() == label:
            button.click()
            _paint()
            return
    raise RuntimeError(f"Missing navigation page: {label}")


def _make_tree_asset(path: Path) -> None:
    tree = Image.new("RGB", (420, 420), "#EAF4FB")
    draw = ImageDraw.Draw(tree)
    draw.polygon([(210, 40), (115, 220), (305, 220)], fill="#2E7D4F")
    draw.polygon([(210, 115), (95, 315), (325, 315)], fill="#2E7D4F")
    draw.rectangle((195, 315, 225, 355), fill="#6B4423")
    for x, y, colour in ((170, 190, "#E53935"), (250, 240, "#FDD835"),
                         (205, 285, "#E53935"), (145, 280, "#FDD835")):
        draw.ellipse((x - 9, y - 9, x + 9, y + 9), fill=colour)
    tree.save(path)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setProperty("reducedMotion", True)

    log = GenerationLog()
    service = QRService(version_selector=select_version, mask_selector=select_mask,
                        usage_logger=log)
    window = MainWindow(service=service, usage_log=log,
                        show_step_guide=True, show_appearance=True)
    window.resize(1360, 860)
    window.show()
    _paint()

    shots = {}
    gen = window.generation_panel
    steps = window.step_panel
    appear = window.appearance_panel
    mask = window.mask_panel
    read = window.read_panel

    # 1. Entry point: the final merged application before any submission.
    _nav(window, "Generate QR")
    shots["01_launch"] = _shot(window, "01_launch_generate.png")

    # 2. E01: automatic version and ECC selection for a 15-byte input.
    gen.text_input.setPlainText(TEXT)
    _paint()
    _select(gen.mode_combo, "extended")
    _select(gen.version_combo, "auto")
    _select(gen.ecc_combo, "auto")
    _select(gen.mask_combo, "auto")
    gen.generate_button.click()
    _paint()
    e01_plan = f"{gen.last_result.plan.version} / {gen.last_result.plan.ecc_level.value}"
    shots["02_e01_auto"] = _shot(window, "02_e01_version_ecc.png")

    # 3. E01 capacity boundary: the same 15 bytes cannot fit in Version 2 / H.
    _select(gen.version_combo, 2)
    _select(gen.ecc_combo, "H")
    gen.generate_button.click()
    _paint()
    capacity_error = gen.status_label.text()
    shots["03_e01_capacity"] = _shot(window, "03_e01_capacity_reject.png")

    # Restore automatic selection and regenerate: this QRResult feeds E02-E06.
    _select(gen.version_combo, "auto")
    _select(gen.ecc_combo, "auto")
    gen.generate_button.click()
    _paint()
    result = gen.last_result
    if result is None or not result.generation_success:
        raise RuntimeError("The continuous walkthrough generation failed")
    matrix_hash = _digest(result.matrix)
    matrix_writeable = bool(result.matrix.flags.writeable)

    # 4. E02: eight-mask penalty scoring on the same plan and matrix.
    _nav(window, "Mask Analysis")
    shots["04_e02_masks"] = _shot(window, "04_e02_mask_analysis.png")
    mask_count = len(mask.cards)
    mask_summary = mask.summary.text()
    best_mask = result.mask_id

    # 5. E03: 25 real trace steps from this exact generation.
    _nav(window, "Step Guide")
    steps.last_button.click()
    _paint()
    step_count = len(steps.views)
    shots["05_e03_steps"] = _shot(window, "05_e03_step_guide.png")

    # 6. E04: preset explanation and accessible preview.
    _nav(window, "Appearance")
    _select(appear.preset_combo, "colorblind_safe")
    preset_summary = appear.summary.text()
    preset_risk = assess_risk(appear.options).level.value
    shots["06_e04_preset"] = _shot(window, "06_e04_preset.png")

    # 7. E04: custom background + frame with a concrete MEDIUM risk warning.
    background = OUT / "background_christmas_tree.png"
    _make_tree_asset(background)
    appear._customise(background_image=str(background))
    appear.frame_check.setChecked(True)
    _paint()
    styled_options = appear.options
    styled_risk = assess_risk(styled_options).level.value
    styled_fixes = [finding.fix for finding in assess_risk(styled_options).findings]
    shots["07_e04_warning"] = _shot(window, "07_e04_background_warning.png")

    # 8. E04 exported PNG, verified by an independent decoder.
    styled_png = OUT / "08_e04_styled_export.png"
    figure = render_appearance(result.matrix, styled_options)
    figure.savefig(styled_png, dpi=150, facecolor=figure.get_facecolor())
    figure.clear()
    styled_validation = validate_styled_png(styled_png, TEXT)
    shots["08_e04_export"] = _rel(styled_png)

    # 9. E06: Read QR decodes the PNG produced by E04 in the same session.
    _nav(window, "Read QR")
    read.load_image(styled_png)
    _paint()
    read_decoded = read.last_result.text if read.last_result is not None else None
    shots["09_e06_read"] = _shot(window, "09_e06_read_qr.png")

    # 10. E05: the local log records every attempt made in this continuous run.
    _nav(window, "Statistics")
    _paint()
    log_rows = log.load()
    shots["10_e05_stats"] = _shot(window, "10_e05_statistics.png")

    # 11. Information: input rules and local data handling.
    _nav(window, "Information")
    shots["11_information"] = _shot(window, "11_information.png")

    report = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": _git_head(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "input_text": TEXT,
        "matrix_sha256": matrix_hash,
        "matrix_writeable": matrix_writeable,
        "e01": {"automatic_plan": e01_plan, "capacity_error": capacity_error},
        "e02": {"mask_candidates": mask_count, "summary": mask_summary,
                "selected_mask": best_mask},
        "e03": {"step_view_count": step_count, "trace_steps": len(result.trace_steps)},
        "e04": {
            "preset": "colorblind_safe",
            "preset_summary": preset_summary,
            "preset_risk": preset_risk,
            "styled_risk": styled_risk,
            "styled_fixes": styled_fixes,
            "export": shots["08_e04_export"],
            "zxing_decoded_text": styled_validation.decoded_text,
            "zxing_decode_ok": styled_validation.passed,
        },
        "e06": {"decoded_text": read_decoded},
        "e05": {"logged_attempts": len(log_rows)},
        "screenshots": shots,
    }
    (OUT / "walkthrough_verification.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    window.close()
    _paint()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
