"""Exercise compiled TypeScript with real local service + ephemeral PostgreSQL."""

import asyncio
import json
import os
import socket
import sys
import unittest
from pathlib import Path
from uuid import uuid4

BASE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(BASE / "backend" / ".deps"), str(BASE / "backend")]
import psycopg
import test_api
import uvicorn


class Browser(test_api.ApiChecks):
    def test_staff_journey(self):
        import secrets

        from fashion_api.main import create_app

        config = self.staff_issuer()
        # Synthetic history only in the disposable branch. Keep today's stock unchanged.
        for age, baskets in enumerate([[2, 3, 2], [2, 2], [3, 2, 1, 3], [2, 1, 2], [3, 3], [3]], 1):
            for basket, units in enumerate(baskets):
                tags = [f"week-{age}-{basket}-{u}" for u in range(units)]
                for tag in tags:
                    self.receive(tag, self.shirt)
                self.call("acash", "/sales", {"piece_tags": tags})
            with psycopg.connect(**self.admin) as db:
                db.execute(
                    """UPDATE fv.stock_operation
                       SET occurred_at = (((now() AT TIME ZONE 'Asia/Kolkata')::date - %s)
                           + time '12:00') AT TIME ZONE 'Asia/Kolkata'
                       WHERE store_id=%s AND occurred_at > now() - interval '2 hours'""",
                    (age, self.shop),
                )
        for i in range(6):
            self.receive("demo-" + str(i), self.shirt if i < 4 else self.pant)
        self.call("acash", "/sales", {"piece_tags": ["demo-1", "demo-2"]})
        self.app = create_app(
            self.db,
            secrets.token_bytes(32),
            config,
            staff_desktop=True,
            branch_desk=True,
            catalogue_import=True,
            receiving=True,
            counter=True,
            staff_setup=True,
            outfits=True,
            outfit_reviews=True,
        )
        account, sub = self.staff_link()
        self.joiner = uuid4()
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "SELECT fv.approve_branch(gen_random_uuid(),%s,%s,'River Road')",
                (self.issuer, self.joiner),
            )
            c.execute(
                "INSERT INTO fv.membership(store_id,account_id,staff_role) VALUES (%s,%s,'cashier')",
                (self.other, account),
            )
            c.execute(
                "UPDATE fv.store SET name='West Avenue' WHERE id=%s", (self.shop,)
            )
            c.execute(
                "UPDATE fv.store SET name='Market Street' WHERE id=%s", (self.other,)
            )
        asyncio.run(asyncio.wait_for(self.run_client(self.staff_jwt(sub)), 115))
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM fv.desk_event WHERE branch=%s AND result='saved'",
                    (self.shop,),
                ).fetchone(),
                (4,),
            )
            self.assertEqual(
                c.execute(
                    """SELECT s.name,m.staff_role FROM fv.staff_link l
                 JOIN fv.membership m USING(account_id) JOIN fv.store s ON s.id=m.store_id
                 WHERE l.subject=%s ORDER BY s.name""",
                    (self.joiner,),
                ).fetchall(),
                [("River Road", "owner"), ("West Avenue", "catalogue_editor")],
            )
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM fv.staff_reset WHERE subject=%s",
                    (self.joiner,),
                ).fetchone(),
                (1,),
            )
            self.assertEqual(
                c.execute(
                    "SELECT decision,reviewer FROM fv.pairing_review WHERE store_id=%s",
                    (self.shop,),
                ).fetchall(),
                [("excluded", account)],
            )
            self.assertEqual(
                c.execute(
                    "SELECT count(*),count(revoked_at) FROM fv.api_session WHERE actor_id=%s AND kind='staff'",
                    (account,),
                ).fetchone(),
                (2, 2),
            )

    async def run_client(self, proof):
        server = uvicorn.Server(
            uvicorn.Config(
                self.app,
                log_level="error",
                access_log=False,
                lifespan="off",
                ws="none",
                http="h11",
                proxy_headers=False,
                log_config=None,
            )
        )
        browser = next(
            (
                Path(os.environ["LOCALAPPDATA"])
                / "ms-playwright"
                / "chromium_headless_shell-1248"
            ).rglob("chrome-headless-shell.exe")
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            serving = asyncio.create_task(server.serve(sockets=[sock]))
            child = None
            try:
                while not server.started:
                    if serving.done():
                        await serving
                        self.fail("Server unavailable")
                    await asyncio.sleep(0.02)
                child = await asyncio.create_subprocess_exec(
                    "node",
                    "test/browser.mjs",
                    cwd=BASE / "staff",
                    stdin=asyncio.subprocess.PIPE,
                )
                await child.communicate(
                    json.dumps(
                        {
                            "port": sock.getsockname()[1],
                            "proof": proof,
                            "cashier": self.tokens["acash"],
                            "recipient": str(self.joiner),
                            "second": self.staff_jwt(self.joiner),
                            "browser": str(browser),
                        }
                    ).encode()
                )
                self.assertEqual(child.returncode, 0)
            finally:
                if child is not None and child.returncode is None:
                    child.kill()
                    await child.wait()
                server.should_exit = True
                await serving


if __name__ == "__main__":
    suite = unittest.TestSuite([Browser("test_staff_journey")])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(not result.wasSuccessful())
