"""Pure-logic tests for wall_sweep. No model, worker, or LiteRT runtime is touched.

The worker gate is exercised against the real measurement.wall_study constants with a
stubbed _sweep, so the detector and LiteRT are never imported here.
"""

import contextlib
import io
import json
import unittest

from measurement import wall_study as ws
from measurement import wall_sweep as sweep


class RankingTests(unittest.TestCase):
    def test_ranking_is_peak_descending_then_seed_ascending(self):
        peaks = [(3, 0.10), (1, 0.30), (2, 0.30), (4, 0.05)]
        chosen, truncated, wanted = sweep.select_candidates(peaks, top_n=3)
        self.assertEqual([seed for seed, _ in chosen], [1, 2, 3])
        self.assertEqual((truncated, wanted), (False, 3))

    def test_all_at_or_above_threshold_are_kept_beyond_top_n(self):
        peaks = [(i, 0.9) for i in range(1, 8)] + [(99, 0.01)]
        chosen, truncated, wanted = sweep.select_candidates(peaks, top_n=2)
        self.assertEqual([seed for seed, _ in chosen], list(range(1, 8)))
        self.assertEqual((truncated, wanted), (False, 7))

    def test_truncation_is_flagged_and_capped(self):
        peaks = [(i, 0.6) for i in range(20)]
        chosen, truncated, wanted = sweep.select_candidates(peaks, cap=16)
        self.assertEqual(len(chosen), 16)
        self.assertIs(truncated, True)
        self.assertEqual(wanted, 20)

    def test_empty_and_duplicate_inputs_raise(self):
        with self.assertRaises(sweep.SweepError):
            sweep.select_candidates([])
        with self.assertRaises(sweep.SweepError):
            sweep.select_candidates([(1, 0.1), (1, 0.2)])


class ScoreBoundsTests(unittest.TestCase):
    def test_threshold_is_inclusive_at_exactly_half(self):
        self.assertIs(sweep.screen_hit(0.5), True)
        self.assertIs(sweep.screen_hit(0.499999), False)

    def test_invalid_scores_raise(self):
        for bad in (float("nan"), float("inf"), float("-inf"), "0.7", None, True):
            with self.subTest(bad=bad), self.assertRaises(sweep.SweepError):
                sweep.select_candidates([(1, bad)])

    def test_scores_outside_the_unit_interval_raise(self):
        for bad in (-0.000001, -1.0, 1.000001, 2.0, 255.0):
            with self.subTest(bad=bad), self.assertRaises(sweep.SweepError):
                sweep.select_candidates([(1, bad)])

    def test_unit_interval_endpoints_are_accepted(self):
        chosen, truncated, wanted = sweep.select_candidates([(1, 0.0), (2, 1.0)])
        self.assertEqual(chosen, [(2, 1.0), (1, 0.0)])
        self.assertEqual((truncated, wanted), (False, 2))

    def test_screen_hit_rejects_scores_outside_the_unit_interval(self):
        for bad in (1.5, -0.5, 7.25):
            with self.subTest(bad=bad), self.assertRaises(sweep.SweepError):
                sweep.screen_hit(bad)

    def test_screen_hit_accepts_both_endpoints(self):
        self.assertIs(sweep.screen_hit(1.0), True)
        self.assertIs(sweep.screen_hit(0.0), False)


class ReplayMismatchTests(unittest.TestCase):
    def test_rank_replay_mismatch_detects_screen_vs_replay_flip(self):
        self.assertEqual(
            sweep.rank_replay_mismatches({7: 0.61, 8: 0.2}, {7: True, 8: False}), []
        )
        self.assertEqual(
            sweep.rank_replay_mismatches({7: 0.61, 8: 0.2}, {7: False, 8: True}), [7, 8]
        )
        with self.assertRaises(sweep.SweepError):
            sweep.rank_replay_mismatches({7: 0.61}, {8: True})


class FlagGateTests(unittest.TestCase):
    def test_flag_gate_rejects_missing_or_extra_args(self):
        sweep.require_flag("--ok", ["--ok"])
        for argv in ([], ["--ok", "extra"], ["--other"]):
            with self.subTest(argv=argv), self.assertRaises(sweep.SweepError):
                sweep.require_flag("--ok", argv)

    def test_flag_gate_does_not_echo_the_provided_arguments(self):
        secret = "/tmp/op-capture/empty-scene-2026-12-15.png"
        with self.assertRaises(sweep.SweepError) as ctx:
            sweep.require_flag("--ok", ["--ok", secret, "--verbose"])
        message = str(ctx.exception)
        self.assertIn("--ok", message)
        self.assertNotIn(secret, message)
        self.assertNotIn("op-capture", message)
        self.assertNotIn("--verbose", message)


class WorkerGateTests(unittest.TestCase):
    """run() must turn study/worker failures into a neutral SweepError and fail closed."""

    FLAG = ws.FLAG

    def setUp(self):
        self.fake = ws
        self._real_sweep = sweep._sweep

    def tearDown(self):
        sweep._sweep = self._real_sweep

    def _raise(self, exc):
        def stub(ws):
            raise exc

        sweep._sweep = stub

    def test_worker_error_becomes_a_neutral_sweep_error(self):
        self._raise(self.fake.WorkerError("/var/run/pose-worker-7.sock died, pid 4411"))
        with self.assertRaises(sweep.SweepError) as ctx:
            sweep.run([self.FLAG])
        message = str(ctx.exception)
        self.assertIn("WorkerError", message)
        self.assertNotIn("pose-worker-7.sock", message)
        self.assertNotIn("4411", message)

    def test_study_error_is_also_gated(self):
        self._raise(self.fake.StudyError("contract drift in /opt/study/matrix.json"))
        with self.assertRaises(sweep.SweepError) as ctx:
            sweep.run([self.FLAG])
        self.assertIn("StudyError", str(ctx.exception))
        self.assertNotIn("matrix.json", str(ctx.exception))

    def test_sweep_error_from_the_body_is_not_rewrapped(self):
        self._raise(sweep.SweepError("public fixture is not a BGR frame"))
        with self.assertRaises(sweep.SweepError) as ctx:
            sweep.run([self.FLAG])
        self.assertEqual(str(ctx.exception), "public fixture is not a BGR frame")

    def test_unrelated_exceptions_still_propagate(self):
        # Deliberate: the gate is narrow so real defects are not masked as worker noise.
        self._raise(ValueError("shape mismatch"))
        with self.assertRaises(ValueError):
            sweep.run([self.FLAG])

    def test_main_reports_a_gated_worker_error_as_exit_two(self):
        self._raise(self.fake.WorkerError("/var/run/pose-worker-7.sock died"))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = sweep.main([self.FLAG])
        self.assertEqual(code, 2)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["study"], "wall_sweep_exploratory")
        self.assertIn("WorkerError", payload["error"])
        self.assertNotIn("pose-worker-7.sock", buf.getvalue())

    def test_main_does_not_echo_argv_on_an_invalid_flag(self):
        secret = "/tmp/op-capture/empty-scene-2026-12-15.png"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = sweep.main([self.FLAG, secret])
        self.assertEqual(code, 2)
        payload = json.loads(buf.getvalue())
        self.assertNotIn(secret, payload["error"])
        self.assertNotIn("op-capture", buf.getvalue())

    def test_main_returns_the_sweep_exit_code_on_success(self):
        sweep._sweep = lambda ws: ({"study": "wall_sweep_exploratory"}, 1)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = sweep.main([self.FLAG])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(buf.getvalue())["study"], "wall_sweep_exploratory")


if __name__ == "__main__":
    unittest.main()
