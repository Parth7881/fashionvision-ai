"""Run the actual scheduled command as an isolated audit login."""

import os
import secrets
import subprocess
import unittest

from test_database import BIN, ROOT, cluster, psycopg


class AuditJob(unittest.TestCase):
    def test_run_and_persist_hold(self):
        with cluster() as db, psycopg.connect(**db, autocommit=True) as c:
            for script in sorted((ROOT / "migrations").glob("*.sql")):
                c.execute(script.read_text(encoding="utf8"))
            pw = secrets.token_urlsafe(32)
            c.execute(
                psycopg.sql.SQL(
                    "CREATE ROLE audit_test LOGIN NOINHERIT IN ROLE fv_stock_audit PASSWORD {}"
                ).format(psycopg.sql.Literal(pw))
            )
            c.execute("INSERT INTO fv.store(name) VALUES ('test'),('isolated')")

            def run():
                return subprocess.run(
                    [
                        str(BIN / "psql"),
                        "-X",
                        "-w",
                        "-h",
                        db["host"],
                        "-p",
                        str(db["port"]),
                        "-U",
                        "audit_test",
                        "-d",
                        db["dbname"],
                        "-f",
                        str(ROOT / "audit_stock.sql"),
                    ],
                    check=False,
                    env={**os.environ, "PGPASSWORD": pw},
                    text=True,
                    capture_output=True,
                    timeout=25,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )

            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("checked=2 held=0", result.stdout)
            c.execute("UPDATE fv.store SET stock_revision=1 WHERE name='test'")
            for _ in range(2):
                result = run()
                self.assertEqual(result.returncode, 3, result.stderr)
                self.assertIn("unresolved_stock_hold", result.stderr)
                self.assertIn("checked=2 held=1", result.stdout)
            self.assertEqual(
                c.execute(
                    "SELECT name FROM fv.store s JOIN fv.stock_quarantine q ON q.store_id=s.id"
                ).fetchall(),
                [("test",)],
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
