"""Generated preview fixtures, temporary Postgres and no external services."""

import asyncio
import os
import secrets
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
import httpx
import psycopg
import test_try_on as trial
from fashion_api import scheduled, try_release
from psycopg.rows import dict_row


class Checks(trial.Paired):
    def setUp(self):
        self.token = secrets.token_hex(32)
        with patch.dict(os.environ, FV_METRICS_TOKEN=self.token):
            super().setUp()
        self.build = bytes.fromhex(self.runtime.build)
        with psycopg.connect(**self.admin) as c:
            c.execute("DELETE FROM fv.preview_watch_state")
            c.execute("DELETE FROM fv.stock_watch_state")
            c.execute(
                "UPDATE fv.try_release SET stopped_at=now() WHERE store_id<>%s",
                (self.shop,),
            )

    def state(self, build=None):
        with psycopg.connect(**self.db, row_factory=dict_row) as c:
            c.execute("SET LOCAL ROLE fv_backend")
            return c.execute(
                "SELECT * FROM fv.scheduled_health(%s::bytea)", (build,)
            ).fetchone()

    def change(self, query):
        with psycopg.connect(**self.admin) as c:
            c.execute(query)

    def test_watch_preview(self):
        self.assertEqual(self.state()["preview_watch_stale"], 1)
        self.assertTrue(scheduled.tick("preview", self.admin))
        self.assertFalse(scheduled.tick("preview", self.admin))
        healthy = self.state(self.build)
        self.assertEqual(healthy["preview_branches"], 1)
        self.assertEqual(healthy["preview_unhealthy"], 0)
        self.assertEqual(self.state()["preview_wrong_build"], 1)
        self.assertEqual(self.state(b"a" * 32)["preview_wrong_build"], 1)
        with psycopg.connect(**self.admin) as c:
            self.assertFalse(try_release.status(c, self.shop, self.build)["alerts"])

        async def metrics():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="https://local.invalid",
            ) as client:
                self.assertEqual(
                    (await client.get("/internal/metrics")).status_code, 404
                )
                response = await client.get(
                    "/internal/metrics",
                    headers={"Authorization": "Bearer " + self.token},
                )
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(str(self.shop), response.text)
                self.assertNotIn(self.token, response.text)
                self.assertIn("fv_preview_wrong_build 0\n", response.text)
                self.assertIn("fv_preview_watch_stale 0\n", response.text)
                self.assertEqual((await client.get("/health/ready")).status_code, 200)

        asyncio.run(metrics())
        for sql in (
            "DELETE FROM fv.try_tick",
            "DELETE FROM fv.try_reviewer",
            "UPDATE fv.try_asset SET withdrawn_at=now()",
            "UPDATE fv.preview_budget SET used=cap",
            "UPDATE fv.render_pool SET enabled=false",
            "UPDATE fv.try_release SET opened_at=now()-interval '3 hours',until_at=now()-interval '2 hours'",
        ):
            with self.subTest(failure=sql), psycopg.connect(**self.admin) as c:
                c.execute(sql)
                c.execute("DELETE FROM fv.preview_watch_state")
                self.assertTrue(try_release.status(c, self.shop, self.build)["alerts"])
                c.execute("SELECT fv.run_preview_watch()")
                self.assertEqual(
                    c.execute(
                        "SELECT unhealthy FROM fv.preview_watch_state"
                    ).fetchone()[0],
                    1,
                )
                c.rollback()
        self.change(
            "UPDATE fv.preview_watch_state SET checked_at=now()-interval '91 seconds'"
        )
        self.assertEqual(self.state()["preview_watch_stale"], 1)
        self.change(
            "UPDATE fv.try_release SET stopped_at=now(); UPDATE fv.render_pool SET enabled=false"
        )
        self.assertTrue(scheduled.tick("preview", self.admin))
        self.assertEqual(self.state()["preview_unhealthy"], 0)
        self.assertEqual(self.state()["preview_wrong_build"], 0)
        self.assertFalse(self.replay.calls)

    def test_watch_stopped_branch_retains_unresolved_work(self):
        with psycopg.connect(**self.admin) as c:
            c.execute("UPDATE fv.try_release SET stopped_at=now()")
            c.execute("UPDATE fv.render_pool SET enabled=false")
            c.execute(
                """INSERT INTO fv.preview_attempt(ticket,budget_id,reserved_at)
                         SELECT gen_random_uuid(),id,now()-interval '25 hours'
                         FROM fv.preview_budget WHERE store_id=%s""",
                (self.shop,),
            )
            c.execute(
                """INSERT INTO fv.preview_attempt(ticket,budget_id,reserved_at,decision,decided_at)
                         SELECT gen_random_uuid(),id,now()-interval '51 seconds','approved',now()
                         FROM fv.preview_budget WHERE store_id=%s""",
                (self.shop,),
            )
            # Synthetic debts are visible even when no release is open.
            c.execute("SELECT fv.run_preview_watch()")
            row = c.execute("""SELECT preview_unhealthy,preview_unsettled,
                            preview_unverified_removal,preview_slow
                            FROM fv.scheduled_health(NULL)""").fetchone()
            self.assertEqual(row, (0, 1, 1, 1))
            c.rollback()

    def test_watch_one_unhealthy_branch_and_missing_metrics(self):
        with psycopg.connect(**self.admin) as c:
            c.execute(
                """INSERT INTO fv.try_release(approval,store_id,build,proof,until_at)
                VALUES(gen_random_uuid(),%s,%s,%s,now()+interval '1 hour')""",
                (self.other, self.build, secrets.token_bytes(32)),
            )
        self.assertTrue(scheduled.tick("preview", self.admin))
        state = self.state(self.build)
        self.assertEqual(
            (state["preview_branches"], state["preview_unhealthy"]), (2, 1)
        )

        async def without_metrics():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="https://local.invalid",
            ) as client:
                response = await client.get(
                    "/internal/metrics",
                    headers={"Authorization": "Bearer " + self.token},
                )
                self.assertIn("fv_ready 1", response.text)
                self.assertNotIn("fv_preview_watch_stale", response.text)
                self.assertNotIn("fv_stock_watch_stale", response.text)
                self.assertEqual((await client.get("/health/ready")).status_code, 200)

        self.change(
            "REVOKE EXECUTE ON FUNCTION fv.scheduled_health(bytea) FROM fv_backend"
        )
        try:
            asyncio.run(without_metrics())
        finally:
            self.change(
                "GRANT EXECUTE ON FUNCTION fv.scheduled_health(bytea) TO fv_backend"
            )

    def test_watch_stock(self):
        self.assertEqual(self.state()["stock_audit_overdue"], 1)
        self.assertTrue(scheduled.tick("stock", self.admin))
        initial = self.state()
        self.assertGreaterEqual(initial["stock_checked"], 2)
        self.assertEqual(initial["stock_held"], 0)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.store SET stock_revision=stock_revision+1 WHERE id=%s",
                (self.shop,),
            )
        self.assertFalse(scheduled.tick("stock", self.admin))
        self.assertEqual(self.state()["stock_held"], 0)
        self.change(
            "UPDATE fv.stock_watch_state SET slot=slot-2,polled_at=now()-interval '391 seconds'"
        )
        self.assertEqual(self.state()["stock_watch_stale"], 1)
        self.assertEqual(self.state()["stock_audit_overdue"], 1)
        with psycopg.connect(**self.admin) as c:
            c.execute("SELECT fv.run_stock_watch()")
            self.assertEqual(
                c.execute("SELECT held FROM fv.stock_watch_state").fetchone()[0], 1
            )
            c.rollback()
        self.assertEqual(self.state()["stock_held"], 0)
        self.assertEqual(self.state()["stock_audit_overdue"], 1)
        self.assertTrue(scheduled.tick("stock", self.admin))
        self.assertEqual(self.state()["stock_held"], 1)
        self.assertEqual(self.state()["stock_audit_overdue"], 0)
        self.assertFalse(scheduled.tick("stock", self.admin))
        self.assertEqual(self.state()["stock_held"], 1)
        with (
            self.assertRaisesRegex(psycopg.Error, "stock_inconsistent"),
            psycopg.connect(**self.admin) as c,
        ):
            c.execute(
                "UPDATE fv.store SET stock_revision=stock_revision+1 WHERE id=%s",
                (self.shop,),
            )

    def test_watch_permissions_and_overlap(self):
        for job, other in (("stock", "preview"), ("preview", "stock")):
            for query in (
                scheduled.JOBS[other][2],
                "SELECT * FROM fv.store",
                "SELECT * FROM fv.try_release",
                "SELECT * FROM fv.audit_stock()",
                "DELETE FROM fv.stock_quarantine",
            ):
                with (
                    self.assertRaises(psycopg.errors.InsufficientPrivilege),
                    psycopg.connect(**self.admin) as c,
                ):
                    c.execute(scheduled.JOBS[job][0])
                    c.execute(query)
            with (
                self.assertRaises(psycopg.errors.InsufficientPrivilege),
                psycopg.connect(**self.db) as c,
            ):
                c.execute("SET LOCAL ROLE fv_backend")
                c.execute(scheduled.JOBS[job][2])
            with psycopg.connect(**self.admin) as c:
                c.execute(scheduled.JOBS[job][2])
                self.assertFalse(scheduled.tick(job, self.admin))
                self.assertTrue(scheduled.tick(other, self.admin))
                c.rollback()
            self.change(
                "DELETE FROM fv.preview_watch_state; DELETE FROM fv.stock_watch_state"
            )

    def test_watch_retry(self):
        stop = Mock()
        stop.is_set.side_effect = [False] * 7 + [True]
        log = Mock()
        with patch.object(
            scheduled,
            "tick",
            side_effect=[psycopg.OperationalError(self.token)] * 6 + [True],
        ):
            scheduled.run("stock", {}, stop, log)
        self.assertEqual(
            [c.args[0] for c in stop.wait.call_args_list[:-1]], [2, 4, 8, 16, 30, 30]
        )
        self.assertEqual(log.call_count, 2)
        self.assertNotIn(self.token, str(log.call_args_list))


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        Checks(n) for n in vars(Checks) if n.startswith("test_watch_")
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
