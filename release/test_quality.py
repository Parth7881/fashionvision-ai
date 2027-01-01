"""Counterexamples for exact discovery, process failures and signed approval."""

import contextlib
import io
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import approval
import catalogue
import pipeline
import quality
import test_approval


class Discovery(unittest.TestCase):
    def test_exact_case_set(self):
        self.assertEqual(
            {k: len(v) for k, v in quality.manifest().items()},
            {
                "test_registered": 19,
                "test_try_on": 23,
                "test_outfit_service": 15,
                "test_staff_setup": 7,
                "test_receiving": 11,
            },
        )

    def test_missing_replaced_or_duplicate(self):
        case = unittest.FunctionTestCase(lambda: None)
        for tests in [[], [case, case], [case]]:
            with self.subTest(tests=tests), self.assertRaisesRegex(ValueError, "IDs"):
                quality.execute(unittest.TestSuite(tests), ["required"])

    def test_skips_expected_failures_and_errors_are_not_passes(self):
        class Sample(unittest.TestCase):
            def test_skip(self):
                self.skipTest("missing")

            @unittest.expectedFailure
            def test_expected(self):
                self.fail()

            def test_error(self):
                raise RuntimeError()

            def test_fail(self):
                self.fail()

            def test_ok(self):
                pass

        with contextlib.redirect_stderr(io.StringIO()):
            for case in unittest.defaultTestLoader.loadTestsFromTestCase(Sample):
                names = [case.id()]
                suite = unittest.TestSuite([case])
                if case.id().endswith("test_ok"):
                    self.assertEqual(
                        quality.execute(suite, names), quality.summary(names)
                    )
                else:
                    with self.subTest(case=case.id()), self.assertRaises(ValueError):
                        quality.execute(suite, names)

    def test_child_must_finish_and_write_exact_receipt(self):
        for error in [
            subprocess.CalledProcessError(1, "worker"),
            subprocess.TimeoutExpired("worker", 1),
        ]:
            with (
                patch.object(quality.subprocess, "run", side_effect=error) as run,
                self.assertRaises(type(error)),
            ):
                quality.run()
            run.assert_called_once()

        def wrong(cmd, **kw):
            Path(cmd[-1]).write_bytes(b"{}")

        with (
            patch.object(quality.subprocess, "run", side_effect=wrong),
            self.assertRaisesRegex(ValueError, "receipt"),
        ):
            quality.run()

    def test_mutation_during_tests(self):
        expected = quality.expected()

        def complete(cmd, **kw):
            Path(cmd[-1]).write_bytes(catalogue.encode(expected[cmd[-2]]))

        with (
            patch.object(quality.subprocess, "run", side_effect=complete) as run,
            patch.object(quality, "inputs", side_effect=["before", "after"]),
            self.assertRaisesRegex(ValueError, "changed"),
        ):
            quality.run()
        self.assertEqual(run.call_count, 5)


class Managed(unittest.TestCase):
    def setUp(self):
        gate = test_approval.Gate()
        gate.setUp()
        self.addCleanup(gate.doCleanups)
        self.gate = gate

    def test_failure_before_publication(self):
        args = self.gate.args
        with (
            patch.object(pipeline, "baseline") as baseline,
            patch.object(pipeline, "contracts") as contracts,
            patch.object(quality, "run", side_effect=ValueError("failed")),
            patch.object(approval, "inspect") as inspect,
            self.assertRaisesRegex(ValueError, "failed"),
        ):
            approval.run(args)
        baseline.assert_called_once()
        contracts.assert_called_once()
        inspect.assert_not_called()
        self.assertFalse(args.evidence.exists())
        self.assertEqual(catalogue.read(args.state), approval.INITIAL)

    def test_even_signed_incomplete_results_fail(self):
        gate = self.gate
        args = gate.args
        args.action = "record"
        args.evidence.mkdir()
        target = approval.transition(gate.p, approval.INITIAL, test_approval.BASE)
        valid = approval.proof(
            gate.p, gate.now - 1, gate.now, approval.gate_inputs(), quality.expected()
        )
        suites = valid["suites"]
        for bad in (
            {"started": gate.p["notBefore"] - 1},
            {"finished": gate.now + 600},
            {"profile": "recheck-existing"},
            {"inputs": "a" * 64},
            {"policy": "0" * 64},
            {"baseline": "failed"},
            {"contracts": "skipped"},
            {"suites": dict(list(suites.items())[1:])},
            {
                "suites": dict(
                    suites, test_registered=dict(suites["test_registered"], passed=18)
                )
            },
            {
                "suites": dict(
                    suites, test_try_on=dict(suites["test_try_on"], cases="9" * 64)
                )
            },
        ):
            docs = approval.documents(gate.p, target, valid | bad)
            for name, key in zip([approval.DOC, approval.REVIEW], gate.keys):
                (args.evidence / name).write_bytes(docs[name])
                (args.evidence / (name + ".sig")).write_bytes(key.sign(docs[name]))
            with (
                self.subTest(fields=list(bad)),
                patch.object(approval, "inspect") as inspect,
                self.assertRaises(ValueError),
            ):
                approval.run(args)
            inspect.assert_not_called()
            self.assertEqual(catalogue.read(args.state), approval.INITIAL)

    def test_changed_inputs_after_review(self):
        self.gate.signed()
        with (
            patch.object(approval, "gate_inputs", return_value="9" * 64),
            patch.object(approval, "inspect") as inspect,
            self.assertRaisesRegex(ValueError, "stale"),
        ):
            approval.run(self.gate.args)
        inspect.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
