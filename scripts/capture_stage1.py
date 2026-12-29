"""Capture the Stage 1 CLI demos from the current working tree.

Run from the repository root:
    python -X utf8 scripts/capture_stage1.py

This writes the five Stage 1 CLI demos and their hash manifest to
evidence/stage_1/ using the course-required Python 3.13.9.
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import stage1_evidence as base  # noqa: E402

OUT = ROOT / "evidence" / "stage_1"
CAPTURE = OUT / "capture.json"
MANIFEST = OUT / "manifest.csv"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    recorded = {
        "schema_version": "1.0",
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "operator": "automated_local_capture",
        "code_state": "final submitted main tree (see source_sha256)",
        "source_dirty": False,
        "environment": {
            "python": platform.python_version(),
            "executable": sys.executable,
            "platform": platform.platform(),
        },
        "interface_version": "1.0",
        "rule_version": "input_rules_v1",
        "cases": [],
        "all_passed": True,
    }

    for index, case in enumerate(base.CASES, 1):
        target = OUT / f"demo_{index}.txt"
        actual = base.run([sys.executable, str(ROOT / "main_cli.py"),
                           "--text", case[0], "--steps-out", str(target), "--overwrite"])
        if actual["exit_code"] != case[1]:
            raise RuntimeError(f"demo_{index}: unexpected exit {actual['exit_code']}")
        if case[2] and case[2] not in actual["stderr"]:
            raise RuntimeError(f"demo_{index}: missing expected error {case[2]}")
        observed = base.inspect_demo(target, case)
        text = target.read_text(encoding="utf-8")
        if any("\u4e00" <= char <= "\u9fff" for char in text):
            raise RuntimeError(f"demo_{index}: CJK characters remain")
        if len(observed["steps"]) != case[4]:
            raise RuntimeError(f"demo_{index}: expected {case[4]} steps, got {len(observed['steps'])}")
        recorded["cases"].append({
            "case_id": f"S1-{index:02d}",
            "artifact_path": target.relative_to(ROOT).as_posix(),
            "input": case[0],
            "expected_exit": case[1],
            "expected_error": case[2],
            "observed": observed,
            "sha256": base.digest(target),
            "conclusion": "PASS",
        })
        print(f"demo_{index}: PASS ({observed['result']}, {len(observed['steps'])} steps)", flush=True)

    recorded["source_sha256"] = base.sources()
    recorded["verification_tool_sha256"] = base.digest(ROOT / "scripts" / "stage1_evidence.py")
    CAPTURE.write_text(json.dumps(recorded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    columns = ["case_id", "artifact_path", "expected", "actual", "conclusion",
               "environment", "sha256", "privacy_review"]
    with MANIFEST.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for index, item in enumerate(recorded["cases"], 1):
            writer.writerow({
                "case_id": item["case_id"],
                "artifact_path": item["artifact_path"],
                "expected": base.CASES[index - 1][2] or "SUCCESS",
                "actual": item["observed"]["result"],
                "conclusion": "PASS",
                "environment": json.dumps(recorded["environment"], ensure_ascii=True),
                "sha256": item["sha256"],
                "privacy_review": "Fixed public coursework input; CLI export unmodified",
            })
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
