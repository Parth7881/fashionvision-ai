"""Executable /v2 design examples. Run with python -B architecture/test_handoff_design.py.

One fitting, serialized events and integer server seconds. Object identity stands
for opaque credentials and server-side bindings. No production code, network,
browser, database, cryptography, authentication or concurrent execution.
"""

import unittest
from dataclasses import dataclass
from uuid import uuid4


@dataclass
class Issue:
    revision: int
    expires: int
    state: str = "issued"
    key: object = None
    binding: object = None
    reservation: object = None
    deadline: int = 0
    owner: str | None = None
    looks: tuple = ()
    note: str = ""


class Fitting:
    def __init__(self):
        self.phone = object()
        self.active = True
        self.revision = 1
        self.current = None
        self.issues = {}
        self.requests = {}
        self.saved = {}
        # Already consented preview references. No raw capture or public URL.
        self.looks = tuple((rank, f"sku-{rank}", f"preview-{rank}") for rank in range(1, 11))

    def issue(self, now, request):
        if not self.active:
            return None
        prior = self.requests.get(request)
        if prior:
            return prior if prior == self.current else None
        old = self.issues.get(self.current)
        if old:
            if old.state in ("saved", "deleted"):
                return None
            if old.state in ("reserved", "approved") and now < old.deadline:
                return None
            old.state = "revoked"
        self.current = uuid4()
        self.requests[request] = self.current
        self.issues[self.current] = Issue(self.revision, now + 60, looks=self.looks)
        return self.current

    @staticmethod
    def preview(_token):
        return "public landing page"

    def reserve(self, now, token, key):
        row = self.issues.get(token)
        if not row or token != self.current or not key:
            return None
        if row.state == "issued" and now < row.expires and self.active:
            row.state = "reserved"
            row.key = key
            row.binding, row.reservation = object(), object()
            row.deadline = now + 600
        if (
            row.state in ("reserved", "approved")
            and row.key == key
            and now < row.deadline
        ):
            return row.binding, row.reservation, row.deadline
        return None

    def decide(self, now, phone, token, reservation, *, approve):
        # A human compares both screens. The display code gives no authority.
        row = self.issues.get(token)
        if (
            not self.active
            or phone is not self.phone
            or token != self.current
            or not row
            or row.state not in ("reserved", "approved")
            or row.reservation is not reservation
            or now >= row.deadline
        ):
            return False
        row.state = "approved" if approve else "revoked"
        return True

    def close(self, *, revise):
        if not self.active:
            return
        row = self.issues.get(self.current)
        if row and (
            row.state in ("issued", "reserved") or (revise and row.state == "approved")
        ):
            row.state = "revoked"
        if revise:
            self.revision += 1
            self.current = None
        else:
            self.active = False

    def guest(self, now, binding):
        # Resolve the sole current handoff from the server-side cookie.
        row = self.issues.get(self.current)
        if (row and row.state == "approved" and binding is not None
                and binding is row.binding and now < row.deadline):
            return row.looks
        return None

    def annotate(self, shortlist, verified_shopper, note):
        if self.reopen(shortlist, verified_shopper) is None:
            return False
        self.saved[shortlist].note = note
        return True

    def save(self, now, token, binding, verified_shopper, confirmed_for):
        row = self.issues.get(token)
        if (
            not row
            or row.state not in ("approved", "saved")
            or now >= row.deadline
            or binding is not row.binding
            or not verified_shopper
            or confirmed_for != verified_shopper
            or row.owner not in (None, verified_shopper)
        ):
            return None
        row.owner = verified_shopper
        row.state = "saved"
        # One shortlist per revision in this fixture. The durable account
        # identifier is independent of both the token and browser binding.
        self.saved[row.revision] = row
        return row.revision

    def reopen(self, shortlist, verified_shopper):
        row = self.saved.get(shortlist)
        if row and row.state == "saved" and verified_shopper == row.owner:
            return row.revision
        return None

    def delete(self, shortlist, verified_shopper):
        if self.reopen(shortlist, verified_shopper) is None:
            return False
        self.saved.pop(shortlist).state = "deleted"
        return True


class Browser:
    """Server session scoped to this browser. Every identity change rotates it."""

    def __init__(self):
        self.authenticate(None)

    def authenticate(self, verified_subject):
        self.subject = verified_subject
        self.epoch = object()
        self.opted_in = None

    def remember(self, confirmed_for):
        if self.subject and self.subject == confirmed_for:
            self.opted_in = self.subject

    def on_approval(self, fitting, now, token, binding, epoch):
        if epoch is not self.epoch or not self.opted_in:
            return None
        return fitting.save(now, token, binding, self.subject, self.opted_in)


class HandoffDesign(unittest.TestCase):
    def setUp(self):
        self.f = Fitting()
        self.token = self.f.issue(0, "issue-a")
        self.key = uuid4()

    def approve(self):
        binding, reservation, _ = self.f.reserve(1, self.token, self.key)
        self.assertTrue(
            self.f.decide(2, self.f.phone, self.token, reservation, approve=True)
        )
        return binding

    def test_guest_sees_exact_frozen_looks_only_after_approval(self):
        original = self.f.looks
        self.f.looks = ()  # A subsequent catalogue change cannot rerank the visit.
        binding, _, _ = self.f.reserve(1, self.token, self.key)
        self.assertIsNone(self.f.guest(1, binding))
        self.approve()
        self.assertIsNone(self.f.guest(3, self.token))
        self.assertIsNone(self.f.guest(3, object()))
        self.assertEqual(self.f.guest(3, binding), original)
        self.assertEqual(len(original), 10)
        self.f.close(revise=False)
        self.assertEqual(self.f.guest(600, binding), original)
        self.assertIsNone(self.f.guest(601, binding))
        self.assertFalse(self.f.saved)

    def test_revision_ends_guest_access(self):
        binding = self.approve()
        self.f.close(revise=True)
        self.assertIsNone(self.f.guest(3, binding))

    def test_opt_in_saves_each_approved_scan_once_and_retires_guest(self):
        b = Browser()
        binding = self.approve()
        b.authenticate("A")
        b.remember("B")
        self.assertIsNone(b.on_approval(self.f, 3, self.token, binding, b.epoch))
        b.remember("A")
        for _ in range(2):
            self.assertEqual(b.on_approval(self.f, 4, self.token, binding, b.epoch), 1)
        self.assertEqual(len(self.f.saved), 1)
        self.assertIsNone(self.f.guest(5, binding))
        self.assertFalse(self.f.annotate(1, "B", "other"))
        self.assertTrue(self.f.annotate(1, "A", "Occasion shortlist"))
        self.assertEqual(self.f.saved[1].looks, self.f.looks)
        self.assertTrue(self.f.delete(1, "A"))
        self.assertIsNone(b.on_approval(self.f, 6, self.token, binding, b.epoch))
        another = Fitting()
        token = another.issue(7, "second")
        cookie, reservation, _ = another.reserve(8, token, uuid4())
        self.assertIsNone(b.on_approval(another, 9, token, cookie, b.epoch))
        another.decide(10, another.phone, token, reservation, approve=True)
        self.assertEqual(b.on_approval(another, 11, token, cookie, b.epoch), 1)
        self.assertEqual(another.saved[1].owner, "A")

    def test_session_change_cancels_pending_autosave(self):
        b = Browser()
        binding = self.approve()
        b.authenticate("A")
        b.remember("A")
        old = b.epoch
        for user in (None, "B", "A"):
            b.authenticate(user)
            self.assertIsNone(b.on_approval(self.f, 3, self.token, binding, b.epoch))
            b.remember(user)
            self.assertIsNone(b.on_approval(self.f, 3, self.token, binding, old))
        self.assertFalse(self.f.saved)

    def test_open_and_issue_retries_never_renew_or_consume(self):
        self.assertEqual(self.f.preview(self.token), self.f.preview(None))
        self.assertEqual(self.f.issues[self.token].state, "issued")
        self.assertEqual(self.f.issue(59, "issue-a"), self.token)
        self.assertIsNone(self.f.reserve(60, self.token, self.key))

    def test_first_browser_wins_in_either_serial_order(self):
        for first, second in ((self.key, uuid4()), (uuid4(), self.key)):
            f = Fitting()
            token = f.issue(0, "issue")
            original = f.reserve(59, token, first)
            self.assertIsNone(f.reserve(59, token, second))
            self.assertEqual(original[2], 659)
            self.assertEqual(f.reserve(658, token, first), original)
            self.assertIsNone(f.reserve(659, token, first))
            self.assertFalse(f.decide(659, f.phone, token, original[1], approve=True))

    def test_wrong_scanner_recovery_and_stale_approval(self):
        f, t = self.f, self.token
        wrong, old, _ = f.reserve(1, t, uuid4())
        self.assertIsNone(f.issue(2, "automatic"))
        self.assertIsNone(f.save(2, t, wrong, "B", "B"))
        self.assertTrue(f.decide(3, f.phone, t, old, approve=False))
        new = f.issue(4, "replace")
        self.assertNotEqual(t, new)
        binding, reservation, _ = f.reserve(5, new, self.key)
        self.assertFalse(f.decide(6, f.phone, t, old, approve=True))
        self.assertFalse(f.decide(6, f.phone, new, old, approve=True))
        self.assertFalse(f.decide(6, object(), new, reservation, approve=True))
        self.assertTrue(f.decide(7, f.phone, new, reservation, approve=True))
        self.assertIsNone(f.save(8, new, wrong, "B", "B"))
        self.assertEqual(f.save(8, new, binding, "A", "A"), 1)

    def test_reissue_before_scan_invalidates_original(self):
        new = self.f.issue(2, "issue-b")
        self.assertIsNone(self.f.reserve(3, self.token, self.key))
        self.assertIsNone(self.f.issue(4, "issue-a"))
        self.assertIsNotNone(self.f.reserve(5, new, uuid4()))

    def test_finish_before_approval(self):
        f, t = self.f, self.token
        binding, reservation, _ = f.reserve(1, t, self.key)
        f.close(revise=False)
        self.assertFalse(f.decide(2, f.phone, t, reservation, approve=True))
        self.assertIsNone(f.reserve(3, t, self.key))
        self.assertIsNone(f.save(4, t, binding, "A", "A"))

    def test_approval_before_finish_preserves_original_deadline(self):
        f, t, binding = self.f, self.token, self.approve()
        self.assertIsNone(f.issue(3, "automatic"))
        f.close(revise=False)
        self.assertIsNone(f.save(4, t, binding, None, None))
        self.assertIsNone(f.save(5, t, binding, "A", None))
        self.assertIsNone(f.save(6, t, binding, "B", "A"))
        self.assertEqual(f.save(599, t, binding, "A", "A"), 1)
        self.assertEqual(f.save(600, t, binding, "A", "A"), 1)
        self.assertIsNone(f.save(600, t, binding, "B", "B"))
        self.assertIsNone(f.save(601, t, binding, "A", "A"))
        self.assertEqual(len(f.saved), 1)
        self.assertIsNone(f.reopen(t, "A"))
        self.assertIsNone(f.reopen(1, "B"))
        self.assertEqual(f.reopen(1, "A"), 1)

    def test_expired_approval_cannot_create_first_save(self):
        binding = self.approve()
        self.f.close(revise=False)
        self.assertIsNone(self.f.save(601, self.token, binding, "A", "A"))

    def test_revision_revokes_reserved_and_finish_revokes_unscanned(self):
        f, t = self.f, self.token
        _, reservation, _ = f.reserve(1, t, self.key)
        f.close(revise=True)
        self.assertIsNone(f.reserve(2, t, self.key))
        self.assertFalse(f.decide(3, f.phone, t, reservation, approve=True))
        new = f.issue(4, "new")
        self.assertEqual(f.issues[new].revision, 2)
        f.close(revise=False)
        self.assertIsNone(f.reserve(5, new, uuid4()))

    def test_reject_or_revise_before_save(self):
        for revise in (True, False):
            f = Fitting()
            t = f.issue(0, "issue")
            binding, reservation, _ = f.reserve(1, t, uuid4())
            self.assertTrue(f.decide(2, f.phone, t, reservation, approve=True))
            if revise:
                f.close(revise=True)
            else:
                self.assertTrue(f.decide(3, f.phone, t, reservation, approve=False))
            self.assertIsNone(f.save(4, t, binding, "A", "A"))

    def test_save_before_revision_then_deletion_beats_late_retry(self):
        f, t, binding = self.f, self.token, self.approve()
        self.assertEqual(f.save(3, t, binding, "A", "A"), 1)
        f.close(revise=True)
        self.assertNotEqual(f.issue(4, "new"), t)
        self.assertEqual(f.reopen(1, "A"), 1)
        self.assertFalse(f.delete(1, "B"))
        self.assertTrue(f.delete(1, "A"))
        self.assertIsNone(f.save(5, t, binding, "A", "A"))
        self.assertIsNone(f.reopen(1, "A"))


if __name__ == "__main__":
    unittest.main()
