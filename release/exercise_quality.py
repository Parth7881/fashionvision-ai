"""Run the actual managed quality lane with isolated identities and stubbed binaries."""

import json
import unittest
from unittest.mock import patch

import approval
import catalogue
import test_approval


class ManagedChecks(unittest.TestCase):
    def test_full_quality_then_review(self):
        gate = test_approval.Gate()
        gate.setUp()
        self.addCleanup(gate.doCleanups)
        args = gate.args
        # Fixtures have no signed installers. The normal inspector is tested separately.
        with patch.object(approval, "inspect") as inspector:
            approval.run(args)
            statement = json.loads((args.evidence / approval.DOC).read_bytes())
            proof = statement["predicate"]["quality"]
            self.assertEqual(sum(s["passed"] for s in proof["suites"].values()), 75)
            self.assertEqual(proof["policy"], args.pin)
            for name, key in zip([approval.DOC, approval.REVIEW], gate.keys):
                raw = (args.evidence / name).read_bytes()
                (args.evidence / (name + ".sig")).write_bytes(key.sign(raw))
            args.action = "verify"
            approval.run(args)
            self.assertEqual(catalogue.read(args.state), approval.INITIAL)
            self.assertEqual(inspector.call_count, 2)
            print(
                "Verified disposable approval, real managed checks", json.dumps(proof)
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
