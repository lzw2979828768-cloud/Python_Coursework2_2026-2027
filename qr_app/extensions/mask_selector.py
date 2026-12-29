"""Eight QR masks and N1--N4 scoring, implemented locally with NumPy.

Algorithm references: Thonky's data-masking tutorial and python-qrcode's
mask_func/lost_point (https://github.com/lincolnloop/python-qrcode/blob/main/qrcode/util.py).
N3 follows Nayuki's run-ratio and virtual light-border approach:
https://github.com/nayuki/QR-Code-generator/blob/9a217d443937f60cc56c1458c39a211d7f2d3af5/python/qrcodegen.py
This implementation derives runs using NumPy rather than a streaming history.
N1/N2/N4 use only the symbol. Each candidate includes its real format bits.
"""

import numpy as np

from ..core.fixed_mask import _format_positions, validate_mask_layout
from ..core.format_info import build_format_bits
from ..models import EncodingPlan, MaskSelection, MatrixLayout, PayloadType, PenaltyBreakdown
from ..tracing import TraceCollector


def mask_pattern(shape: tuple[int, int], mask_id: int) -> np.ndarray:
    """Return geometric flip positions; the caller excludes reserved cells."""
    if type(mask_id) is not int or mask_id not in range(8):
        raise ValueError("mask_id must be an integer from 0 to 7")
    rows, cols = np.indices(shape)
    product = rows * cols
    patterns = (
        (rows + cols) % 2 == 0,
        rows % 2 == 0,
        cols % 3 == 0,
        (rows + cols) % 3 == 0,
        (rows // 2 + cols // 3) % 2 == 0,
        product % 2 + product % 3 == 0,
        (product % 2 + product % 3) % 2 == 0,
        ((rows + cols) % 2 + product % 3) % 2 == 0,
    )
    return patterns[mask_id]


def _finder_penalty(line: np.ndarray) -> int:
    """Count scaled 1:1:3:1:1 cores with Nayuki-compatible light borders.

    Padding by the symbol size models its external light border for N3 only.
    A qualifying side needs four units of white and the other at least one.
    If both sides qualify, the core contributes twice (80 points).
    """
    padded = np.pad(line, len(line), constant_values=0)
    boundaries = np.concatenate(([0], np.flatnonzero(padded[1:] != padded[:-1]) + 1,
                                 [len(padded)]))
    runs = np.diff(boundaries)
    penalty = 0
    # Padding guarantees that even-indexed runs are light and odd ones dark.
    for start in range(1, len(runs) - 5, 2):
        unit = runs[start]
        core = runs[start:start + 5]
        if tuple(core) == (unit, unit, 3 * unit, unit, unit):
            before, after = runs[start - 1], runs[start + 5]
            if before >= 4 * unit and after >= unit:
                penalty += 40
            if after >= 4 * unit and before >= unit:
                penalty += 40
    return penalty


def score_matrix(matrix: np.ndarray) -> PenaltyBreakdown:
    """Score a nonempty square binary matrix without a surrounding quiet zone."""
    if (not isinstance(matrix, np.ndarray) or matrix.ndim != 2
            or matrix.shape[0] == 0 or matrix.shape[0] != matrix.shape[1]
            or not np.isin(matrix, (0, 1)).all()):
        raise ValueError("Expected a nonempty square binary matrix")
    n1 = 0
    n3 = 0
    for lines in (matrix, matrix.T):
        for line in lines:
            # Include both endpoints so runs reaching the edge are counted.
            boundaries = np.concatenate(([0], np.flatnonzero(line[1:] != line[:-1]) + 1,
                                         [len(line)]))
            lengths = np.diff(boundaries)
            n1 += int(np.sum(lengths[lengths >= 5] - 2))
            n3 += _finder_penalty(line)
    same_blocks = ((matrix[:-1, :-1] == matrix[1:, :-1])
                   & (matrix[:-1, :-1] == matrix[:-1, 1:])
                   & (matrix[:-1, :-1] == matrix[1:, 1:]))
    n2 = 3 * int(np.count_nonzero(same_blocks))
    dark = int(np.count_nonzero(matrix))
    n4 = (abs(20 * dark - 10 * matrix.size) // matrix.size) * 10
    return PenaltyBreakdown(n1, n2, n3, n4, n1 + n2 + n3 + n4)


def select_mask(
    layout: MatrixLayout, plan: EncodingPlan, mask_id: int | str = "auto",
    *, trace: TraceCollector | None = None,
) -> MaskSelection:
    """Score eight independent candidates and honor Auto or a locked mask.

    Ties select the smallest mask ID. Manual selection also returns all eight
    breakdowns. Neither the layout nor previously returned arrays are mutated.
    """
    if mask_id != "auto" and (type(mask_id) is not int or mask_id not in range(8)):
        raise ValueError("mask_id must be 'auto' or an integer from 0 to 7")
    validate_mask_layout(layout, plan)
    candidates = {}
    scores = {}
    positions = _format_positions(plan.matrix_size)
    for candidate_id in range(8):
        matrix = layout.modules.copy()
        flip = ~layout.reserved_mask & mask_pattern(matrix.shape, candidate_id)
        matrix[flip] ^= 1
        bits = build_format_bits(plan.ecc_level, candidate_id)
        for copy in positions:
            for bit, (row, col) in zip(bits, copy):
                matrix[row, col] = bit
        candidates[candidate_id] = matrix
        scores[candidate_id] = score_matrix(matrix)
    best = min(scores, key=lambda candidate_id: (scores[candidate_id].total, candidate_id))
    selected_id = best if mask_id == "auto" else mask_id
    selection = MaskSelection(selected_id, candidates[selected_id], scores, candidates)
    if trace is not None:
        trace.record("mask.scores", "Eight-mask scoring",
                     "Each candidate gets its format information before penalty rules N1 to N4 are applied.",
                     PayloadType.SCORES, scores)
        trace.record("mask.selected", "Mask selection",
                     "Automatic mode picks the lowest score and the smallest mask number on a tie. "
                     "Manual mode uses the requested mask.",
                     PayloadType.TEXT, {"requested": mask_id, "selected": selected_id,
                                        "best": best, "total": scores[selected_id].total})
        trace.record("mask.final_matrix", "Final QR matrix",
                     "The selected mask and both copies of the format information are written.",
                     PayloadType.MATRIX, selection.final_matrix)
    return selection
