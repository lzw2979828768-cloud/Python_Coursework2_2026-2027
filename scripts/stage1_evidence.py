"""Verify the Stage 1 CLI demos against recorded hashes and real traces.

Run from the repository root:
    python -X utf8 scripts/stage1_evidence.py

This checks the five exact coursework inputs, the 25 annotated trace steps,
partial traces for the two failing inputs, the 15-bit format string, the
reference V1/L matrix, and the SHA-256 hashes of every demo and source file.
Capture is performed separately by scripts/capture_stage1.py.
"""

import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "evidence/stage_1"
MANIFEST = STAGE / "manifest.csv"
CAPTURE = STAGE / "capture.json"
CASES = (
    ("known", 0, None, 5, 25),
    ("We've succeeded!", 0, None, 16, 25),
    ("~¡256_-_aA&ñ", 0, None, 12, 25),
    ("From α to ɷ...", 1, "UNSUPPORTED_CHARACTER", None, 0),
    ("Sugarplum_Fairy_Nightmare", 1, "CAPACITY_EXCEEDED", 25, 1),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    paths = ([ROOT / "main_cli.py", ROOT / "requirements.txt"]
             + sorted((ROOT / "qr_app").rglob("*.py"))
             + sorted((ROOT / "qr_app/resources").glob("*.json"))
             + sorted((ROOT / "tests").rglob("*.py"))
             + sorted((ROOT / "tests/fixtures").glob("*.json")))
    return {path.relative_to(ROOT).as_posix(): digest(path) for path in paths}


def run(args, data=None):
    result = subprocess.run(args, input=data, cwd=ROOT, capture_output=True, timeout=120)
    return {"command": args, "exit_code": result.returncode,
            "stdout": result.stdout.decode("utf-8"), "stderr": result.stderr.decode("utf-8")}


def field(text, label):
    values = [line[len(label) + 2:] for line in text.splitlines() if line.startswith(label + ": ")]
    require(len(values) == 1, "Missing or duplicate field: " + label)
    return values[0]


def inspect_demo(path, case, reference=None):
    text, expected_exit, error, length, steps = case
    raw = path.read_bytes()
    report = raw.decode("utf-8")
    require(raw.endswith(b"\n") and b"\r" not in raw, "Report must use UTF-8/LF")
    require(not any("\u4e00" <= char <= "\u9fff" for char in report), "Report must not contain CJK characters")
    require(";" not in report, "Report must not contain semicolons")
    require(json.loads(field(report, "Input (JSON)")) == text, "Input was changed")
    require(field(report, "Source") == "cli" and field(report, "Mode") == "baseline", "Wrong mode")
    require(json.loads(field(report, "Requested settings")) == {
        "version": 1, "ecc_level": "L", "mask_id": 0, "options": {}, "capture_steps": True},
        "Unexpected request settings")
    require(field(report, "Generation") == ("SUCCESS" if expected_exit == 0 else "FAILED"), "Wrong result")
    require(json.loads(field(report, "Byte length")) == length, "Wrong byte count")
    require(int(field(report, "Captured steps")) == steps, "Wrong step count")
    recorded = re.findall(r"^\[(\d+)\] ([^\n]+)$", report, re.MULTILINE)
    require([int(number) for number, _ in recorded] == list(range(1, steps + 1)), "Step order/count mismatch")
    require(len({name for _, name in recorded}) == steps, "Duplicate steps")
    request_id = field(report, "Request ID")
    UUID(request_id)
    timestamp = field(report, "Timestamp")
    require(datetime.fromisoformat(timestamp).utcoffset() is not None, "Missing timezone")
    if error:
        require(field(report, "Error code") == error, "Wrong error code")
        for label in ("Actual plan", "Actual mask", "Final matrix"):
            require(field(report, label) == "null", "Invented failure result")
        require([name for _, name in recorded] == (["input.iso_8859_1"] if steps else []), "Invented failure steps")
        rows = None
    else:
        plan = json.loads(field(report, "Actual plan"))
        require((plan["version"], plan["ecc_level"], plan["data_codewords"],
                 plan["ecc_codewords_per_block"], plan["total_codewords"]) == (1, "L", 19, 7, 26), "Wrong plan")
        require(field(report, "Actual mask") == "0", "Wrong mask")
        require("Bits (15): 111011111000100\n" in report, "Wrong format bits")
        marker = "Mask pattern 0 (21x21, 1 = flip where the module is not reserved):\n"
        require(marker in report, "Missing Mask 0 pattern grid")
        grid = report.split(marker, 1)[1].splitlines()[:21]
        expected = [" ".join(str(int((r + c) % 2 == 0)) for c in range(21)) for r in range(21)]
        require(grid == expected, "Wrong Mask 0 pattern grid")
        require(recorded[-1][1] == "mask0.final_matrix", "Missing final snapshot")
        header = "Final matrix: dtype=uint8, shape=(21, 21), 0=white, 1=black, no quiet zone\n"
        require(header in report, "Missing final matrix header")
        rows = report.split(header, 1)[1].splitlines()[:21]
        require(len(rows) == 21 and all(re.fullmatch(r"[01]( [01]){20}", row) for row in rows), "Invalid final matrix")
        if text == "known":
            if reference is None:
                reference = json.loads((ROOT / "tests/fixtures/format_mask0_reference_vectors.json").read_text(encoding="utf-8"))
            vector = next(item for item in reference["known_mask0_matrices"]
                          if (item["version"], item["ecc_level"]) == (1, "L"))
            require([row.replace(" ", "") for row in rows] == vector["final_matrix_rows"], "Reference matrix mismatch")
    return {"request_id": request_id, "timestamp": timestamp, "steps": [name for _, name in recorded],
            "result": error or "SUCCESS", "byte_length": length, "final_matrix_rows": rows}


def verify():
    record = json.loads(CAPTURE.read_text(encoding="utf-8"))
    require(record["environment"]["python"] == "3.13.9", "Capture must use Python 3.13.9")
    require(record["all_passed"], "Capture did not pass")
    require(len(record["cases"]) == 5, "Missing capture cases")
    with MANIFEST.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    expected_paths = {f"evidence/stage_1/demo_{index}.txt" for index in range(1, 6)}
    require(len(rows) == 5, "Expected five demo records")
    require({row["artifact_path"] for row in rows} == expected_paths, "Wrong artifact paths")
    for index, case in enumerate(CASES, 1):
        path = STAGE / f"demo_{index}.txt"
        item = record["cases"][index - 1]
        require(item["artifact_path"] == path.relative_to(ROOT).as_posix(), "Wrong artifact path in capture")
        require(digest(path) == item["sha256"], "Demo hash mismatch: " + path.name)
        observed = inspect_demo(path, case)
        require(observed == item["observed"], "Capture/report mismatch: " + path.name)
        require(item["conclusion"] == "PASS" and item["expected_exit"] == case[1], "Capture conclusion mismatch")
        row = next(row for row in rows if row["case_id"] == f"S1-{index:02d}")
        require(row["sha256"] == item["sha256"] and row["actual"] == observed["result"]
                and row["conclusion"] == "PASS", "Manifest mismatch: " + path.name)
    checked_sources = sources()
    require(checked_sources == record["source_sha256"],
            "Current sources differ from the captured source hashes; recapture with scripts/capture_stage1.py")
    require(digest(Path(__file__)) == record["verification_tool_sha256"],
            "Verification tool changed; recapture with scripts/capture_stage1.py")
    print(f"PASS: 5 CLI demos, 5 artifact hashes, real partial traces, 15-bit format string, "
          f"reference V1/L matrix, {len(checked_sources)} current source hashes; "
          f"Python {record['environment']['python']}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(verify())
    except (OSError, ValueError, KeyError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1)
