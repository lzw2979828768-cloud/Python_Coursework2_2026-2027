"""Validate shipped specifications against independent, existing RS fixtures."""

from importlib.resources import files
import json
from pathlib import Path
import unittest

from qr_app.core.byte_encoder import encode_data
from qr_app.errors import ErrorCode, QRGenerationError
from qr_app.models import BlockGroup, ECCLevel, EncodingPlan


class CapacityResourceTests(unittest.TestCase):
    def setUp(self):
        self.entries = json.loads(files("qr_app.resources").joinpath(
            "qr_capacity_v1_v2.json").read_text(encoding="utf-8"))["plans"]

    def test_eight_unique_combinations_match_independent_rs_specs(self):
        reference = json.loads((Path(__file__).parent / "fixtures" /
                                "rs_reference_vectors.json").read_text(encoding="utf-8"))
        expected = {(s["version"], s["ecc_level"]): s
                    for s in reference["single_block_specs"]}
        self.assertEqual(len(self.entries), 8)
        self.assertEqual({(e["version"], e["ecc_level"]) for e in self.entries},
                         {(v, level) for v in (1, 2) for level in "LMQH"})
        for entry in self.entries:
            key = (entry["version"], entry["ecc_level"])
            with self.subTest(combination=key):
                spec = expected[key]
                for field in ("capacity_bytes", "data_codewords",
                              "ecc_codewords_per_block", "total_codewords"):
                    self.assertEqual(entry[field], spec[field], field)
                self.assertEqual(entry["block_groups"], [{
                    "block_count": spec["block_count"],
                    "data_codewords_per_block": spec["data_codewords"],
                }])

    def test_resource_plans_encode_exact_capacity_and_reject_one_extra_byte(self):
        for entry in self.entries:
            with self.subTest(version=entry["version"], ecc=entry["ecc_level"]):
                fields = dict(entry)
                fields["ecc_level"] = ECCLevel(fields["ecc_level"])
                fields["block_groups"] = tuple(BlockGroup(**g) for g in fields["block_groups"])
                plan = EncodingPlan(**fields)
                encoded = encode_data(b"A" * plan.capacity_bytes, plan)
                self.assertEqual(len(encoded.data_codewords), plan.data_codewords)
                self.assertEqual(encoded.byte_length, plan.capacity_bytes)
                with self.assertRaises(QRGenerationError) as caught:
                    encode_data(b"A" * (plan.capacity_bytes + 1), plan)
                self.assertEqual(caught.exception.code, ErrorCode.CAPACITY_EXCEEDED)
