"""Owner calendar reports on synthetic branches. No shopper data in responses."""

import secrets
import unittest
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import test_counter
from test_api import psycopg


class Reports(test_counter.Counter):
    def report(self, days=7, who="astaff", status=200):
        return self.call(
            who, f"/desk/report?days={days}", version=2, status=status
        ).json()

    def test_denials(self):
        for user, code in [("acash", 403), ("a0", 403), ("me", 403), (None, 401)]:
            self.report(who=user, status=code)
        for days in (0, -1, 31, 365, "7.0"):
            self.report(days, status=422)
        with psycopg.connect(**self.admin) as c:
            c.execute("SET LOCAL ROLE fv_backend")
            self.assertEqual(c.execute("SELECT * FROM fv.owner_days(7)").fetchall(), [])

    def test_restart_and_drain(self):
        sql = (
            Path(__file__).resolve().parents[1] / "staff/tools/check-drain.sql"
        ).read_text()

        def check():
            with psycopg.connect(**self.admin, autocommit=True) as c:
                c.execute(sql)

        check()
        job = self.prepare()
        with self.assertRaises(psycopg.errors.ObjectNotInPrerequisiteState):
            check()
        key = str(uuid4())
        recorded = self.resolve(job, key=key).json()
        with self.assertRaises(psycopg.errors.ObjectNotInPrerequisiteState):
            check()
        self.app = test_counter.create_app(
            self.db,
            secrets.token_bytes(32),
            staff_desktop=True,
            branch_desk=True,
            counter=True,
        )
        self.assertEqual(self.view()["pending"], recorded)
        self.assertEqual(self.resolve(job, key=key).json(), recorded)
        self.assertEqual(sum(d["sold"] for d in self.report()["days"]), 1)
        self.resolve(recorded, "close")
        check()
        with psycopg.connect(**self.admin, autocommit=True) as c:
            c.execute("SET ROLE fv_backend")
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                c.execute(sql)

    def test_receipts_and_dispositions(self):
        sale = self.done(tags=("T1", "T2", "T3"))
        self.done("hold", ("T1", "T2"), sale)
        self.done("return", ("T3",), sale)
        self.done("release", ("T1",), sale, "astaff")
        self.done("write_off", ("T2",), sale, "astaff")
        report = self.report()
        days = report["days"]
        self.assertEqual(len(days), 7)
        self.assertEqual(
            [
                sum(row[k] for row in days)
                for k in (
                    "sales",
                    "sold",
                    "returned",
                    "held",
                    "released",
                    "written_off",
                    "linked_sales",
                )
            ],
            [1, 3, 3, 2, 1, 1, 0],
        )
        self.assertNotIn(sale, str(report))
        self.assertEqual(
            sum(row["sold"] for row in self.report(who="bstaff")["days"]), 0
        )

    def test_attribution(self):
        self.app = self.legacy
        f = self.fitting().split("/")[-1]
        for tag in ("T1", "T2"):
            self.call("astaff", "/sales", {"piece_tags": [tag], "fitting_id": f})
        self.call("astaff", "/sales", {"piece_tags": ["T3"]})
        self.app = self.current
        report = self.report(30)
        self.assertNotIn(f, str(report))
        self.assertEqual(
            [
                sum(row[k] for row in report["days"])
                for k in ("sales", "linked_sales", "fittings", "linked_fittings")
            ],
            [3, 2, 1, 1],
        )

    def setUp(self):
        super().setUp()
        self.current = self.app

    def test_boundaries(self):
        self.done(tags=("T1",))
        self.done(tags=("T2",))
        self.done(tags=("T3",))
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.store SET reporting_zone='Asia/Kolkata' WHERE id=%s",
                (self.shop,),
            )
            today = c.execute(
                "SELECT (now() AT TIME ZONE 'Asia/Kolkata')::date"
            ).fetchone()[0]
            ids = c.execute(
                "SELECT id FROM fv.stock_operation WHERE operation='sale' AND store_id=%s",
                (self.shop,),
            ).fetchall()
            self.assertEqual(len(ids), 3)
            for (uid,), seconds in zip(ids, (-1, 0, 86400), strict=True):
                c.execute(
                    """UPDATE fv.stock_operation SET occurred_at=
                ((%s::date-6)::timestamp AT TIME ZONE 'Asia/Kolkata')+%s*interval '1 second'
                WHERE id=%s""",
                    (today, seconds, uid),
                )
        r = self.report()
        self.assertEqual(r["zone"], "Asia/Kolkata")
        self.assertEqual(
            [d["day"] for d in r["days"]],
            [(today - timedelta(days=i)).isoformat() for i in range(7)],
        )
        self.assertEqual([d["sales"] for d in r["days"]], [0, 0, 0, 0, 0, 1, 1])
        self.assertEqual(sum(row["sold"] for row in self.report(90)["days"]), 3)
        self.assertEqual(len(self.report(1)["days"]), 1)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        Reports(k) for k in vars(Reports) if k.startswith("test_")
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
