"""Executable examples of the target contract. No live worker or ledger."""
import itertools
import re
import unittest
from dataclasses import dataclass
from unittest.mock import mock_open, patch


from production.analyze import HERE, ROOT, report, slots


@dataclass
class Render:
    revision: int = 1
    epoch: int = 1
    fence: int = 1
    deadline: int = 30
    state: str = "queued"
    calls: int = 0

    def dispatch(self, now):
        if self.state == "queued" and now < self.deadline:
            self.calls += 1
            self.state = "unknown"
            return self.revision, self.epoch, self.fence

    def complete(self, ticket, now, approved):
        if (self.state == "unknown" and ticket == (self.revision, self.epoch, self.fence)
                and now < self.deadline and approved):
            self.state = "ready"
            return True
        return False

    def read(self, viewer, shared, bound, saved, *, now, expires):
        return self.state == "ready" and now < expires and {
            "device": shared, "guest": bound, "owner": saved
        }.get(viewer, False)

    def revoke(self):
        self.epoch += 1
        self.state = "revoked"


def apply_bundle(scope, current, event):
    branch, cursor, deltas = event
    seq, quantity = current
    if branch != scope:
        raise PermissionError
    if cursor <= seq:
        return current
    if cursor != seq + 1:
        raise LookupError("snapshot required")
    for delta in deltas:
        quantity += delta
        if quantity < 0:
            raise ValueError("quarantine")
    return cursor, quantity


class MasterDesign(unittest.TestCase):
    def test_no_redispatch_when_ack_lost(self):
        job = Render()
        ticket = job.dispatch(0)
        self.assertIsNone(job.dispatch(1))
        self.assertEqual(job.calls, 1)
        self.assertTrue(job.complete(ticket, 2, True))
        self.assertFalse(job.complete(ticket, 3, True))

    def test_stale_or_rejected_output(self):
        for field in ["revision", "epoch", "fence", "deadline", "quality"]:
            with self.subTest(field=field):
                job = Render()
                ticket = job.dispatch(0)
                if field in ("revision", "epoch", "fence"):
                    setattr(job, field, 2)
                self.assertFalse(job.complete(ticket, 30 if field == "deadline" else 1, field != "quality"))

    def test_revoke_is_terminal_in_both_orders(self):
        for order in itertools.permutations(("complete", "revoke")):
            job = Render()
            ticket = job.dispatch(1)
            for event in order:
                if event == "complete":
                    job.complete(ticket, 2, True)
                else:
                    job.revoke()
            self.assertEqual(job.state, "revoked")
            self.assertFalse(job.read("owner", True, True, True, now=3, expires=600))
            self.assertIsNone(job.dispatch(4))

    def test_purpose_grants_are_independent(self):
        job = Render()
        self.assertTrue(job.complete(job.dispatch(0), 1, True))
        for flags in itertools.product([False, True], repeat=3):
            got = [job.read(role, *flags, now=3, expires=600) for role in ["device", "guest", "owner", "staff"]]
            self.assertEqual(got, [*flags, False])

    def test_ready_image_does_not_extend_grant(self):
        job = Render()
        self.assertTrue(job.complete(job.dispatch(0), 3, True))
        for now in (599, 600, 601):
            self.assertEqual(job.read("guest", False, True, False, now=now, expires=600), now < 600)

    def test_cursor_replay_and_gap(self):
        event = ("A", 1, [1, 1])
        value = apply_bundle("A", (0, 0), event)
        self.assertEqual(value, (1, 2))
        self.assertEqual(apply_bundle("A", value, event), value)
        with self.assertRaises(LookupError):
            apply_bundle("A", value, ("A", 3, [1]))
        with self.assertRaises(PermissionError):
            apply_bundle("B", value, event)
        with self.assertRaises(ValueError):
            apply_bundle("A", value, ("A", 2, [-1, -2]))
        self.assertEqual(value, (1, 2))

    def test_cost_scenario_units(self):
        self.assertEqual(slots(10, 1, .5, 1, 12, .7)[1], 2)
        self.assertEqual(slots(10, 1, .5, 10, 12, .7)[1], 15)
        self.assertEqual(slots(5, 1, 0, 1, 12, .7), (0, 0))
        with self.assertRaises(ValueError):
            slots(10, 1, 1.2, 1, 12, .7)

    def test_evidence_drift(self):
        self.assertEqual(report(), (HERE / "EVIDENCE.md").read_text(encoding="utf-8"))

    def test_missing_readme_cannot_refresh_evidence(self):
        csv_path = HERE / "readmes.csv"
        rows = csv_path.read_text(encoding="utf-8-sig").splitlines(keepends=True)
        original = type(csv_path).open
        truncated = mock_open(read_data="".join(rows[:-1]))

        def isolated(path, *args, **kwargs):
            if path == csv_path:
                return truncated()
            return original(path, *args, **kwargs)

        with patch.object(type(csv_path), "open", isolated):
            with self.assertRaisesRegex(ValueError, "new or missing repositories"):
                report()

    def test_eight_gates_and_owners(self):
        for name in ("GATES.md", "README.md"):
            text = (HERE / name).read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"^\| (\d) \|", text, re.M), list("12345678"))

    def test_baseline_links(self):
        for page in HERE.glob("*.md"):
            for href in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                if href.startswith("https://"):
                    continue
                target = (page.parent / href.split("#")[0]).resolve()
                self.assertTrue(target.is_relative_to(ROOT) and target.is_file(), str(target))


if __name__ == "__main__":
    unittest.main()
