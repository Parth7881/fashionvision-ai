"""Run against a disposable loopback PostgreSQL cluster, never an external DSN."""
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from threading import Barrier
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / ".test-deps"))
import psycopg
from psycopg import errors

BIN = Path(os.getenv("FV_PG_BIN", ROOT / ".test-deps/pgserver/pginstall/bin"))


def prepare_test_zones():
    """The bundled Windows pgserver wheel omits PostgreSQL's timezone tree."""
    if os.name != "nt" or "FV_PG_BIN" in os.environ:
        return
    destination = BIN.parent / "share/postgresql/timezone"
    if destination.exists():
        return
    source = ROOT / ".test-deps/tzdata/zoneinfo"
    if not (source / "Asia/Kolkata").is_file():
        raise RuntimeError("Install database test dependencies including tzdata")
    with tempfile.TemporaryDirectory(dir=ROOT / ".test-deps") as scratch:
        tree = Path(scratch) / "timezone"
        for path in source.rglob("*"):
            if path.is_file() and not path.is_symlink():
                data = path.read_bytes()
                if data.startswith(b"TZif"):
                    output = tree / path.relative_to(source)
                    output.parent.mkdir(parents=True, exist_ok=True)
                    output.write_bytes(data)
        try:
            tree.rename(destination)
        except FileExistsError:
            pass  # A concurrent test runner installed the same tree.


@contextmanager
def disposable_directory():
    # TemporaryDirectory cleans up even after a failed stop. On Windows this
    # used to remove postmaster.pid under a running server and recurse forever
    # on the locked server.log. Retain failed shutdowns for explicit recovery.
    work = Path(tempfile.mkdtemp(prefix=".fv-test-", dir=ROOT))
    try:
        yield work
    finally:
        (work / "initial_password").unlink(missing_ok=True)
        if (work / "data/postmaster.pid").exists() or (work / ".running").exists():
            print(f"Temporary database shutdown unconfirmed. Preserved {work.name}.")
        else:
            shutil.rmtree(work)


@contextmanager
def cluster():
    prepare_test_zones()
    def run(exe, *args):
        subprocess.run([str(BIN / exe), *args], check=True, timeout=45, cwd=work,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    with disposable_directory() as work:
        password = secrets.token_urlsafe(32)
        pwfile = work / "initial_password"
        pwfile.write_text(password + "\n", encoding="ascii")
        run("initdb", "-D", "data", "-U", "fv_test", "--auth=scram-sha-256",
            "--pwfile=initial_password", "--locale=C", "--encoding=UTF8", "--no-sync")
        pwfile.unlink()
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        try:
            marker = work / ".running"
            marker.touch()
            run("pg_ctl", "-D", "data", "-l", "server.log", "-t", "35", "-w",
                "-o", f"-h 127.0.0.1 -p {port} -c max_connections=12 -c shared_buffers=16MB", "start")
            yield dict(host="127.0.0.1", port=port, dbname="postgres", user="fv_test",
                       password=password, connect_timeout=15, options="-c statement_timeout=8000")
        except subprocess.CalledProcessError:
            if (work / "server.log").exists():
                print((work / "server.log").read_text(errors="replace")[-1500:])
            raise
        finally:
            if (work / "data/postmaster.pid").exists():
                try:
                    run("pg_ctl", "-D", "data", "-t", "25", "-w", "-m", "fast", "stop")
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                    # Only this disposable test cluster is eligible for immediate stop.
                    if (work / "data/postmaster.pid").exists():
                        run("pg_ctl", "-D", "data", "-t", "15", "-w", "-m", "immediate", "stop")
                marker.unlink(missing_ok=True)


def scalar(conn, sql, params=()):
    return conn.execute(sql, params).fetchone()[0]


def context(conn, store, actor, kind="staff"):
    conn.execute("SET LOCAL ROLE fv_backend")
    conn.execute("""SELECT set_config('fv.store_id', %s, true),
                           set_config('fv.actor_id', %s, true),
                           set_config('fv.kind', %s, true)""", (str(store), str(actor), kind))


def stock(conn, op, tags, variant=None, sale=None, key=None):
    return scalar(conn, "SELECT fv.apply_stock(%s,%s,%s::text[],%s,%s)",
                  (key or uuid4(), op, tags, variant, sale))


class DatabaseChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cm = cluster()
        cls.db = cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)
        with psycopg.connect(**cls.db, autocommit=True) as admin:
            print("PostgreSQL", scalar(admin, "SHOW server_version"), flush=True)
            for f in sorted((ROOT / "migrations").glob("*.sql")):
                admin.execute(f.read_text(encoding="utf-8"))
            if not scalar(admin, "SELECT to_regclass('fv.store') IS NOT NULL"):
                raise AssertionError("No store boundary exists after applying the migrations")

    def setUp(self):
        self.a, self.b, self.staff, self.other, self.phone, self.va, self.vb = [uuid4() for _ in range(7)]
        with psycopg.connect(**self.db) as admin:
            for store, actor, variant in [(self.a, self.staff, self.va), (self.b, self.other, self.vb)]:
                admin.execute("INSERT INTO fv.store (id,name) VALUES (%s,'Test')", (store,))
                admin.execute("INSERT INTO fv.membership (store_id,account_id,staff_role) VALUES (%s,%s,'owner')",
                              (store, actor))
                admin.execute("INSERT INTO fv.variant (store_id,id,supplier_key) VALUES (%s,%s,'same-sku')",
                              (store, variant))
                admin.execute("""INSERT INTO fv.edition
                    (store_id,variant_id,revision,style_id,brand,collection,category,garment_type,
                    colour,size_label,size_system,published_at)
                    VALUES (%s,%s,1,'abc','Demo','men','formal','shirt','grey','M','alpha',now())""",
                              (store, variant))
            admin.execute("""INSERT INTO fv.device (store_id,id,expires_at)
                             VALUES (%s,%s,now()+interval '1 day')""", (self.a, self.phone))

    @contextmanager
    def session(self, store=None, actor=None, kind="staff"):
        with psycopg.connect(**self.db) as conn:
            context(conn, store or self.a, actor or self.staff, kind)
            yield conn

    def test_store_filter_survives_omitted_where_and_identical_tags(self):
        with self.session(self.b, self.other) as b:
            stock(b, "receive", ["X"], self.vb)
        with self.session() as a:
            self.assertEqual(scalar(a, "SELECT count(*) FROM fv.piece"), 0)
            stock(a, "receive", ["X"], self.va)
            self.assertEqual(a.execute("SELECT variant_id FROM fv.available").fetchall(), [(self.va,)])
            self.assertEqual(scalar(a, "SELECT count(*) FROM fv.stock_operation"), 1)

    def test_unassigned_staff_and_unset_context_get_no_data(self):
        with self.session(self.b, self.staff) as conn:
            self.assertEqual(scalar(conn, "SELECT count(*) FROM fv.edition"), 0)
            with self.assertRaises(errors.InsufficientPrivilege), conn.transaction():
                stock(conn, "receive", ["Y"], self.vb)
            conn.commit()
            conn.execute("SET LOCAL ROLE fv_backend")
            self.assertEqual(scalar(conn, "SELECT count(*) FROM fv.store"), 0)

    def seed_reviewed_charts(self):
        with psycopg.connect(**self.db) as admin:
            for store, vid, owner in ((self.a, self.va, self.staff), (self.b, self.vb, self.other)):
                admin.execute("UPDATE fv.edition SET size_market='IN' WHERE store_id=%s", (store,))
                admin.execute("""INSERT INTO fv.chart_value VALUES
                    (%s,%s,1,'chest','underarm','body','cm','96-101',96,101,'example')""",
                              (store, vid))
                admin.execute("""INSERT INTO fv.chart_review
                    (store_id,variant_id,revision,evidence,min_cm,max_cm,reviewed_by)
                    SELECT store_id,variant_id,revision,evidence,min_cm,max_cm,%s
                    FROM fv.chart_candidate WHERE store_id=%s""", (owner, store))

    def test_reviewed_chart_is_scoped_and_private(self):
        self.seed_reviewed_charts()
        for actor, kind in ((self.staff, "staff"), (self.phone, "device")):
            with self.session(actor=actor, kind=kind) as c:
                self.assertEqual(c.execute("SELECT variant_id FROM fv.reviewed_body_chart").fetchall(),
                                 [(self.va,)])
                for statement in ("SELECT * FROM fv.chart_review", "SELECT * FROM fv.chart_candidate",
                                  "SELECT * FROM fv.current_chart", "SELECT * FROM fv.confirmed_item",
                                  "INSERT INTO fv.chart_review DEFAULT VALUES",
                                  "UPDATE fv.chart_review SET revoked_at=now()",
                                  "DELETE FROM fv.chart_review", "UPDATE fv.edition SET size_market='US'"):
                    with self.subTest(statement=statement), self.assertRaises(errors.InsufficientPrivilege), c.transaction():
                        c.execute(statement)
        with self.session(self.b, self.staff) as c:
            self.assertEqual(scalar(c, "SELECT count(*) FROM fv.reviewed_body_chart"), 0)
        with psycopg.connect(**self.db) as admin:
            admin.execute("UPDATE fv.edition SET retired_at=now() WHERE variant_id=%s", (self.va,))
        with self.session() as c:
            self.assertEqual(scalar(c, "SELECT count(*) FROM fv.reviewed_body_chart"), 0)

    def test_chart_confirmation_follows_display_store_and_device(self):
        self.seed_reviewed_charts()
        second = uuid4()
        with psycopg.connect(**self.db) as admin:
            admin.execute("""INSERT INTO fv.device (store_id,id,expires_at)
                             VALUES (%s,%s,now()+interval '1 day')""", (self.a, second))
        with self.session() as staff:
            stock(staff, "receive", ["M-shirt"], self.va)
        count = "SELECT count(*) FROM fv.device_confirmed_item"
        with self.session(actor=self.phone, kind="device") as phone:
            phone.execute("SET LOCAL fv.fitting_api='2'")
            fid = self.start_fitting(phone)
            sid = scalar(phone, """INSERT INTO fv.shortlist(fitting_id,revision,rules_version,stock_revision)
                                VALUES (%s,1,'demo',0) RETURNING id""", (fid,))
            outfit = scalar(phone, "INSERT INTO fv.outfit(shortlist_id,rank) VALUES (%s,1) RETURNING id", (sid,))
            rid = scalar(phone, "SELECT review_id FROM fv.reviewed_body_chart")
            phone.execute("""INSERT INTO fv.look_item(outfit_id,variant_id,edition_revision,
                          item_role,fit_status,evidence,available_at_ranking,chart_reviews)
                          VALUES (%s,%s,1,'requested','chart_match','{}',true,ARRAY[%s])""",
                          (outfit, self.va, rid))
            self.assertEqual(scalar(phone, count), 0)
            phone.execute("UPDATE fv.fitting SET display_version=1,show_on_device=true")
            self.assertEqual(scalar(phone, count), 1)
            phone.execute("SET LOCAL fv.fitting_api='1'")
            self.assertEqual(scalar(phone, count), 0)
        for store, actor, kind in ((self.a, second, "device"), (self.a, self.staff, "staff"),
                                   (self.b, self.other, "staff")):
            with self.session(store, actor, kind) as c:
                c.execute("SET LOCAL fv.fitting_api='2'")
                self.assertEqual(scalar(c, count), 0)
                self.assertEqual(c.execute("SELECT * FROM fv.saved_list(%s)", (sid,)).fetchall(), [])
        with self.session(actor=self.phone, kind="device") as phone:
            phone.execute("SET LOCAL fv.fitting_api='2'")
            self.assertEqual(scalar(phone, count), 1)
            phone.execute("UPDATE fv.fitting SET display_version=2,show_on_device=false")
            self.assertEqual(scalar(phone, count), 0)

    def test_cross_store_receipt_is_rejected(self):
        with self.session() as conn:
            with self.assertRaises(errors.ForeignKeyViolation), conn.transaction():
                stock(conn, "receive", ["X"], self.vb)
            self.assertEqual(scalar(conn, "SELECT stock_revision FROM fv.store"), 0)

    def test_duplicate_receipt_preserves_stock_and_rejects_changed_payload(self):
        key = uuid4()
        with self.session() as conn:
            ref = stock(conn, "receive", ["A"], self.va, key=key)
        with self.session() as conn:
            self.assertEqual(stock(conn, "receive", ["A"], self.va, key=key), ref)
            with self.assertRaises(errors.InvalidParameterValue), conn.transaction():
                stock(conn, "receive", ["B"], self.va, key=key)
            with self.assertRaises(errors.UniqueViolation), conn.transaction():
                stock(conn, "receive", ["A"], self.va)
            self.assertEqual(scalar(conn, "SELECT count(*) FROM fv.stock_event"), 1)
            self.assertEqual(scalar(conn, "SELECT stock_revision FROM fv.store"), 1)

    def test_sale_retry_and_return_are_bound_to_original_piece_and_sale(self):
        key = uuid4()
        with self.session() as conn:
            stock(conn, "receive", ["A"], self.va)
            first = stock(conn, "sale", ["A"], key=key)
            self.assertEqual(stock(conn, "sale", ["A"], key=key), first)
            self.assertEqual(scalar(conn, "SELECT count(*) FROM fv.available"), 0)
            stock(conn, "return", ["A"], sale=first)
            self.assertEqual(stock(conn, "sale", ["A"], key=key), first)
            self.assertEqual(scalar(conn, "SELECT quantity FROM fv.available"), 1)
            stock(conn, "sale", ["A"])
            with self.assertRaises(errors.RaiseException), conn.transaction():
                stock(conn, "return", ["A"], sale=first)
            self.assertEqual(scalar(conn, "SELECT count(*) FROM fv.stock_event"), 4)

    def test_basket_failure_rolls_back_all_pieces(self):
        with self.session() as conn:
            stock(conn, "receive", ["A"], self.va)
            with self.assertRaises(errors.RaiseException), conn.transaction():
                stock(conn, "sale", ["A","missing"])
            with self.assertRaises(errors.InvalidParameterValue), conn.transaction():
                stock(conn, "sale", ["A","A"])
            self.assertEqual(scalar(conn, "SELECT quantity FROM fv.available"), 1)
            self.assertEqual(scalar(conn, "SELECT count(*) FROM fv.stock_operation"), 1)

    def test_two_parallel_sales_have_one_winner(self):
        with self.session() as conn:
            stock(conn, "receive", ["last"], self.va)
        gate = Barrier(2)
        def buyer():
            try:
                with self.session() as conn:
                    gate.wait(5)
                    stock(conn, "sale", ["last"])
                return "sold"
            except errors.RaiseException as e:
                self.assertEqual(e.diag.message_primary, "piece_unavailable")
                return "unavailable"
        with ThreadPoolExecutor(2) as workers:
            results = [workers.submit(buyer) for _ in range(2)]
            self.assertCountEqual([f.result() for f in results], ["sold","unavailable"])
        with self.session() as conn:
            self.assertEqual(scalar(conn, "SELECT count(*) FROM fv.stock_event"), 2)

    def test_phone_cannot_edit_stock_and_revocation_ends_access(self):
        with self.session() as conn:
            stock(conn, "receive", ["A"], self.va)
            with self.assertRaises(errors.InsufficientPrivilege), conn.transaction():
                conn.execute("UPDATE fv.piece SET sale_id=NULL")
        with self.session(actor=self.phone,kind="device") as phone:
            self.assertEqual(scalar(phone, "SELECT quantity FROM fv.available"), 1)
            with self.assertRaises(errors.InsufficientPrivilege), phone.transaction():
                stock(phone, "sale", ["A"])
            self.assertEqual(scalar(phone, "SELECT count(*) FROM fv.stock_event"), 0)
        with psycopg.connect(**self.db) as admin:
            admin.execute("UPDATE fv.device SET revoked_at=now() WHERE id=%s", (self.phone,))
        with self.session(actor=self.phone,kind="device") as phone:
            self.assertEqual(scalar(phone, "SELECT count(*) FROM fv.available"), 0)


    def test_device_admin_is_owner_scoped_and_atomic(self):
        key = uuid4()
        command = "SELECT fv.revoke_device(%s,%s)"
        with self.session(actor=self.phone, kind="device") as c:
            for query, args in [("SELECT * FROM fv.list_devices()", ()),
                                (command, (self.phone, key))]:
                with self.assertRaises(errors.InsufficientPrivilege), c.transaction():
                    c.execute(query, args)
        with self.session(self.b, self.other) as c:
            self.assertEqual(c.execute("SELECT * FROM fv.list_devices()").fetchall(), [])
            with self.assertRaises(errors.ForeignKeyViolation), c.transaction():
                c.execute(command, (self.phone, key))
        with self.session() as c:
            for table in ("device", "api_session", "device_revocation"):
                with self.assertRaises(errors.InsufficientPrivilege), c.transaction():
                    c.execute("SELECT * FROM fv." + table)
            with c.transaction(force_rollback=True):
                c.execute(command, (self.phone, key))
                self.assertEqual(scalar(c, "SELECT state FROM fv.list_devices()"), "revoked")
            self.assertEqual(scalar(c, "SELECT state FROM fv.list_devices()"), "active")
            c.execute(command, (self.phone, key))
            self.assertEqual(scalar(c, "SELECT state FROM fv.list_devices()"), "revoked")

    def test_two_concurrent_retries_share_one_receipt(self):
        gate, key = Barrier(2), uuid4()
        def receive():
            with self.session() as conn:
                gate.wait(5)
                return stock(conn, "receive", ["shared"], self.va, key=key)
        with ThreadPoolExecutor(2) as pool:
            attempts = [pool.submit(receive) for _ in range(2)]
            self.assertEqual(attempts[0].result(), attempts[1].result())
        with self.session() as conn:
            self.assertEqual(scalar(conn, "SELECT count(*) FROM fv.stock_operation"), 1)
            self.assertEqual(scalar(conn, "SELECT quantity FROM fv.available"), 1)

    def test_republication_keeps_stock_and_hides_drafts(self):
        with self.session() as conn:
            stock(conn, "receive", ["T"], self.va)
        with psycopg.connect(**self.db) as admin:
            admin.execute("""INSERT INTO fv.edition(store_id,variant_id,revision,style_id,
                brand,collection,category,garment_type,colour,size_label,size_system)
                SELECT store_id,variant_id,2,style_id,brand,collection,category,
                       garment_type,colour,size_label,size_system
                FROM fv.edition WHERE store_id=%s""", (self.a,))
        with self.session(actor=self.phone,kind="device") as phone:
            self.assertEqual(phone.execute("SELECT revision FROM fv.edition").fetchall(), [(1,)])
        with psycopg.connect(**self.db) as admin:
            admin.execute("UPDATE fv.edition SET retired_at=now() WHERE store_id=%s AND revision=1",(self.a,))
            admin.execute("UPDATE fv.edition SET published_at=now() WHERE store_id=%s AND revision=2",(self.a,))
        with self.session(actor=self.phone,kind="device") as phone:
            self.assertEqual(phone.execute("SELECT revision,quantity FROM fv.available").fetchall(), [(2,1)])

    def test_chart_separates_garment_and_body_and_rejects_reversed_range(self):
        with psycopg.connect(**self.db) as admin:
            self.assertIsNotNone(scalar(admin, "SELECT to_regclass('fv.chart_value')"))
            sql = """INSERT INTO fv.chart_value(store_id,variant_id,revision,dimension,
                landmark,basis,source_unit,source_value,min_cm,max_cm,source_ref)
                VALUES (%s,%s,1,'chest','underarm',%s,'cm',%s,%s,%s,'test chart')"""
            admin.execute(sql,(self.a,self.va,'garment_flat','52',52,52))
            admin.execute(sql,(self.a,self.va,'body','96-101',96,101))
            with self.assertRaises(errors.CheckViolation), admin.transaction():
                admin.execute(sql,(self.a,self.va,'garment','120-108',120,108))
            with self.assertRaises(errors.ForeignKeyViolation), admin.transaction():
                admin.execute(sql,(self.b,self.va,'body','96-101',96,101))
        with self.session(actor=self.phone,kind="device") as phone:
            self.assertEqual(scalar(phone,"SELECT min_cm FROM fv.chart_value WHERE basis='body'"),96)
            self.assertEqual(scalar(phone,"SELECT max_cm FROM fv.chart_value WHERE basis='garment_flat'"),52)

    def start_fitting(self, conn):
        self.assertIsNotNone(scalar(conn, "SELECT to_regclass('fv.fitting')"))
        return scalar(conn, """INSERT INTO fv.fitting(collection,category,requested_type)
                      VALUES ('men','formal','shirt') RETURNING id""")

    def test_manual_protocol_isolates_legacy_definers(self):
        with self.session(actor=self.phone,kind="device") as phone:
            phone.execute("SET LOCAL fv.fitting_api='2'")
            fid = self.start_fitting(phone)
            sid = scalar(phone, """INSERT INTO fv.shortlist
                (fitting_id,revision,rules_version,stock_revision,presentation)
                VALUES(%s,1,'fixture',0,'{"looks":[{}]}') RETURNING id""", (fid,))
            phone.execute("UPDATE fv.fitting SET display_version=1, show_on_device=true")
            phone.execute("SET LOCAL fv.fitting_api='1'")
            self.assertEqual(scalar(phone, "SELECT count(*) FROM fv.fitting"), 0)
            self.assertEqual(scalar(phone, "SELECT count(*) FROM fv.shortlist"), 0)
            for query, args in [
                ("SELECT fv.revise_fitting(%s,1,'men','formal','shirt')", (fid,)),
                ("SELECT fv.finish_fitting(%s,1)", (fid,)),
                ("SELECT fv.issue_handoff(%s,%s)", (sid,secrets.token_bytes(32))),
            ]:
                with self.assertRaises(errors.RaiseException), phone.transaction():
                    phone.execute(query, args)
            phone.execute("SET LOCAL fv.fitting_api='2'")
            self.assertTrue(scalar(phone, "SELECT show_on_device FROM fv.fitting"))
            phone.execute("SELECT fv.revise_fitting(%s,1,'men','formal','shirt')",(fid,))
            self.assertEqual(phone.execute(
                "SELECT revision,display_version,show_on_device FROM fv.fitting"
            ).fetchone(), (2,0,False))

    def test_manual_cleanup_respects_store_source_and_transaction(self):
        # Fitting IDs are unique within one store only. Seed a deliberate
        # collision and check storage without the device visibility filter.
        fid, other_phone, sid, outfit, key = [uuid4() for _ in range(5)]
        with psycopg.connect(**self.db) as admin:
            admin.execute("""INSERT INTO fv.device(store_id,id,expires_at)
                          VALUES (%s,%s,now()+interval '1 day')""", (self.b, other_phone))
            for store, device in [(self.a, self.phone), (self.b, other_phone)]:
                admin.execute("""INSERT INTO fv.fitting
                    (store_id,id,device_id,api_version,collection,category,requested_type)
                    VALUES (%s,%s,%s,2,'men','formal','shirt')""", (store, fid, device))
                admin.execute("""INSERT INTO fv.shortlist
                    (store_id,id,fitting_id,revision,rules_version,stock_revision)
                    VALUES (%s,%s,%s,1,'fixture',0)""", (store, sid, fid))
                admin.execute("""INSERT INTO fv.outfit(store_id,id,shortlist_id,rank)
                    VALUES (%s,%s,%s,1)""", (store, outfit, sid))
                admin.execute("""INSERT INTO fv.look_item
                    (store_id,outfit_id,variant_id,edition_revision,item_role,fit_status,
                     evidence,available_at_ranking)
                    VALUES (%s,%s,%s,1,'requested','chart_match','{}',true)""",
                    (store, outfit, self.va if store == self.a else self.vb))
                admin.execute("""INSERT INTO fv.fitting_command
                    (store_id,device_id,fitting_id,operation,request_key,fingerprint,revision,display_version)
                    VALUES (%s,%s,%s,'rank',%s,%s,1,0)""",
                    (store, device, fid, key, secrets.token_bytes(32)))
                for source in ("manual", "photo"):
                    admin.execute("""INSERT INTO fv.observation
                        (store_id,fitting_id,revision,dimension,source,amount,unit)
                        VALUES (%s,%s,1,'waist',%s,80,'cm')""", (store, fid, source))

        with self.session(actor=self.phone, kind="device") as phone:
            phone.execute("SET LOCAL fv.fitting_api='2'")
            with self.assertRaises(errors.InsufficientPrivilege), phone.transaction():
                phone.execute("DELETE FROM fv.observation WHERE fitting_id=%s", (fid,))
            self.assertFalse(scalar(phone, """SELECT has_function_privilege(
                'fv_backend','fv.discard_manual_inputs()','EXECUTE')"""))
            with phone.transaction(force_rollback=True):
                phone.execute("SELECT fv.finish_fitting(%s,1)", (fid,))
            self.assertEqual(scalar(phone, "SELECT count(*) FROM fv.observation"), 2)
            self.assertEqual(scalar(phone, "SELECT count(*) FROM fv.look_item"), 1)
            phone.execute("SELECT fv.finish_fitting(%s,1)", (fid,))

        with psycopg.connect(**self.db) as admin:
            rows = admin.execute("""SELECT store_id,source FROM fv.observation
                                 WHERE fitting_id=%s""", (fid,)).fetchall()
            self.assertCountEqual(rows, [(self.a, "photo"), (self.b, "manual"), (self.b, "photo")])
            self.assertEqual(admin.execute("""SELECT store_id FROM fv.look_item
                WHERE outfit_id=%s""", (outfit,)).fetchall(), [(self.b,)])
            self.assertCountEqual(admin.execute("""SELECT store_id,fingerprint IS NULL
                FROM fv.fitting_command WHERE request_key=%s""", (key,)).fetchall(),
                [(self.a, True), (self.b, False)])

    def test_idle_cleanup_without_phone_traffic(self):
        # One valid visit, two independent expiry clocks, one legacy visit
        # and one expired visit in another store. Use real competing sessions.
        idle, hard, fresh, legacy, foreign = [uuid4() for _ in range(5)]
        with psycopg.connect(**self.db) as admin:
            for dev in (idle, hard, fresh, legacy, foreign):
                store = self.b if dev == foreign else self.a
                admin.execute("""INSERT INTO fv.device(store_id,id,expires_at)
                    VALUES (%s,%s,now()+interval '1 day')""", (store, dev))
                admin.execute("""INSERT INTO fv.fitting
                    (store_id,id,device_id,api_version,collection,category,requested_type,
                     started_at,last_activity_at,show_on_device,display_version)
                    VALUES (%s,%s,%s,%s,'men','formal','shirt',
                            now() - %s * interval '1 minute',now() - %s * interval '1 minute',true,1)""",
                    (store, dev, dev, 1 if dev == legacy else 2,
                     16 if dev == hard else 4, 0 if dev in (hard, fresh) else 3))
                admin.execute("""INSERT INTO fv.observation
                    (store_id,fitting_id,revision,dimension,source,amount,unit)
                    VALUES (%s,%s,1,'waist','manual',80,'cm')""", (store, dev))

        sweep = "SELECT fv.expire_manual_fittings(%s)"
        with self.session(actor=self.phone, kind="device") as phone:
            with self.assertRaises(errors.InsufficientPrivilege), phone.transaction():
                phone.execute(sweep, (self.a,))
        with psycopg.connect(**self.db) as runner:
            runner.execute("SET LOCAL ROLE fv_owner")
            runner.execute("SET LOCAL fv.fitting_api='1'")
            runner.execute("SET LOCAL lock_timeout='1s'")
            with psycopg.connect(**self.db) as busy:
                busy.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s::text,0))", (idle,))
                busy.execute("SELECT id FROM fv.fitting WHERE id=%s FOR UPDATE", (hard,))
                self.assertEqual(scalar(runner, sweep, (self.a,)), 0)
            self.assertEqual(scalar(runner, sweep, (self.a,)), 2)
            self.assertEqual(scalar(runner, sweep, (self.a,)), 0)
            self.assertEqual(scalar(runner, "SELECT fv.fitting_api()"), 1)
        with psycopg.connect(**self.db) as admin:
            for dev in (idle, hard, fresh, legacy, foreign):
                closed = dev in (idle, hard)
                row = admin.execute("""SELECT ended_at IS NOT NULL, show_on_device,
                    EXISTS (SELECT FROM fv.observation WHERE fitting_id=f.id)
                    FROM fv.fitting f WHERE id=%s""", (dev,)).fetchone()
                self.assertEqual(row, (closed, not closed, not closed))

    def test_expiry_batch_bound(self):
        with psycopg.connect(**self.db) as runner:
            runner.execute("SET LOCAL ROLE fv_owner")
            runner.execute("""WITH fleet AS (
                INSERT INTO fv.device(store_id,id,expires_at)
                SELECT %s,gen_random_uuid(),now()+interval '1 day' FROM generate_series(1,101)
                RETURNING store_id,id
            )
            INSERT INTO fv.fitting(store_id,device_id,api_version,collection,category,
                                   requested_type,started_at,last_activity_at)
            SELECT store_id,id,2,'men','formal','shirt',
                   now()-interval '5 minutes',now()-interval '3 minutes' FROM fleet""", (self.a,))
        for expected in (100, 1, 0):
            with psycopg.connect(**self.db) as runner:
                runner.execute("SET LOCAL ROLE fv_owner")
                self.assertEqual(scalar(runner, "SELECT fv.expire_manual_fittings(%s)",
                                        (self.a,)), expected)

    def test_single_active_fitting_and_separate_label_and_measurement(self):
        with self.session(actor=self.phone,kind="device") as phone:
            fid = self.start_fitting(phone)
            with self.assertRaises(errors.UniqueViolation), phone.transaction():
                self.start_fitting(phone)
            sql = """INSERT INTO fv.observation(fitting_id,revision,dimension,source,
                       size_label,size_system,amount,unit) VALUES (%s,1,'waist',%s,%s,%s,%s,%s)"""
            phone.execute(sql,(fid,'label','32','brand-waist',None,None))
            with self.assertRaises(errors.CheckViolation), phone.transaction():
                phone.execute(sql,(fid,'manual',None,None,32,None))
            phone.execute(sql,(fid,'manual',None,None,32,'in'))
            self.assertEqual(scalar(phone,"SELECT count(*) FROM fv.observation"),2)
            phone.execute("SELECT fv.revise_fitting(%s,1,'men','formal','full_set')",(fid,))
            self.assertEqual(scalar(phone,"SELECT count(*) FROM fv.observation"),0)
            with self.assertRaises(errors.InsufficientPrivilege), phone.transaction():
                phone.execute(sql,(fid,'manual',None,None,90,'cm'))
            with self.assertRaises(errors.RaiseException), phone.transaction():
                phone.execute("SELECT fv.finish_fitting(%s,1)",(fid,))
            phone.execute("SELECT fv.finish_fitting(%s,2)", (fid,))
        # Legacy v1 inputs still follow the separate saved-list policy.
        with psycopg.connect(**self.db) as admin:
            self.assertEqual(scalar(admin, """SELECT count(*) FROM fv.observation
                WHERE store_id=%s AND fitting_id=%s""", (self.a, fid)), 2)

    def test_shortlist_requires_live_stock_at_insertion_and_keeps_history(self):
        with self.session(actor=self.phone,kind="device") as phone:
            fid = self.start_fitting(phone)
            sid = scalar(phone,"""INSERT INTO fv.shortlist(fitting_id,revision,rules_version,stock_revision)
                               VALUES (%s,1,'demo',0) RETURNING id""",(fid,))
            outfit = scalar(phone,"INSERT INTO fv.outfit(shortlist_id,rank) VALUES (%s,1) RETURNING id",(sid,))
            add = """INSERT INTO fv.look_item(outfit_id,variant_id,edition_revision,
                       item_role,fit_status,evidence,available_at_ranking)
                       VALUES (%s,%s,1,'requested','fit_unconfirmed','{}',true)"""
            with self.assertRaises(errors.InsufficientPrivilege), phone.transaction():
                phone.execute(add,(outfit,self.va))
            with self.session() as staff:
                stock(staff,"receive",["S"],self.va)
            phone.execute(add,(outfit,self.va))
            with self.session() as staff:
                stock(staff,"sale",["S"])
            self.assertEqual(scalar(phone,"SELECT count(*) FROM fv.available"),0)
            self.assertEqual(scalar(phone,"SELECT count(*) FROM fv.look_item"),1)

    def test_private_shortlist_clears_on_finish_and_rejects_foreign_variant(self):
        with self.session() as staff:
            stock(staff,"receive",["local"],self.va)
        with self.session(actor=self.phone,kind="device") as phone:
            fid = self.start_fitting(phone)
            phone.execute("""INSERT INTO fv.observation(fitting_id,revision,dimension,source,amount,unit)
                             VALUES (%s,1,'chest','manual',98,'cm')""",(fid,))
            sid = scalar(phone,"""INSERT INTO fv.shortlist(fitting_id,revision,rules_version,stock_revision)
                               VALUES (%s,1,'demo',0) RETURNING id""",(fid,))
            outfit = scalar(phone,"INSERT INTO fv.outfit(shortlist_id,rank) VALUES (%s,1) RETURNING id",(sid,))
            with self.assertRaises(errors.CheckViolation), phone.transaction():
                phone.execute("INSERT INTO fv.outfit(shortlist_id,rank) VALUES (%s,11)",(sid,))
            insert = """INSERT INTO fv.look_item(outfit_id,variant_id,edition_revision,
                          item_role,fit_status,evidence,available_at_ranking)
                          VALUES (%s,%s,1,'requested','fit_unconfirmed','{}',true)"""
            with self.assertRaises(errors.InsufficientPrivilege), phone.transaction():
                phone.execute(insert,(outfit,self.vb))
            phone.execute(insert,(outfit,self.va))
            self.assertEqual(scalar(phone,"SELECT count(*) FROM fv.look_item"),1)
        second=uuid4()
        with psycopg.connect(**self.db) as admin:
            admin.execute("""INSERT INTO fv.device (store_id,id,expires_at)
                             VALUES (%s,%s,now()+interval '1 day')""", (self.a,second))
        def check_private(c):
            for table in ("fitting","observation","shortlist","outfit","look_item"):
                self.assertEqual(scalar(c,"SELECT count(*) FROM fv."+table),0,table)
        with self.session(actor=second,kind="device") as another:
            check_private(another)
        with self.session() as staff:
            check_private(staff)
        with self.session(actor=self.phone,kind="device") as phone:
            phone.execute("SELECT fv.finish_fitting(%s,1)",(fid,))
            phone.execute("SELECT fv.finish_fitting(%s,1)",(fid,))
            check_private(phone)
            self.assertNotEqual(self.start_fitting(phone),fid)
            self.assertEqual(scalar(phone,"SELECT count(*) FROM fv.look_item"),0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
