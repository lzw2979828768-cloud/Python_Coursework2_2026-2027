"""Fixed QR Mask0 and format writing, independent of optional mask selection."""

import numpy as np

from .format_info import build_format_bits
from ..models import EncodingPlan, MaskSelection, MatrixLayout, PayloadType
from ..tracing import TraceCollector


def _format_positions(size: int) -> tuple[tuple[tuple[int, int], ...], ...]:
    """Return both format-copy coordinate sequences, most-significant bit first."""
    around_top_left = (
        tuple((8, col) for col in range(6))
        + ((8, 7), (8, 8), (7, 8))
        + tuple((row, 8) for row in range(5, -1, -1))
    )
    opposite_copy = (
        tuple((row, 8) for row in range(size - 1, size - 8, -1))
        + tuple((8, col) for col in range(size - 8, size))
    )
    return around_top_left, opposite_copy


def apply_fixed_mask_zero(
    layout: MatrixLayout, plan: EncodingPlan, *, trace: TraceCollector | None = None,
) -> MaskSelection:
    """Copy layout, mask only data modules, and write both format copies.

    The formula is (row + col) % 2 == 0. Reserved modules are never flipped;
    only the subsequent format-writing operation changes the 30 format cells.
    Inputs and previous snapshots remain unchanged. Return mask_id=0, a
    read-only final matrix without quiet zone, and an empty score mapping.
    Wrong types raise TypeError; layout/plan inconsistencies raise ValueError.
    """
    validate_mask_layout(layout, plan)
    copies = _format_positions(plan.matrix_size)

    matrix = layout.modules.copy()
    rows, cols = np.indices(matrix.shape)
    flip = ~layout.reserved_mask & ((rows + cols) % 2 == 0)
    matrix[flip] ^= 1
    if trace is not None:
        trace.record(
            "mask0.applied", "Apply fixed Mask 0", "Flip only non-reserved modules whose row and column indices sum to an even number.",
            PayloadType.MATRIX, matrix,
        )

    format_bits = build_format_bits(plan.ecc_level, 0)
    if (not isinstance(format_bits, tuple) or len(format_bits) != 15
            or any(type(bit) is not int or bit not in (0, 1) for bit in format_bits)):
        raise ValueError("Format encoder must return 15 integer bits as a tuple")
    if trace is not None:
        trace.record(
            "mask0.format_bits", "Encode the format information",
            f"Generated the 15-bit format string for {plan.ecc_level}/Mask 0 with BCH parity and the fixed XOR mask, most-significant bit first.",
            PayloadType.BITS, format_bits,
        )
    for positions in copies:
        for bit, (row, col) in zip(format_bits, positions):
            matrix[row, col] = bit

    selection = MaskSelection(mask_id=0, final_matrix=matrix, penalty_scores={})
    if trace is not None:
        trace.record(
            "mask0.final_matrix", "Produce the final QR matrix",
            "Both format-information copies are written. The fixed dark module stays black.",
            PayloadType.MATRIX, selection.final_matrix,
        )
    return selection


def validate_mask_layout(layout: MatrixLayout, plan: EncodingPlan) -> None:
    """Shared geometry checks for fixed and selectable masks."""
    if not isinstance(layout, MatrixLayout):
        raise TypeError("layout must be a MatrixLayout")
    if not isinstance(plan, EncodingPlan):
        raise TypeError("plan must be an EncodingPlan")
    if layout.version != plan.version or layout.modules.shape != (plan.matrix_size,) * 2:
        raise ValueError("Layout version and dimensions must match the plan")
    expected_data_modules = 8 * plan.total_codewords + plan.remainder_bits
    if int(np.count_nonzero(~layout.reserved_mask)) != expected_data_modules:
        raise ValueError("Layout data-module count must match the plan")

    size = plan.matrix_size
    copies = _format_positions(size)
    if any(not layout.reserved_mask[row, col] for positions in copies for row, col in positions):
        raise ValueError("Both format-information copies must be reserved")
    if not layout.reserved_mask[size - 8, 8] or layout.modules[size - 8, 8] != 1:
        raise ValueError("The fixed dark module must be reserved and black")
