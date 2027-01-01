import itertools
import math
import tempfile
import unittest
from pathlib import Path

from measurement.girth_study import ellipse_mm
from measurement.span_benchmark import (
    _read,
    _scores,
    evaluate,
    survey,
    unavoidable_misses,
)

HEADER = b"waistbreadth,waistdepth,waistcircumference,chestbreadth,chestdepth,chestcircumference,unused\n"


class SpanChallenge(unittest.TestCase):
    def test_exact_circle_and_input_boundary(self):
        self.assertAlmostEqual(ellipse_mm(300, 300), math.pi * 300)
        for bad in (True, -1, 0, None, math.inf, math.nan):
            self.assertIsNone(ellipse_mm(300, bad))

    def test_only_six_columns_selected(self):
        row = HEADER + b"300,240,920,310,280,1010,ignored\n"
        self.assertEqual(_read(row, 1), [(300, 240, 920, 310, 280, 1010)])

    def test_no_skipping_or_repairing_invalid_records(self):
        row = HEADER + b"300,240,920,310,280,1010,ignored\n"
        for data in (
            row + row,
            HEADER,
            row.replace(b"920", b"-1"),
            row.replace(b"920", b""),
            row.replace(b",ignored", b""),
            row.replace(b"unused", b"waistdepth"),
        ):
            with self.assertRaises(ValueError):
                _read(data, 1)

    def test_reject_arbitrary_survey_before_parsing(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "FEMALE.csv").write_bytes(HEADER)
            with self.assertRaisesRegex(ValueError, "version"):
                survey(Path(root))

    def test_exact_oracle_vs_enumerating_all_centres(self):
        for values in itertools.combinations_with_replacement(
            (800, 819, 820, 821, 840), 5
        ):
            brute = min(sum(abs(c - v) > 10 for v in values) for c in range(800, 841))
            rows = [(300, 250, v) for v in values] + [(301, 250, 980)]
            self.assertEqual(unavoidable_misses(rows), brute)

    def test_shared_calibration_disjoint_from_evaluation(self):
        a = (300, 300, 900, 250, 250, 800)
        b = (300, 300, 920, 250, 250, 840)
        changed = (300, 300, 921, 250, 250, 780)
        report = evaluate({"A": [a, changed], "B": [b, a]})
        result = report["waist"]
        self.assertEqual(result["calibration_n"], 2)
        self.assertAlmostEqual(result["offset_mm"], 910 - math.pi * 300, places=3)
        self.assertEqual(result["pooled"]["shifted"]["raw_gap_le_10mm"], 1)
        self.assertEqual(result["pooled"]["shifted"]["mae_mm"], 10.5)
        self.assertEqual(report["chest"]["pooled"]["shifted"]["mae_mm"], 30)
        self.assertEqual(result["min_misses_given_integer_spans"], 1)

    def test_no_reference_leakage_or_cherry_picking_chart_results(self):
        row = (300, 300, 900, 250, 250, 800)
        groups = {
            "A": [
                row,
                row,
                (300, 300, 940, 250, 250, 870),
                (300, 300, 920, 250, 250, 820),
            ]
        }
        bands = {900: "A", 940: "B", 920: None}
        result = evaluate(groups, lambda site, mm: bands.get(mm))["waist"]
        self.assertEqual(result["chart_reference_unique"], 2)
        self.assertEqual(
            result["pooled"]["shifted"]["chart"],
            {"same": 1, "different": 1, "unsupported": 1, "abstain": 0},
        )
        self.assertEqual(result["pooled"]["ellipse"]["chart"]["abstain"], 3)

    def test_inclusive_limit_nearest_rank_and_signed_bias(self):
        self.assertEqual(
            _scores([10, -10] * 9 + [11, -99]),
            {
                "n": 20,
                "raw_gap_le_10mm": 18,
                "bias_mm": -4.4,
                "mae_mm": 14.5,
                "p95_mm": 11,
            },
        )
