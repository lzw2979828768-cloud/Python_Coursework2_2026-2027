"""Mask selection invariants, hand-calculated penalties and real integration."""

import unittest
from unittest.mock import patch

import numpy as np

from qr_app.core import byte_encoder, error_correction, matrix_builder
from qr_app.core.fixed_mask import _format_positions, apply_fixed_mask_zero
from qr_app.extensions.mask_selector import mask_pattern, score_matrix, select_mask
from qr_app.models import PenaltyBreakdown, QRRequest
from qr_app.service import QRService, _baseline_plan


class MaskSelectorTests(unittest.TestCase):
    def setUp(self):
        self.plan = _baseline_plan()
        encoded = byte_encoder.encode_data(b"known", self.plan)
        final = error_correction.build_final_codewords(encoded.data_codewords, self.plan)
        self.layout = matrix_builder.build_matrix(final.bitstream, self.plan)

    def test_all_mask_formulas_at_every_coordinate(self):
        for mask in range(8):
            actual = mask_pattern((21, 21), mask)
            for r in range(21):
                for c in range(21):
                    expected = ((r+c) % 2 == 0, r % 2 == 0, c % 3 == 0,
                                (r+c) % 3 == 0, (r//2+c//3) % 2 == 0,
                                (r*c) % 6 == 0, ((r*c) % 2+(r*c) % 3) % 2 == 0,
                                ((r+c) % 2+(r*c) % 3) % 2 == 0)
                    self.assertEqual(actual[r, c], expected[mask])

    def test_penalties_have_hand_calculated_boundaries(self):
        # Four runs of length 4 incur no N1 penalty.
        self.assertEqual(score_matrix(np.zeros((4, 4), dtype=np.uint8)).n1, 0)
        score = score_matrix(np.zeros((5, 5), dtype=np.uint8))
        self.assertEqual((score.n1, score.n2, score.n3, score.n4), (30, 48, 0, 100))
        self.assertEqual(score_matrix(np.ones((3, 3), dtype=np.uint8)).n2, 12)
        for pattern in ("10111010000", "00001011101"):
            matrix = np.zeros((11, 11), dtype=np.uint8)
            matrix[0] = list(map(int, pattern))
            self.assertEqual(score_matrix(matrix).n3, 80)
            self.assertEqual(score_matrix(matrix.T).n3, 80)
        matrix = np.zeros((15, 15), dtype=np.uint8)
        matrix[0] = list(map(int, "000010111010000"))
        self.assertEqual(score_matrix(matrix).n3, 80)
        for dark, expected in ((50, 0), (54, 0), (55, 10), (45, 10), (44, 10), (60, 20)):
            matrix = np.zeros((10, 10), dtype=np.uint8)
            matrix.flat[:dark] = 1
            self.assertEqual(score_matrix(matrix).n4, expected)

    def test_n3_scaled_patterns_edges_and_insufficient_white_space(self):
        for pattern, expected in (("1011101", 80),
                                  ("11001111110011", 80),
                                  ("101110101", 40),
                                  ("11011101011", 0)):
            size = len(pattern)
            matrix = np.zeros((size, size), dtype=np.uint8)
            matrix[0] = list(map(int, pattern))
            self.assertEqual(score_matrix(matrix).n3, expected, pattern)
            self.assertEqual(score_matrix(matrix.T).n3, expected, pattern)

    def test_candidates_preserve_source_and_match_existing_mask_zero(self):
        original = self.layout.modules.copy()
        fixed = apply_fixed_mask_zero(self.layout, self.plan)
        selection = select_mask(self.layout, self.plan, 0)
        np.testing.assert_array_equal(selection.final_matrix, fixed.final_matrix)
        np.testing.assert_array_equal(self.layout.modules, original)
        self.assertEqual(set(selection.penalty_scores), set(range(8)))
        self.assertFalse(selection.final_matrix.flags.writeable)

    def test_auto_minimum_manual_choices_and_deterministic_ties(self):
        selection = select_mask(self.layout, self.plan, "auto")
        best = min(range(8), key=lambda mask: (selection.penalty_scores[mask].total, mask))
        self.assertEqual(selection.mask_id, best)
        for mask in range(8):
            chosen = select_mask(self.layout, self.plan, mask)
            self.assertEqual(chosen.mask_id, mask)
            self.assertEqual(score_matrix(chosen.final_matrix), chosen.penalty_scores[mask])
            function_cells = self.layout.reserved_mask.copy()
            for positions in _format_positions(self.plan.matrix_size):
                for row, col in positions:
                    function_cells[row, col] = False
            np.testing.assert_array_equal(chosen.final_matrix[function_cells],
                                          self.layout.modules[function_cells])
        with patch("qr_app.extensions.mask_selector.score_matrix",
                   return_value=PenaltyBreakdown(0, 0, 0, 0, 0)):
            self.assertEqual(select_mask(self.layout, self.plan, "auto").mask_id, 0)

    def test_known_scores_match_nayuki_reference(self):
        # Byte mode, ISO-8859-1, V1/L, real format bits, no quiet zone.
        # Nayuki 9a217d4, _get_penalty_score on each explicit-mask matrix.
        expected = (1176, 1279, 1124, 1107, 1132, 1150, 1187, 1085)
        result = select_mask(self.layout, self.plan, "auto")
        self.assertEqual(tuple(score.total for score in result.penalty_scores.values()), expected)
        self.assertEqual(result.mask_id, 7)

    def test_mask_only_service_and_baseline_regression(self):
        service = QRService(mask_selector=select_mask)
        result = service.generate_qr(QRRequest("known", mode="extended", mask_id="auto"))
        self.assertTrue(result.generation_success, result.error_message)
        self.assertEqual(len(result.penalty_scores), 8)
        baseline = service.generate_qr(QRRequest("known"))
        self.assertEqual((baseline.mask_id, dict(baseline.penalty_scores)), (0, {}))
        unavailable = service.generate_qr(QRRequest("known", mode="extended", version=2, mask_id="auto"))
        self.assertFalse(unavailable.generation_success)

    def test_invalid_inputs_fail_without_mutation(self):
        for mask in (-1, 8, True, None, "0"):
            with self.assertRaises((ValueError, TypeError)):
                select_mask(self.layout, self.plan, mask)
        for matrix in (np.array([[2]], dtype=np.uint8), np.zeros((2, 3)), np.array([])):
            with self.assertRaises(ValueError):
                score_matrix(matrix)
