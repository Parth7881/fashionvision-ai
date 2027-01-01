"""Disposable identities, stores and concurrent invitations."""

import secrets
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).parent / ".deps"))
import psycopg
import test_api
from fashion_api.main import create_app


class Setup(test_api.ApiChecks):
    def setUp(self):
        super().setUp()
        config = self.staff_issuer()
        self.disabled = self.app
        self.app = create_app(
            self.db,
            secrets.token_bytes(32),
            config,
            staff_desktop=True,
            staff_setup=True,
        )
        self.recipient = uuid4()
        self.proof = self.staff_jwt(self.recipient)
        self.owner, sub = self.staff_link()
        self.owner_subject = sub
        self.owner_proof = self.staff_jwt(sub)
        self.token = self.select(self.owner_proof, self.shop)

    def select(self, proof, shop):
        return self.call(
            proof, "/sessions/select-store", {"store_id": str(shop)}, version=2
        ).json()["access_token"]

    def setup_call(self, actor, path, body=None, status=200):
        return self.call(actor, "/setup/" + path, body, status, version=2)

    def authorize(self, approval=None):
        with psycopg.connect(**self.admin) as c:
            c.execute("SET LOCAL ROLE fv_setup")
            return str(
                c.execute(
                    "SELECT fv.approve_branch(%s,%s,%s,'First branch')",
                    (approval or uuid4(), self.issuer, self.recipient),
                ).fetchone()[0]
            )

    def test_operator_scope_and_replay(self):
        approval = self.authorize()
        self.assertEqual(self.authorize(approval), approval)
        with psycopg.connect(**self.admin) as c:
            c.execute("SET LOCAL ROLE fv_backend")
            with (
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
                c.transaction(),
            ):
                c.execute(
                    "SELECT fv.approve_branch(%s,%s,%s,'Other')",
                    (uuid4(), self.issuer, uuid4()),
                )
            c.execute("SET LOCAL ROLE fv_setup")
            with (
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
                c.transaction(),
            ):
                c.execute("SELECT * FROM fv.staff_link")
            self.assertTrue(
                c.execute("SELECT fv.withdraw_branch(%s)", (approval,)).fetchone()[0]
            )
        self.setup_call(self.proof, "accept", {"id": approval}, 409)
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            self.authorize(approval)

    def invite(self):
        return self.setup_call(
            self.token, "invite", {"recipient": str(self.recipient), "role": "cashier"}
        ).json()[0]["id"]

    def test_permissions(self):
        self.assertNotIn("/v2/setup/accept", self.disabled.openapi()["paths"])
        self.setup_call(None, "inbox", status=401)
        self.setup_call(self.token, "inbox", status=401)
        self.setup_call(self.proof, "offers", status=401)
        self.setup_call("acash", "offers", status=403)
        self.setup_call("a0", "offers", status=403)
        self.setup_call(
            self.token,
            "invite",
            {"recipient": str(self.recipient), "role": "owner"},
            422,
        )
        self.setup_call(
            self.proof, "accept", {"id": str(uuid4()), "branch": str(self.shop)}, 422
        )
        self.assertEqual(
            self.setup_call(self.proof, "inbox").json(),
            {"staff_id": str(self.recipient), "offers": [], "branches": []},
        )
        self.call(self.proof, "/memberships", status=403, version=2)
        with psycopg.connect(**self.admin) as c:
            c.execute("SET LOCAL ROLE fv_backend")
            with (
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
                c.transaction(),
            ):
                c.execute("SELECT * FROM fv.staff_offer")
            with (
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
                c.transaction(),
            ):
                c.execute("INSERT INTO fv.staff_offer DEFAULT VALUES")

    def test_atomic_first_branch(self):
        body = {"id": self.authorize()}
        self.setup_call(self.owner_proof, "accept", body, 409)
        self.assertEqual(
            self.setup_call(self.proof, "inbox").json()["offers"][0]["role"], "owner"
        )
        with ThreadPoolExecutor(max_workers=2) as pool:
            runs = list(
                pool.map(
                    lambda _: (
                        self.setup_call(self.proof, "accept", body, None).status_code
                    ),
                    range(2),
                )
            )
        self.assertEqual(sorted(runs), [200, 409])
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            self.authorize(body["id"])
        state = self.setup_call(self.proof, "inbox").json()
        self.assertEqual(state["offers"], [])
        self.assertEqual(len(state["branches"]), 1)
        row = state["branches"][0]
        self.assertEqual((row["staff_role"], row["name"]), ("owner", "First branch"))
        self.select(self.proof, row["store_id"])
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM fv.store WHERE name='First branch'"
                ).fetchone()[0],
                1,
            )

    def test_invite_redeem(self):
        body = {"id": self.invite()}
        self.setup_call(
            self.token,
            "invite",
            {"recipient": str(self.recipient), "role": "catalogue_editor"},
            409,
        )
        self.setup_call(self.owner_proof, "accept", body, 409)
        self.setup_call(self.proof, "accept", body)
        self.setup_call(self.proof, "accept", body, 409)
        self.assertEqual(self.setup_call(self.token, "offers").json(), [])
        cashier = self.select(self.proof, self.shop)
        self.setup_call(cashier, "offers", status=403)
        self.call(
            self.proof,
            "/sessions/select-store",
            {"store_id": str(self.other)},
            403,
            version=2,
        )
        self.setup_call(
            self.token,
            "invite",
            {"recipient": str(self.recipient), "role": "catalogue_editor"},
            409,
        )

    def test_cancel_and_expiry(self):
        body = {"id": self.invite()}
        _, other_sub = self.staff_link(shop=self.other)
        other = self.select(self.staff_jwt(other_sub), self.other)
        self.setup_call(other, "cancel", body, 409)
        self.setup_call(self.token, "cancel", body)
        self.setup_call(self.proof, "accept", body, 409)
        body = {"id": self.invite()}
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.staff_offer SET expires_at=now()-interval '1 second' WHERE id=%s",
                (body["id"],),
            )
        self.setup_call(self.proof, "accept", body, 403)
        self.assertEqual(self.setup_call(self.proof, "inbox").json()["offers"], [])
        self.call(self.proof, "/memberships", status=403, version=2)
        self.assertNotEqual(body["id"], self.invite())

    def test_withdrawn_authority(self):
        body = {"id": self.invite()}
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET revoked_at=now() WHERE account_id=%s",
                (self.owner,),
            )
        self.setup_call(self.proof, "accept", body, 409)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET revoked_at=NULL WHERE account_id=%s",
                (self.owner,),
            )
        self.setup_call(self.proof, "accept", body, 409)
        self.assertEqual(self.setup_call(self.proof, "inbox").json()["offers"], [])
        self.call(self.proof, "/memberships", status=403, version=2)

    def test_recovery_fences_old_proof_and_grants(self):
        self.setup_call(
            self.owner_proof, "end-access", {"subject": str(self.recipient)}, 422
        )
        self.setup_call(self.owner_proof, "end-access", {}, 204)
        self.call(self.token, "/sessions/current", status=401, version=2)
        self.setup_call(self.owner_proof, "inbox", status=403)
        self.app = self.disabled
        self.call(
            self.owner_proof,
            "/sessions/select-store",
            {"store_id": str(self.shop)},
            403,
            version=2,
        )
        self.call(self.owner_proof, "/memberships", status=403, version=2)
        # Model the next sign-in after the provider's one-second time granularity.
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.staff_reset SET cutoff=now()-interval '2 seconds' WHERE subject=%s",
                (self.owner_subject,),
            )
        self.select(self.staff_jwt(self.owner_subject), self.shop)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(Setup(k) for k in vars(Setup) if k.startswith("test_"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
