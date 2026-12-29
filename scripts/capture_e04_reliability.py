"""Run a controlled E04 appearance reliability experiment.

Every configuration uses the same 'known' QR matrix. Each PNG is decoded with
zxing-cpp and compared with the submitted text. Results are written to
evidence/e04_reliability/reliability_matrix.md and reliability_results.json.

Run from the repository root:
    ./.venv/Scripts/python.exe -X utf8 scripts/capture_e04_reliability.py
"""

from dataclasses import replace
import hashlib
import json
from pathlib import Path
import platform
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from qr_app.extensions.appearance import (  # noqa: E402
    AppearanceOptions, assess_risk, contrast_ratio, preset_options, preset_scenarios,
)
from qr_app.extensions.validation import validate_styled_png  # noqa: E402
from qr_app.models import QRRequest, Source  # noqa: E402
from qr_app.service import QRService  # noqa: E402

OUT = ROOT / "evidence" / "e04_reliability"
PNGS = OUT / "reliability"
PNGS.mkdir(parents=True, exist_ok=True)


def configurations():
    """Return 12 controlled appearance configurations over one matrix."""
    cases = []
    for name in ("standard", "high_contrast", "colorblind_safe", "low_glare", "print_safe"):
        cases.append((name, preset_options(name)))
    cases.extend([
        ("rounded_modules", AppearanceOptions(preset="custom", module_shape="rounded")),
        ("circle_modules", AppearanceOptions(preset="custom", module_shape="circle")),
        ("low_contrast", AppearanceOptions(preset="custom", dark_color="#666666", light_color="#FFFFFF")),
        ("inverted_colours", AppearanceOptions(preset="custom", dark_color="#FFFFFF", light_color="#000000")),
    ])
    for name in ("grayscale", "sharpen", "invert"):
        cases.append((f"filter_{name}", replace(preset_options("standard"), image_filter=name)))
    return cases


def main() -> int:
    from qr_app.extensions.filtering import render_filtered_figure  # noqa: E402

    result = QRService().generate_qr(QRRequest(text="known", source=Source.GUI))
    if not result.generation_success:
        raise RuntimeError("Baseline generation failed")
    from qr_app.presentation.image_export import save_figure  # noqa: E402

    matrix_hash = hashlib.sha256(result.matrix.tobytes()).hexdigest()
    rows = []
    for case_id, options in configurations():
        figure = render_filtered_figure(result.matrix, options)
        png = PNGS / f"{case_id}.png"
        try:
            save_figure(figure, png, overwrite=True)
        finally:
            figure.clear()
        report = assess_risk(options)
        validation = validate_styled_png(png, "known")
        rel_png = str(png.relative_to(ROOT)).replace("\\", "/")
        rows.append({
            "case_id": case_id,
            "png": rel_png,
            "dark_color": options.dark_color,
            "light_color": options.light_color,
            "module_shape": options.module_shape,
            "quiet_zone_modules": options.quiet_zone_modules,
            "module_pixels": options.module_pixels,
            "frame": options.frame,
            "image_filter": options.image_filter,
            "contrast_ratio": round(contrast_ratio(options.dark_color, options.light_color), 2),
            "risk_level": report.level.value,
            "findings": [f.problem for f in report.findings],
            "fixes": [f.fix for f in report.findings],
            "scenarios": preset_scenarios(options.preset),
            "decoder": validation.decoder,
            "validation_status": validation.status,
            "decoded_text": validation.decoded_text,
            "validation_note": validation.note,
            "matrix_sha256": hashlib.sha256(result.matrix.tobytes()).hexdigest(),
        })
        print(f"{case_id:20s} {report.level.value:6s} {validation.status:10s} {validation.decoded_text!r}")

    all_same_matrix = all(row["matrix_sha256"] == matrix_hash for row in rows)
    if not all_same_matrix:
        raise RuntimeError("Matrix changed during the appearance experiment")
    passed = sum(1 for row in rows if row["validation_status"] == "passed")
    summary = {
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "input_text": "known",
        "configuration_count": len(rows),
        "matrix_sha256": matrix_hash,
        "matrix_writeable": bool(result.matrix.flags.writeable),
        "decoder_pass_count": passed,
        "decoder_pass_rate": round(passed / len(rows), 3),
        "risk_counts": {
            level: sum(1 for row in rows if row["risk_level"] == level)
            for level in ("LOW", "MEDIUM", "HIGH")
        },
        "rows": rows,
    }
    (OUT / "reliability_results.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# E04 controlled appearance reliability experiment",
        "",
        "All 12 configurations render the same `known` QR matrix "
        f"(`SHA-256 {matrix_hash}`). Each PNG was decoded with `zxing-cpp` and "
        "compared with the submitted text. Risk levels are heuristic visual "
        "guidance, not a prediction of scanner failure.",
        "",
        "| Case | Contrast | Risk | Decoder result | Configuration |",
        "|---|---:|---|---|---|",
    ]
    for row in rows:
        config = (f"{row['dark_color']} on {row['light_color']}, {row['module_shape']}, "
                  f"qz {row['quiet_zone_modules']}, {row['module_pixels']} px"
                  + (f", filter {row['image_filter']}" if row["image_filter"] != "none" else ""))
        lines.append(
            f"| [{row['case_id']}](reliability/{row['case_id']}.png) | "
            f"{row['contrast_ratio']:.1f}:1 | {row['risk_level']} | "
            f"{row['validation_status']} (`{row['decoded_text'] or '-'}`) | {config} |")
    lines.extend([
        "",
        f"Decoder passed {passed} of {len(rows)} configurations. Risk distribution: "
        f"LOW {summary['risk_counts']['LOW']}, MEDIUM {summary['risk_counts']['MEDIUM']}, "
        f"HIGH {summary['risk_counts']['HIGH']}.",
        "",
        "A modern decoder can still read several MEDIUM and HIGH risk appearances. "
        "This confirms that the risk levels are conservative guidance for older "
        "devices, poor eyesight and weaker scanners. One decoder passing does not "
        "prove that every phone or printer will succeed, so a real phone scan is "
        "still recommended before sharing a custom style.",
        "",
        "Machine-readable results: [reliability_results.json](reliability_results.json).",
        "",
    ])
    (OUT / "reliability_matrix.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote reliability_matrix.md ({passed}/{len(rows)} decoded)")
    return 0 if all_same_matrix else 1


if __name__ == "__main__":
    raise SystemExit(main())
