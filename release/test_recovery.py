"""Destructive scenarios run only against the disposable test_database cluster."""

import os
import secrets
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path[:0] = [str(BACKEND), str(BACKEND / ".deps"), str(BACKEND.parent / "database")]
import psycopg
import recovery
import test_customer
from cryptography.exceptions import InvalidTag
from fashion_api.access import Failure
from psycopg import sql
from test_database import BIN


class Drill(test_customer.Account):
    def setUp(self):
        self.metrics_token = secrets.token_hex(32)
        with patch.dict(os.environ, FV_METRICS_TOKEN=self.metrics_token):
            super().setUp()

    def test_operational(self):
        self.web("/health/live", status=204)
        self.web("/health/ready")
        self.web("/internal/metrics", status=404)
        auth = {"Authorization": "Bearer " + self.metrics_token}
        r = self.web("/internal/metrics", headers=auth)
        self.assertIn("fv_ready 1", r.text)
        self.assertNotIn(self.metrics_token, r.text)
        self.assertNotIn(self.token, r.text)
        self.assertNotIn(self.rid, r.text)
        with patch("fashion_api.health.probe", side_effect=Failure(503, "offline")):
            self.web("/health/ready", status=503)
            self.web("/health/live", status=204)
            self.assertIn(
                "fv_ready 0", self.web("/internal/metrics", headers=auth).text
            )
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "INSERT INTO fv.expiry_assignment SELECT session_user::regrole,id FROM fv.store LIMIT 1"
            )
            before = c.execute("SELECT stale FROM fv.service_health()").fetchone()[0]
            c.execute("SELECT fv.expiry_healthy(123)")
            stale, age = c.execute("SELECT * FROM fv.service_health()").fetchone()
            self.assertEqual((stale, age), (before - 1, 123))
            c.execute(
                "UPDATE fv.expiry_heartbeat SET checked_at=now()-interval '91 seconds'"
            )
            self.assertEqual(
                c.execute("SELECT stale FROM fv.service_health()").fetchone()[0], before
            )
            c.rollback()

    def test_restore(self):
        a = self.login()
        self.action()
        self.finish()
        self.req(a, self.save_path, self.once)
        with psycopg.connect(**self.admin) as c:
            self.assertTrue(c.execute("SELECT fv.run_preview_watch()").fetchone()[0])
            self.assertTrue(c.execute("SELECT fv.run_stock_watch()").fetchone()[0])
        key = secrets.token_bytes(32)
        witness = secrets.token_bytes(32)
        with TemporaryDirectory() as temp:
            old, ok, log, other = [
                Path(temp) / s for s in ("old", "new", "journal", "other")
            ]
            old_sha = recovery.backup(self.admin, BIN, old, key)
            self.call("acash", "/sales", {"piece_tags": ["unit"]})
            digest = recovery.backup(self.admin, BIN, ok, key)
            self.req(a, self.item + "/delete", self.delete)
            proof = recovery.journal(self.admin, log, witness, digest)
            prior = recovery.journal(self.admin, other, witness, old_sha)
            import json
            from datetime import datetime, timedelta

            stale = Path(temp) / "stale"
            raw = json.loads(recovery.read(log, witness, b"fv-journal-1", proof))
            raw["at"] = (
                datetime.fromisoformat(raw["at"]) - timedelta(minutes=6)
            ).isoformat()
            stale_proof = recovery.seal(
                stale, witness, b"fv-journal-1", json.dumps(raw).encode()
            )
            with self.assertRaisesRegex(ValueError, "interval"):
                recovery.restore(
                    self.admin, BIN, ok, stale, key, witness, digest, stale_proof
                )
            with self.assertRaisesRegex(ValueError, "Ledger mismatch"):
                recovery.restore(
                    self.admin, BIN, old, other, key, witness, old_sha, prior
                )
            with self.assertRaisesRegex(ValueError, "interval"):
                recovery.restore(
                    self.admin, BIN, ok, other, key, witness, digest, prior
                )
            with self.assertRaises(InvalidTag):
                recovery.restore(
                    self.admin,
                    BIN,
                    ok,
                    log,
                    secrets.token_bytes(32),
                    witness,
                    digest,
                    proof,
                )
            out = recovery.restore(
                self.admin, BIN, ok, log, key, witness, digest, proof
            )
            self.assertEqual(out["replayed"], 1)
            name = out["database"]
            with psycopg.connect(**self.admin, autocommit=True) as control:
                self.assertEqual(
                    control.execute("""SELECT count(*) FROM pg_database WHERE
                     datname LIKE 'fv_sealed_%' AND NOT datallowconn""").fetchone()[0],
                    2,
                )
                control.execute(
                    sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS true").format(
                        sql.Identifier(name)
                    )
                )
                try:
                    with self.assertRaises(psycopg.OperationalError):
                        psycopg.connect(**dict(self.db, dbname=name)).close()
                    with psycopg.connect(**dict(self.admin, dbname=name)) as c:
                        for table in (
                            "customer_session",
                            "customer_visit",
                            "customer_piece",
                            "customer_receipt",
                            "guest_pass",
                            "try_visit",
                            "preview_watch_state",
                            "stock_watch_state",
                        ):
                            self.assertEqual(
                                c.execute(
                                    sql.SQL("SELECT count(*) FROM fv.{}").format(
                                        sql.Identifier(table)
                                    )
                                ).fetchone()[0],
                                0,
                            )
                        self.assertEqual(
                            c.execute(
                                "SELECT count(*) FROM fv.customer_deletion"
                            ).fetchone()[0],
                            1,
                        )
                        self.assertEqual(
                            c.execute(
                                "SELECT count(*) FROM fv.api_session WHERE revoked_at IS NULL"
                            ).fetchone()[0],
                            0,
                        )
                        self.assertGreater(
                            c.execute(
                                "SELECT count(*) FROM fv.stock_operation WHERE operation='sale'"
                            ).fetchone()[0],
                            0,
                        )
                finally:
                    control.execute(
                        sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS false").format(
                            sql.Identifier(name)
                        )
                    )
            log.write_bytes(log.read_bytes()[:-1])
            with self.assertRaisesRegex(ValueError, "damaged"):
                recovery.restore(self.admin, BIN, ok, log, key, witness, digest, proof)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite([Drill("test_operational"), Drill("test_restore")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
