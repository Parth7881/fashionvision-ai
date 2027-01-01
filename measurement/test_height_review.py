"""Synthetic-only tests. No personal data, no fixtures on disk."""

from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from measurement.height_review import (
    ERROR,
    PREDICTION_SOURCE,
    SOURCE,
    ReviewError,
    main,
    review,
)


def row(
    subject=1,
    attempt=1,
    split="heldout",
    lighting="normal",
    reference_cm=170.0,
    height_cm=170.0,
    reference_source=SOURCE,
    prediction_source=PREDICTION_SOURCE,
):
    return {
        "subject": subject,
        "attempt": attempt,
        "split": split,
        "lighting": lighting,
        "reference_cm": reference_cm,
        "height_cm": height_cm,
        "reference_source": reference_source,
        "prediction_source": prediction_source,
    }


def run_cli(text, argv=None):
    out, err = io.StringIO(), io.StringIO()
    with (
        mock.patch.object(sys, "stdin", io.StringIO(text)),
        redirect_stdout(out),
        redirect_stderr(err),
    ):
        code = main([] if argv is None else argv)
    return code, out.getvalue(), err.getvalue()


class TestScoring(unittest.TestCase):
    def test_uneven_repeats_subject_balanced_differs(self):
        rows = [row(1, a, height_cm=172.5) for a in (1, 2, 3)]
        rows.append(row(2, 1, height_cm=169.5))
        g = review(rows)["overall"]
        self.assertEqual(g["attempts"], 4)
        self.assertEqual(g["unique_subjects"], 2)
        self.assertAlmostEqual(g["bias_cm_per_attempt"], 1.75)
        self.assertAlmostEqual(g["bias_cm_per_subject"], 1.0)
        self.assertAlmostEqual(g["mae_cm_per_attempt"], 2.0)
        self.assertAlmostEqual(g["mae_cm_per_subject"], 1.5)
        self.assertAlmostEqual(g["max_abs_cm"], 2.5)

    def test_abstentions_preserved_not_imputed(self):
        g = review([row(1, 1, height_cm=172.5), row(1, 2, height_cm=None)])["overall"]
        self.assertEqual((g["accepted"], g["refused"]), (1, 1))
        self.assertAlmostEqual(g["coverage"], 0.5)
        self.assertAlmostEqual(g["bias_cm_per_attempt"], 2.5)

    def test_all_refused_yields_null_metrics(self):
        g = review([row(1, 1, height_cm=None)])["overall"]
        self.assertEqual(g["coverage"], 0.0)
        for k in ("bias_cm_per_attempt", "mae_cm_per_subject", "max_abs_cm"):
            self.assertIsNone(g[k])
        self.assertEqual(g["subjects_without_accepted"], 1)

    def test_subjects_without_accepted_counted(self):
        rows = [
            row(1, 1, height_cm=172.5),
            row(1, 2, height_cm=None),
            row(2, 1, height_cm=None),
            row(3, 1, height_cm=None),
        ]
        g = review(rows)["overall"]
        self.assertEqual(g["unique_subjects"], 3)
        self.assertEqual(g["subjects_without_accepted"], 2)

    def test_lighting_slices_reported_separately(self):
        rows = [row(1, 1, height_cm=172.5), row(2, 1, lighting="dim", height_cm=166.0)]
        out = review(rows)["by_lighting"]
        self.assertAlmostEqual(out["normal"]["bias_cm_per_attempt"], 2.5)
        self.assertAlmostEqual(out["dim"]["bias_cm_per_attempt"], -4.0)


class TestRejection(unittest.TestCase):
    def _bad(self, rows):
        with self.assertRaises(ReviewError):
            review(rows)

    def test_invalid_units_and_nonfinite(self):
        self._bad([row(1, 1, reference_cm=170.0), row(1, 2, reference_cm=1.70)])
        self._bad([row(height_cm=float("nan"))])
        self._bad([row(height_cm=float("inf"))])
        self._bad([row(height_cm=-170.0)])
        self._bad([row(height_cm="172.5")])
        self._bad([row(reference_cm=0)])

    def test_unrepresentable_magnitudes_rejected(self):
        self._bad([row(height_cm=10**400)])
        self._bad([row(reference_cm=10**400)])
        self._bad(
            [
                row(1, 1, reference_cm=1.0, height_cm=1e308),
                row(2, 1, reference_cm=1.0, height_cm=1e308),
            ]
        )

    def test_identifier_and_flag_shapes(self):
        self._bad([row(subject=True)])
        self._bad([row(subject=0)])
        self._bad([row(attempt=1.0)])
        self._bad([row(split="train")])
        self._bad([row(lighting="bright")])

    def test_height_input_leakage_rejected(self):
        self._bad([row(reference_source="bodygram_known_height")])
        self._bad([row(prediction_source="bodygram_known_height")])
        self._bad([row(prediction_source=SOURCE)])
        leaky = row()
        leaky["height_input_cm"] = 170.0
        self._bad([leaky])
        missing = row()
        del missing["prediction_source"]
        self._bad([missing])
        legacy = row()
        legacy["source"] = legacy.pop("reference_source")
        self._bad([legacy])

    def test_swapped_sources_and_uncalibrated_mode_rejected(self):
        self._bad([row(reference_source=PREDICTION_SOURCE, prediction_source=SOURCE)])
        self._bad([row(reference_source=PREDICTION_SOURCE)])
        self._bad([row(reference_source=SOURCE, prediction_source=SOURCE)])
        self._bad([row(prediction_source="uncalibrated_standing_line")])

    def test_duplicates_and_mixed_splits(self):
        self._bad([row(1, 1), row(1, 1)])
        self._bad([row(1, 1, split="calibration"), row(1, 2, split="heldout")])

    def test_empty_or_no_heldout(self):
        self._bad([])
        self._bad([row(1, 1, split="calibration")])
        self._bad({})

    def test_calibration_subjects_excluded_from_score(self):
        rows = [
            row(1, 1, height_cm=172.5),
            row(9, 1, split="calibration", reference_cm=150.0, height_cm=200.0),
        ]
        g = review(rows)["overall"]
        self.assertEqual((g["attempts"], g["unique_subjects"]), (1, 1))
        self.assertAlmostEqual(g["bias_cm_per_attempt"], 2.5)


class TestPrivacyAndCli(unittest.TestCase):
    def test_report_exports_no_identifiers(self):
        sentinel = 918273645
        report = review([row(sentinel, 7, reference_cm=170.5, height_cm=172.5)])
        forbidden = {
            "subject",
            "attempt",
            "split",
            "lighting",
            "reference_cm",
            "height_cm",
            "source",
        }

        def keys(node):
            if isinstance(node, dict):
                for name, value in node.items():
                    yield name
                    yield from keys(value)
            elif isinstance(node, list):
                for value in node:
                    yield from keys(value)

        self.assertEqual(forbidden.intersection(keys(report)), set())
        text = json.dumps(report)
        for leaked in (str(sentinel), "170.5", "172.5"):
            self.assertNotIn(leaked, text)

    def test_cli_success(self):
        code, out, err = run_cli(json.dumps([row(1, 1, height_cm=172.5)]))
        self.assertEqual((code, err), (0, ""))
        self.assertAlmostEqual(json.loads(out)["overall"]["bias_cm_per_attempt"], 2.5)

    def test_cli_safe_fixed_error(self):
        secret = "subject-abc-170"
        cases = [
            "",
            "not json",
            "[]",
            "{}",
            "[1]",
            json.dumps([{"s": secret}]),
            json.dumps([row(height_cm=float("nan"))]),
        ]
        for text in cases:
            code, out, err = run_cli(text)
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertEqual(err.strip(), ERROR)
            self.assertNotIn(secret, err)

    def test_cli_rejects_duplicate_json_keys(self):
        fields = ", ".join(
            f'"{k}": {json.dumps(v)}' for k, v in row(1, 1, height_cm=172.5).items()
        )
        code, out, err = run_cli(f'[{{{fields}, "height_cm": 999.0}}]')
        self.assertEqual((code, out, err.strip()), (2, "", ERROR))

    def test_cli_rejects_arguments(self):
        code, out, err = run_cli("[]", argv=["--file", "rows.json"])
        self.assertEqual((code, out, err.strip()), (2, "", ERROR))


if __name__ == "__main__":
    unittest.main()
