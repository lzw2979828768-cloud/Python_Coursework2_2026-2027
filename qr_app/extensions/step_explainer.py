"""Turn real QRResult trace steps into an English, teachable step sequence.

This module is display-only. It never generates QR data or changes matrices.
"""

from collections.abc import Mapping
from dataclasses import dataclass, is_dataclass, fields
from enum import Enum
import json
from typing import Any

import numpy as np

from ..models import PayloadType, QRResult, TraceStep


PHASES = (
    ("input.", "1 · Input and plan"),
    ("plan.", "1 · Input and plan"),
    ("data.", "2 · Byte-mode encoding"),
    ("ecc.", "3 · Reed-Solomon error correction"),
    ("matrix.", "4 · Matrix and function patterns"),
    ("mask0.", "5 · Mask and format information"),
    ("mask.", "5 · Mask and format information"),
)

STEP_NOTES = {
    "input.iso_8859_1": (
        "Encode the input strictly as ISO-8859-1",
        "The original text is converted to bytes with no trimming or character substitution. "
        "Unsupported Unicode characters fail here with a partial trace.",
    ),
    "plan.selected": (
        "Confirm the encoding plan",
        "The actual version, error correction level, byte capacity and codeword layout are fixed "
        "before data bits are built.",
    ),
    "data.mode_indicator": (
        "Write the Byte-mode indicator",
        "QR Byte mode begins with the four-bit mode indicator 0100.",
    ),
    "data.character_count": (
        "Write the character count",
        "For Versions 1 and 2, Byte mode uses 8 bits to store the number of input bytes.",
    ),
    "data.payload": (
        "Expand each byte into bits",
        "Every ISO-8859-1 byte is written most-significant bit first as eight bits.",
    ),
    "data.terminator": (
        "Append the terminator",
        "Up to four zero bits mark the end of the data bit stream. Fewer bits are used when the "
        "data region is already full.",
    ),
    "data.byte_alignment": (
        "Align to an 8-bit boundary",
        "Zero bits pad the current bit stream to a whole number of codewords.",
    ),
    "data.pad_codewords": (
        "Add alternating pad codewords",
        "The remaining data codewords are filled with 0xEC and 0x11 alternately.",
    ),
    "data.data_codewords": (
        "Complete the data codewords",
        "The byte stream now matches the planned number of data codewords exactly.",
    ),
    "ecc.interleaved_data": (
        "Interleave data codewords",
        "Data blocks are read column by column so burst errors are spread across blocks.",
    ),
    "ecc.interleaved_parity": (
        "Interleave Reed-Solomon parity",
        "Error correction codewords are interleaved using the same column order.",
    ),
    "ecc.final_codewords": (
        "Combine data and correction codewords",
        "Interleaved data comes first and interleaved parity follows, forming the final codeword stream.",
    ),
    "ecc.remainder_bits": (
        "Append Version 2 remainder bits",
        "Version 2 has seven remainder bits after the codeword stream; Version 1 has none.",
    ),
    "ecc.bitstream": (
        "Create the final bit stream",
        "The final bit stream is ready to be placed into the non-reserved modules of the matrix.",
    ),
    "matrix.finder_patterns": (
        "Place finder patterns and separators",
        "Three 7x7 finder patterns and their white separators establish the scanner's orientation.",
    ),
    "matrix.alignment_patterns": (
        "Place alignment patterns",
        "Version 1 has no alignment pattern. Version 2 has one 5x5 alignment pattern at (18, 18).",
    ),
    "matrix.timing_patterns": (
        "Place timing patterns",
        "Alternating modules along row 6 and column 6 help scanners measure module pitch.",
    ),
    "matrix.function_regions": (
        "Add dark module and reserve function areas",
        "The dark module and reserved regions protect function patterns from data placement.",
    ),
    "matrix.reserved_mask": (
        "Mark reserved modules",
        "The boolean mask records every module that later data placement and masking must skip.",
    ),
    "matrix.data_placed": (
        "Place data bits in zig-zag columns",
        "Bits are placed upward and downward in two-module columns, skipping reserved modules.",
    ),
    "mask0.applied": (
        "Apply fixed Mask 0",
        "Only non-reserved modules with (row + col) % 2 == 0 are flipped.",
    ),
    "mask0.format_bits": (
        "Encode format information",
        "The 5-bit level and mask value is protected by BCH bits and XORed with 0x5412.",
    ),
    "mask0.final_matrix": (
        "Write both format copies",
        "The 15-bit format string is written twice so scanners can recover it reliably.",
    ),
    "mask.scores": (
        "Score all eight mask candidates",
        "Each candidate includes its own format information before N1-N4 penalty scoring.",
    ),
    "mask.selected": (
        "Select the mask",
        "Automatic mode uses the lowest total penalty and breaks ties by the smallest mask ID. "
        "Manual mode keeps the chosen mask.",
    ),
    "mask.final_matrix": (
        "Produce the final QR matrix",
        "The selected mask and its format bits are written into the final 0/1 matrix.",
    ),
}


@dataclass(frozen=True)
class StepView:
    """One English teaching slide derived from a real TraceStep."""

    index: int
    step_id: str
    phase: str
    title: str
    explanation: str
    payload_type: str
    payload_text: str
    matrix: np.ndarray | None = None


def _plain(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return {"dtype": str(value.dtype), "shape": list(value.shape), "data": value.tolist()}
    if isinstance(value, bytes):
        return {"length": len(value), "hex": value.hex(" ").upper()}
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {field.name: _plain(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    return value


def phase_for_step(step_id: str) -> str:
    for prefix, phase in PHASES:
        if step_id.startswith(prefix):
            return phase
    return "6 · Additional step"


def notes_for_step(step: TraceStep) -> tuple[str, str]:
    if step.step_id in STEP_NOTES:
        return STEP_NOTES[step.step_id]
    if step.step_id.startswith("ecc.block_"):
        part = "data" if step.step_id.endswith(".data") else "parity"
        return (
            f"Reed-Solomon block {part}",
            "Each block receives its own parity codewords in the selected version and ECC plan.",
        )
    return (
        step.step_id.replace(".", " ").replace("_", " ").title(),
        "This step records an intermediate value produced by the shared QR generation pipeline.",
    )


def format_payload(step: TraceStep) -> str:
    payload = step.payload
    if isinstance(payload, np.ndarray):
        rows = [" ".join("1" if cell else "0" for cell in row) for row in payload]
        return f"shape={payload.shape}, dtype={payload.dtype}\n" + "\n".join(rows)
    if isinstance(payload, bytes):
        return f"{len(payload)} bytes\n{payload.hex(' ').upper()}"
    if step.payload_type == PayloadType.BITS:
        bits = "".join(str(int(bit)) for bit in payload)
        grouped = " ".join(bits[i:i + 8] for i in range(0, len(bits), 8))
        return f"{len(bits)} bits\n{grouped}"
    return json.dumps(_plain(payload), ensure_ascii=True, indent=2, sort_keys=True)


def build_step_views(result: QRResult | None) -> tuple[StepView, ...]:
    """Build display-ready views from actual captured steps, including partial failures."""
    if result is None:
        return ()
    views = []
    for index, step in enumerate(result.trace_steps, 1):
        title, explanation = notes_for_step(step)
        matrix = step.payload if step.payload_type == PayloadType.MATRIX and isinstance(step.payload, np.ndarray) else None
        views.append(StepView(
            index=index,
            step_id=step.step_id,
            phase=phase_for_step(step.step_id),
            title=title,
            explanation=explanation,
            payload_type=str(step.payload_type),
            payload_text=format_payload(step),
            matrix=matrix.copy() if matrix is not None else None,
        ))
    return tuple(views)


def last_matrix_at(views: tuple[StepView, ...], index: int) -> tuple[np.ndarray | None, int | None]:
    """Return the latest available matrix snapshot up to and including index."""
    for position in range(min(index, len(views) - 1), -1, -1):
        if views[position].matrix is not None:
            return views[position].matrix, views[position].index
    return None, None


def render_step_card(view: StepView, total: int = 25):
    """Render a text-and-payload PNG card for steps that have no matrix yet.

    This lets every visualised step be exported as an image file, as required
    by the step-by-step teaching extension, without inventing matrix data.
    """
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle as _Rectangle
    import textwrap

    figure = Figure(figsize=(8, 6), dpi=128, facecolor="white", layout="none")
    axes = figure.add_axes((0, 0, 1, 1))
    axes.set_axis_off()
    axes.add_patch(_Rectangle((0, 0), 1, 1, transform=axes.transAxes,
                              facecolor="white", edgecolor="none"))
    axes.add_patch(_Rectangle((0, 0.84), 1, 0.16, transform=axes.transAxes,
                              facecolor="#2456B0", edgecolor="none"))
    axes.text(0.06, 0.915, f"QR STEP {view.index:02d} / {total:02d}",
              transform=axes.transAxes, color="white", fontsize=16,
              fontweight="bold", va="center")
    axes.text(0.94, 0.915, view.phase, transform=axes.transAxes, color="white",
              fontsize=11, ha="right", va="center")
    axes.text(0.06, 0.76, view.title, transform=axes.transAxes, color="#26334D",
              fontsize=14, fontweight="bold", va="center")
    axes.text(0.06, 0.68, "\n".join(textwrap.wrap(view.explanation, 88)),
              transform=axes.transAxes, color="#26334D", fontsize=10, va="top")
    axes.text(0.06, 0.50, f"PAYLOAD  ({view.payload_type})",
              transform=axes.transAxes, color="#2456B0", fontsize=10,
              fontweight="bold", va="center")
    axes.add_patch(_Rectangle((0.06, 0.08), 0.88, 0.36, transform=axes.transAxes,
                              facecolor="#F4F6FA", edgecolor="#DCE3EE", linewidth=1))
    payload = textwrap.fill(view.payload_text or "(no payload)", 104)
    lines = payload.splitlines()
    size = 9 if len(lines) <= 14 else max(6, int(9 * 14 / len(lines)))
    axes.text(0.085, 0.41, payload, transform=axes.transAxes, color="#26334D",
              fontsize=size, family="monospace", va="top")
    return figure
