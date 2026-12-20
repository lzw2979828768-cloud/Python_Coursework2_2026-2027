"""Policy, resource failures and real service integration for extension 1."""

from dataclasses import FrozenInstanceError
from importlib.resources import files
import json
import unittest
from unittest.mock import patch

import numpy as np

from qr_app.errors import ErrorCode, QRGenerationError
from qr_app.extensions.mask_selector import select_mask
from qr_app.extensions.version_selector import get_candidate_plans, select_version
from qr_app.models import Auto, ECCLevel, Mode, QRRequest
from qr_app.service import QRService


class VersionSelectorTests(unittest.TestCase):
    def assert_error(self, code, *args):
        with self.assertRaises(QRGenerationError) as caught:
            select_version(*args)
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    def test_all_locked_capacities_and_overflow(self):
        for version, capacities in ((1, (17, 14, 11, 7)), (2, (32, 26, 20, 14))):
            for level, capacity in zip("LMQH", capacities):
                with self.subTest(version=version, level=level):
                    plan = select_version(capacity, version, level, "extended")
                    self.assertEqual((plan.version, plan.ecc_level, plan.capacity_bytes),
                                     (version, level, capacity))
                    error = self.assert_error(ErrorCode.CAPACITY_EXCEEDED,
                                              capacity + 1, version, level, "extended")
                    self.assertEqual(dict(error.details),
                                     {"byte_length": capacity + 1, "capacity_bytes": capacity})

    def test_auto_uses_lowest_ecc_then_smallest_version(self):
        for length, version in ((0, 1), (1, 1), (7, 1), (17, 1), (18, 2), (32, 2)):
            with self.subTest(length=length):
                plan = select_version(length, "auto", "auto", "extended")
                self.assertEqual((plan.version, plan.ecc_level), (version, "L"))
        self.assert_error(ErrorCode.CAPACITY_EXCEEDED, 33, "auto", "auto", "extended")

    def test_partial_auto_preserves_locks(self):
        for level, boundary in zip("LMQH", (17, 14, 11, 7)):
            self.assertEqual(select_version(boundary, "auto", level, "extended").version, 1)
            self.assertEqual(select_version(boundary + 1, "auto", level, "extended").version, 2)
        self.assertEqual(select_version(1, 2, "auto", "extended").version, 2)
        self.assertEqual(select_version(20, "auto", "Q", "extended").ecc_level, "Q")
        self.assert_error(ErrorCode.CAPACITY_EXCEEDED, 18, 1, "auto", "extended")
        self.assert_error(ErrorCode.CAPACITY_EXCEEDED, 15, "auto", "H", "extended")

    def test_baseline_and_enum_arguments(self):
        plan = select_version(17, 1, ECCLevel.L, Mode.BASELINE)
        self.assertEqual((plan.version, plan.ecc_level), (1, "L"))
        self.assertEqual(select_version(18, Auto.AUTO, Auto.AUTO, Mode.EXTENDED).version, 2)
        for version, level in (("auto", "auto"), (2, "L"), (1, "M")):
            self.assert_error(ErrorCode.MODE_PARAMETER_CONFLICT, 1, version, level, "baseline")
        self.assert_error(ErrorCode.CAPACITY_EXCEEDED, 18, 1, "L", "baseline")

    def test_invalid_types_values_and_bool_are_rejected(self):
        cases = [(value, 1, "L", "extended") for value in (-1, True, 1.5, "1", None)]
        cases += [(1, value, "L", "extended") for value in (True, 1.0, "1", 3, [], None)]
        cases += [(1, 1, value, "extended") for value in ("l", "X", 1, [], None)]
        cases += [(1, 1, "L", value) for value in ("other", True, [], None)]
        for args in cases:
            with self.subTest(args=args):
                self.assert_error(ErrorCode.INVALID_OPTION, *args)

    def test_capacity_query_is_ordered_and_immutable(self):
        candidates = get_candidate_plans()
        self.assertEqual([(p.version, p.ecc_level) for p in candidates],
                         [(v, e) for e in "LMQH" for v in (1, 2)])
        self.assertEqual([p.capacity_bytes for p in get_candidate_plans("auto", "H")], [7, 14])
        self.assertEqual(len(get_candidate_plans(2, "Q")), 1)
        with self.assertRaises(FrozenInstanceError):
            candidates[0].capacity_bytes = 100

    def test_resource_order_does_not_control_selection(self):
        table = json.loads(files("qr_app.resources").joinpath(
            "qr_capacity_v1_v2.json").read_text(encoding="utf-8"))
        table["plans"].reverse()
        with patch("qr_app.extensions.version_selector.files") as mocked:
            mocked.return_value.joinpath.return_value.read_text.return_value = json.dumps(table)
            self.assertEqual(select_version(1, "auto", "auto", "extended").ecc_level, "L")
            self.assertEqual(select_version(1, "auto", "auto", "extended").version, 1)

    def test_broken_resources_are_not_capacity_errors(self):
        original = json.loads(files("qr_app.resources").joinpath(
            "qr_capacity_v1_v2.json").read_text(encoding="utf-8"))
        for defect in ("missing", "duplicate", "invalid_count", "schema"):
            table = json.loads(json.dumps(original))
            if defect == "missing":
                table["plans"].pop()
            elif defect == "duplicate":
                table["plans"][-1] = table["plans"][0]
            elif defect == "invalid_count":
                table["plans"][0]["total_codewords"] = 99
            else:
                table["schema_version"] = "unknown"
            with self.subTest(defect=defect), patch(
                    "qr_app.extensions.version_selector.files") as mocked:
                mocked.return_value.joinpath.return_value.read_text.return_value = json.dumps(table)
                with self.assertRaises(ValueError):
                    select_version(1, "auto", "auto", "extended")

    def test_real_service_generates_all_combinations_with_mask_extension(self):
        service = QRService(version_selector=select_version, mask_selector=select_mask)
        self.assertIn("version_ecc", service.capabilities)
        for version in (1, 2):
            for level in "LMQH":
                with self.subTest(version=version, level=level):
                    result = service.generate_qr(QRRequest(
                        "known", mode="extended", version=version, ecc_level=level, mask_id="auto"))
                    self.assertTrue(result.generation_success, result.error_message)
                    self.assertEqual((result.plan.version, result.plan.ecc_level), (version, level))
                    self.assertEqual(result.matrix.shape, (17 + 4 * version,) * 2)
                    self.assertEqual(len(result.penalty_scores), 8)
                    self.assertTrue(any(s.step_id == "plan.selected" for s in result.trace_steps))

    def test_service_auto_overflow_and_baseline_compatibility(self):
        service = QRService(version_selector=select_version)
        automatic = service.generate_qr(QRRequest(
            "a" * 18, mode="extended", version="auto", ecc_level="auto"))
        self.assertTrue(automatic.generation_success, automatic.error_message)
        self.assertEqual((automatic.plan.version, automatic.plan.ecc_level), (2, "L"))
        failed = service.generate_qr(QRRequest(
            "a" * 15, mode="extended", version="auto", ecc_level="H"))
        self.assertEqual(failed.error_code, ErrorCode.CAPACITY_EXCEEDED)
        self.assertIsNone(failed.matrix)
        np.testing.assert_array_equal(service.generate_qr(QRRequest("known")).matrix,
                                      QRService().generate_qr(QRRequest("known")).matrix)
