"""Focused tests for the G3 empty-scene study. No LiteRT, no JVM, no fixture needed.

These cover the parts that can be wrong silently: synthetic determinism and the
shadow pairing, the worker protocol and its malformed outputs, the 0.5 boundary,
the fail-closed gates, and the CLI refusal path. The scoring paths themselves need
the pinned model and are out of scope here by design.
"""

import io
import json
import struct
import unittest
from contextlib import redirect_stderr, redirect_stdout

import numpy as np

from measurement import wall_study as ws


def _rotations(hit, pose):
    return [
        {"id": f"case-a{angle}", "angle": angle, "hit": hit, "pose_survived": pose}
        for angle in ws.ROTATIONS
    ]


def _report(**overrides):
    report = {
        "controls": {
            "public": {"rotations": _rotations(True, True)},
            "black": {"rotations": _rotations(False, None)},
        },
        "sentinel": {"rotations": _rotations(False, None)},
        "counts": {"planned": 108, "evaluated": 108},
        "disagreements": [],
        "worker_failures": [],
        "findings": {"negative_hits": [], "count": 0, "sentinel_hits": 0},
    }
    report.update(overrides)
    return report


class SyntheticScenes(unittest.TestCase):
    def test_scene_is_deterministic_and_shaped(self):
        first = ws.synth_scene(23, "mottled", True, False)
        ws.synth_scene(99, "plain", False, True)
        second = ws.synth_scene(23, "mottled", True, False)
        self.assertEqual(first.shape, (ws.HEIGHT, ws.WIDTH, 3))
        self.assertEqual(first.dtype, np.uint8)
        self.assertEqual(first.tobytes(), second.tobytes())

    def test_shadow_pair_shares_the_same_base(self):
        lit = ws.synth_scene(11, "geometric", False, False)
        shaded = ws.synth_scene(11, "geometric", True, False)
        np.testing.assert_array_equal(lit[ws.SHADOW_MAX_ROW:], shaded[ws.SHADOW_MAX_ROW:])
        self.assertLess(float(shaded[:120].mean()), float(lit[:120].mean()))

    def test_dim_is_darker_and_textures_differ(self):
        normal = ws.synth_scene(41, "plain", False, False)
        dim = ws.synth_scene(41, "plain", False, True)
        self.assertLess(float(dim.mean()), float(normal.mean()))
        plain = ws.synth_scene(41, "plain", False, False)
        geometric = ws.synth_scene(41, "geometric", False, False)
        self.assertNotEqual(plain.tobytes(), geometric.tobytes())
        self.assertGreater(float(geometric.std()), float(plain.std()))

    def test_unknown_texture_fails_closed(self):
        with self.assertRaises(ws.StudyError):
            ws.synth_scene(11, "stucco", False, False)


class CaseMatrix(unittest.TestCase):
    def setUp(self):
        self.cases = ws.build_cases()

    def test_full_factorial_counts_and_unique_ids(self):
        synthetic = [c for c in self.cases if c["kind"] == "synthetic"]
        self.assertEqual(len(synthetic), 8 * 3 * 2 * 2)
        self.assertEqual(len(self.cases), 96 + 8 + 4)
        ids = [c["id"] for c in self.cases]
        self.assertEqual(len(ids), len(set(ids)))

    def test_correction_angle_follows_the_seed_rule(self):
        for case in self.cases:
            if case["kind"] == "synthetic":
                self.assertEqual(case["angle"], (case["seed"] % 4) * 90)

    def test_seeds_are_unique_and_angles_are_balanced(self):
        self.assertEqual(len(ws.SEEDS), len(set(ws.SEEDS)))
        self.assertIn(ws.SENTINEL_SEED, ws.SEEDS)
        self.assertEqual(sorted(seed % 4 for seed in ws.SEEDS), [0, 0, 1, 1, 2, 2, 3, 3])
        per_angle = {}
        for case in self.cases:
            if case["kind"] == "synthetic":
                per_angle[case["angle"]] = per_angle.get(case["angle"], 0) + 1
        self.assertEqual(sorted(per_angle), sorted(ws.ROTATIONS))
        self.assertEqual(set(per_angle.values()), {24})

    def test_controls_and_sentinel_cover_all_four_rotations(self):
        for kind in ("public", "black", "sentinel"):
            angles = sorted(c["angle"] for c in self.cases if c["kind"] == kind)
            self.assertEqual(angles, sorted(ws.ROTATIONS))

    def test_groups_mark_correlated_shadow_pairs(self):
        groups = {}
        for case in self.cases:
            if case["kind"] == "synthetic":
                groups.setdefault(case["group"], []).append(case["shadow"])
        self.assertEqual(len(groups), 48)
        for shadows in groups.values():
            self.assertEqual(sorted(shadows), [False, True])


class WorkerProtocol(unittest.TestCase):
    def test_payload_header_and_rgb_order(self):
        bgr = np.zeros((2, 3, 3), dtype=np.uint8)
        bgr[0, 0] = (10, 20, 30)
        payload = ws.pack_worker_payload(bgr, 90)
        self.assertEqual(struct.unpack(">iii", payload[:12]), (3, 2, 90))
        self.assertEqual(len(payload), 12 + 2 * 3 * 3)
        self.assertEqual(tuple(payload[12:15]), (30, 20, 10))

    def test_payload_rejects_bad_input(self):
        with self.assertRaises(ws.StudyError):
            ws.pack_worker_payload(np.zeros((2, 2, 3), dtype=np.float32), 0)
        with self.assertRaises(ws.StudyError):
            ws.pack_worker_payload(np.zeros((2, 2), dtype=np.uint8), 0)
        with self.assertRaises(ws.StudyError):
            ws.pack_worker_payload(np.zeros((2, 2, 3), dtype=np.uint8), 45)

    def test_sensor_frame_is_contiguous_and_invertible(self):
        upright = ws.synth_scene(53, "plain", False, False)
        for angle in ws.ROTATIONS:
            sensor = ws.sensor_frame(upright, angle)
            self.assertTrue(sensor.flags["C_CONTIGUOUS"])
            back = np.rot90(sensor, -(angle // 90))
            np.testing.assert_array_equal(back, upright)
        with self.assertRaises(ws.StudyError):
            ws.sensor_frame(upright, 45)

    def test_valid_tensor_parses(self):
        values = np.linspace(-1.0, 1.0, ws.DET_TENSOR).astype(">f4")
        tensor = ws.parse_worker_tensor(values.tobytes())
        self.assertEqual(tensor.shape, (ws.DET_SIZE, ws.DET_SIZE, 3))

    def test_malformed_worker_output_fails_closed(self):
        good = np.zeros(ws.DET_TENSOR, dtype=">f4")
        for bad in (b"", b"xyz", good.tobytes()[:-4], good.tobytes() + b"0000"):
            with self.assertRaises(ws.WorkerError):
                ws.parse_worker_tensor(bad)
        for value in (np.nan, np.inf, -np.inf, 1.5, -2.0):
            payload = np.zeros(ws.DET_TENSOR, dtype=">f4")
            payload[7] = value
            with self.assertRaises(ws.WorkerError):
                ws.parse_worker_tensor(payload.tobytes())
        with self.assertRaises(ws.WorkerError):
            ws.parse_worker_tensor("not bytes")


class ThresholdAndGates(unittest.TestCase):
    def test_threshold_boundary(self):
        self.assertTrue(ws.classify_hit(0.5))
        self.assertTrue(ws.classify_hit(np.float32(1.0)))
        self.assertFalse(ws.classify_hit(np.nextafter(0.5, 0.0)))
        self.assertFalse(ws.classify_hit(0.49999))
        self.assertFalse(ws.classify_hit(0.0))
        for bad in (float("nan"), float("inf")):
            with self.assertRaises(ws.StudyError):
                ws.classify_hit(bad)

    def test_clean_report_passes(self):
        self.assertEqual(ws.evaluate_gates(_report()), [])

    def test_public_control_gates(self):
        missed = _report()
        missed["controls"]["public"]["rotations"][2]["hit"] = False
        self.assertIn("public_positive_control", ws.evaluate_gates(missed))
        unlinked = _report()
        unlinked["controls"]["public"]["rotations"][0]["pose_survived"] = False
        self.assertIn("public_positive_control", ws.evaluate_gates(unlinked))
        partial = _report()
        partial["controls"]["public"]["rotations"].pop()
        self.assertIn("public_positive_control", ws.evaluate_gates(partial))

    def test_black_control_gates(self):
        fired = _report()
        fired["controls"]["black"]["rotations"][1]["hit"] = True
        self.assertIn("black_control", ws.evaluate_gates(fired))
        short = _report()
        short["controls"]["black"]["rotations"] = []
        self.assertIn("black_control_incomplete", ws.evaluate_gates(short))

    def test_case_matrix_counts_gate(self):
        self.assertEqual(ws.EXPECTED_CASES, 108)
        short = _report(counts={"planned": 108, "evaluated": 107})
        self.assertIn("incomplete_case_matrix", ws.evaluate_gates(short))
        missing = _report(counts={})
        self.assertIn("incomplete_case_matrix", ws.evaluate_gates(missing))

    def test_duplicate_or_missing_angles_gate(self):
        dup = _report()
        dup["controls"]["black"]["rotations"][0]["angle"] = 90
        self.assertIn("control_angles_incomplete_or_duplicated", ws.evaluate_gates(dup))
        dup_sentinel = _report()
        dup_sentinel["sentinel"]["rotations"][1]["angle"] = 0
        self.assertIn(
            "sentinel_angles_incomplete_or_duplicated", ws.evaluate_gates(dup_sentinel)
        )
        empty = _report(sentinel={"rotations": []})
        self.assertIn("sentinel_angles_incomplete_or_duplicated", ws.evaluate_gates(empty))

    def test_sentinel_hit_inconsistency_gate(self):
        skewed = _report()
        skewed["sentinel"]["rotations"][2]["hit"] = True
        self.assertIn("sentinel_hit_inconsistency", ws.evaluate_gates(skewed))
        skewed["findings"]["sentinel_hits"] = 1
        self.assertEqual(ws.evaluate_gates(skewed), [])

    def test_disagreement_and_worker_failure_gate(self):
        disagreed = _report(disagreements=[{"id": "syn-s11-plain-sh1-norm-a270"}])
        self.assertIn("detector_disagreement", ws.evaluate_gates(disagreed))
        broken = _report(worker_failures=[{"id": "syn-s23-plain-sh0-dim-a270", "error": "exit 1"}])
        self.assertIn("worker_failure", ws.evaluate_gates(broken))

    def test_negative_hits_are_findings_not_gate_failures(self):
        found = _report(
            findings={
                "negative_hits": [{"id": "syn-s37-geometric-sh1-norm-a90", "python_score": 0.73}],
                "count": 1,
                "sentinel_hits": 0,
            }
        )
        self.assertEqual(ws.evaluate_gates(found), [])


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.original = ws._run_study
        self.calls = []

    def tearDown(self):
        ws._run_study = self.original

    def _forbid_study(self):
        def guard():
            self.calls.append("ran")
            raise AssertionError("study must not run")

        ws._run_study = guard

    def test_cli_refuses_anything_but_the_exact_flag(self):
        self._forbid_study()
        for argv in (
            [],
            ["--public"],
            ["--public-or-synth"],
            ["--PUBLIC-OR-SYNTHETIC"],
            [ws.FLAG + "=1"],
            [ws.FLAG, "frame.png"],
            ["frame.png", ws.FLAG],
            [ws.FLAG, ws.FLAG],
        ):
            err = io.StringIO()
            out = io.StringIO()
            with redirect_stderr(err), redirect_stdout(out):
                code = ws.main(argv)
            self.assertEqual(code, 2, argv)
            self.assertEqual(out.getvalue(), "")
            self.assertIn(ws.FLAG, err.getvalue())
        self.assertEqual(self.calls, [])

    def test_exact_flag_runs_and_reports_gate_result(self):
        ws._run_study = lambda: _report()
        out = io.StringIO()
        with redirect_stdout(out):
            code = ws.main([ws.FLAG])
        self.assertEqual(code, 0)
        report = json.loads(out.getvalue())
        self.assertTrue(report["gates"]["passed"])
        self.assertEqual(report["gates"]["failures"], [])

    def test_failed_control_exits_nonzero_but_keeps_the_report(self):
        bad = _report()
        bad["controls"]["black"]["rotations"][0]["hit"] = True
        ws._run_study = lambda: bad
        out = io.StringIO()
        with redirect_stdout(out):
            code = ws.main([ws.FLAG])
        self.assertEqual(code, 2)
        report = json.loads(out.getvalue())
        self.assertFalse(report["gates"]["passed"])
        self.assertIn("black_control", report["gates"]["failures"])

    def test_study_error_is_reported_as_json_and_fails_closed(self):
        def boom():
            raise ws.StudyError("fixture helper is ambiguous")

        ws._run_study = boom
        out = io.StringIO()
        with redirect_stdout(out):
            code = ws.main([ws.FLAG])
        self.assertEqual(code, 2)
        report = json.loads(out.getvalue())
        self.assertEqual(report["status"], "error")
        self.assertFalse(report["gates"]["passed"])


if __name__ == "__main__":
    unittest.main()
