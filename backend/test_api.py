"""Exercise the real ASGI application and a fresh local PostgreSQL server."""

import asyncio
import secrets
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / ".deps"), str(ROOT.parent / "database")]
import httpx
import psycopg
import replay_public
from fashion_api import chart_review, contracts, expiry, fittings
from fashion_api.main import create_app
from psycopg import sql
from test_database import cluster

SELECT = {"collection": "men", "category": "formal", "requested_type": "shirt"}
CHEST = {"source": "manual", "dimension": "chest", "amount": 98, "unit": "cm"}
WAIST = {
    "source": "label",
    "dimension": "waist",
    "size_label": "32",
    "size_system": "waist-us",
}
ANALYSE = {"revision": 1, "observations": [CHEST, WAIST]}
SHIRT_CHART = {
    "supplier_key": "shirtM",
    "brand": "Test",
    "style_id": "shirt",
    "collection": "men",
    "category": "formal",
    "colour": "grey",
    "garment_type": "shirt",
    "size_label": "M",
    "size_system": "alpha",
    "size_market": "IN",
    "dimension": "chest",
    "landmark": "underarm",
    "basis": "body",
    "source_unit": "cm",
    "source_value": "96-101",
    "source_ref": "synthetic",
}
PANT_CHART = dict(
    SHIRT_CHART,
    supplier_key="trousers32",
    style_id="trousers",
    garment_type="trousers",
    size_label="32",
    size_system="waist-us",
    dimension="waist",
    landmark="waistline",
    source_value="80-83",
)


class PublishedChartChecks(unittest.TestCase):
    """Offline interval examples only. No catalogue import or fit claim."""

    def test_manual_stock_subsets_at_public_boundaries(self):
        # Independent hundredths-of-cm oracle. Evaluate every stock subset
        # at each endpoint and one tick either side, in both source columns.
        counts = {"none": 0, "unique": 0, "ambiguous": 0, "mixed": 0}
        for style in ("IM33", "IM26", "T25/2965M"):
            garment = replay_public.CHARTS[style][2]
            dimension = "chest" if garment == "shirt" else "waist"
            table = replay_public.CHARTS[style][-1]
            for column, rows in enumerate(replay_public.columns(style)):
                bounds = [
                    (a * 100, b * 100) if column == 0 else (c * 254, d * 254)
                    for _, a, b, c, d in table
                ]
                points = sorted(
                    {v + d for pair in bounds for v in pair for d in (-1, 0, 1)}
                )
                for mask in range(1 << len(rows)):
                    keys = [i for i in range(len(rows)) if mask & (1 << i)]
                    stock = [rows[i] for i in keys]
                    for point in points:
                        obs = contracts.Manual(
                            source="manual",
                            dimension=dimension,
                            amount=Decimal(point) / 100,
                            unit="cm",
                        )
                        matches = [
                            table[i][0]
                            for i in keys
                            if bounds[i][0] <= point <= bounds[i][1]
                        ]
                        expected = (
                            []
                            if not matches
                            else [matches[0] if len(matches) == 1 else None]
                        )
                        selected = fittings.candidates(stock, {dimension: obs}).get(
                            garment, []
                        )
                        actual = [
                            r["size_label"] if status == "chart_match" else None
                            for r, status, _ in selected
                        ]
                        self.assertEqual(actual, expected, (style, column, mask, point))
                        counts[
                            "unique"
                            if len(matches) == 1
                            else ("ambiguous" if matches else "none")
                        ] += 1
                    if len(keys) < 2:
                        continue
                    # A mismatched peer can be the chosen or excluded size.
                    for field, wrong in (
                        ("size_market", "US"),
                        ("size_system", "other"),
                    ):
                        mixed = [{**stock[0], field: wrong}, *stock[1:]]
                        for i in (keys[0], keys[-1]):
                            obs = contracts.Manual(
                                source="manual",
                                dimension=dimension,
                                amount=Decimal(sum(bounds[i])) / 200,
                                unit="cm",
                            )
                            for order in (mixed, mixed[::-1]):
                                (choice,) = fittings.candidates(
                                    order, {dimension: obs}
                                )[garment]
                                self.assertEqual(
                                    choice[1],
                                    "fit_unconfirmed",
                                    (style, mask, i, field),
                                )
                                counts["mixed"] += 1
        self.assertEqual(
            counts, {"none": 36608, "unique": 19200, "ambiguous": 256, "mixed": 8864}
        )

    def test_reject_incompatible_selector_and_disjoint_columns(self):
        flags = replay_public.conflicts("T17/6457M")
        self.assertEqual(
            flags["disjoint_units"],
            ["XS", "S", "M", "L", "XL", "2XL", "3XL", "4XL", "5XL"],
        )
        self.assertTrue(flags["selector_mismatch"])
        with self.assertRaisesRegex(ValueError, "chart_conflict"):
            replay_public.manual_pair("T17/6457M", Decimal(82))
        for style in ("IM33", "IM26", "T25/2965M"):
            self.assertEqual(replay_public.conflicts(style)["disjoint_units"], [])
            self.assertIsNone(replay_public.conflicts(style)["selector_mismatch"])

    def test_two_brand_points_and_conflicts(self):
        for style, cm, labels in (
            ("IM33", 92, ("M", "M")),
            ("T25/2965M", 92, ("S", "S")),
            ("T25/2965M", 132, (None, "3XL")),
            ("IM33", 95, ("M", None)),
            ("IM26", 82, ("M", "M")),
            ("IM26", 78, (None, None)),
            ("IM33", 98, (None, None)),
            ("T25/2965M", 98, ("M", "M")),
        ):
            with self.subTest(style=style, cm=cm):
                self.assertEqual(replay_public.manual_pair(style, Decimal(cm)), labels)
        with self.assertRaises(KeyError):
            replay_public.columns("not-a-style")

    def test_oxford_overlapping_and_missing_ranges(self):
        # Independent tenths-of-mm oracle, retaining overlapping neighbours.
        metric = [
            (8100, 8600),
            (8700, 9400),
            (9700, 10200),
            (10400, 10900),
            (11200, 11700),
            (11900, 12500),
            (12600, 13200),
            (13200, 13700),
            (14200, 14700),
        ]
        inches = [
            (8128, 8636),
            (8890, 9398),
            (9652, 10160),
            (10414, 10922),
            (11176, 11684),
            (11938, 12446),
            (12700, 13208),
            (13208, 13716),
            (14224, 14732),
        ]

        def unique(ranges, tick):
            hit = [
                i
                for i, (low, high) in enumerate(ranges)
                if low <= tick + 100 and high >= tick - 100
            ]
            if len(hit) == 1:
                i = hit[0]
                if ranges[i][0] <= tick - 100 and tick + 100 <= ranges[i][1]:
                    return i
            return None

        columns = replay_public.columns("T25/2965M")
        for mm in replay_public.CENTRES:
            a, b = unique(metric, mm * 10), unique(inches, mm * 10)
            expected = (
                "disagree"
                if a != b
                else ("neither_unique" if a is None else "same_unique")
            )
            self.assertEqual(
                chart_review.compare_columns(
                    *columns, Decimal(mm) / 10, error_mm=Decimal(10)
                ),
                expected,
                mm,
            )

    @staticmethod
    def india_columns(style):
        # Public black styles for offline comparison only. The dimension
        # names do not establish the anatomical landmarks required by a store.
        if style == "2714":
            url = "https://www.jockey.in/products/super-combed-cotton-rich-round-neck-half-sleeve-t-shirt-black-2714"
            garment = "shirt"
            pairs = [(80, 31), (90, 35), (100, 39), (110, 43), (120, 47)]
        else:
            url = "https://www.jockey.in/products/super-combed-cotton-rich-trackpant-with-zipper-pockets-and-stayfresh-treatment-black-sp27"
            garment = "trousers"
            pairs = [(70, 28), (80, 31), (90, 35), (100, 39), (110, 43)]
        metric, inches = [], []
        for label, (cm, inch) in zip(("S", "M", "L", "XL", "XXL"), pairs, strict=True):
            common = {
                "brand": "Jockey",
                "style_id": style,
                "colour": "black",
                "size_market": "IN",
                "size_system": "alpha",
                "size_label": label,
                "garment_type": garment,
                "source_ref": url,
                "variant_id": label,
            }
            metric.append(
                dict(
                    common,
                    source_unit="cm",
                    source_value=f"{cm}-{cm + 5}",
                    min_cm=Decimal(cm),
                    max_cm=Decimal(cm + 5),
                )
            )
            inches.append(
                dict(
                    common,
                    source_unit="in",
                    source_value=f"{inch}-{inch + 2}",
                    min_cm=Decimal(inch * 254) / 100,
                    max_cm=Decimal((inch + 2) * 254) / 100,
                )
            )
        return metric, inches

    def test_india_chart_sweep_against_tenths_of_mm(self):
        # Centres in whole mm. Published limits below are in tenths of mm.
        # Independent of Decimal source parsing and normalized DB columns.
        tables = {
            "2714": (
                (8000, 9000, 10000, 11000, 12000),
                (7874, 8890, 9906, 10922, 11938),
            ),
            "SP27": (
                (7000, 8000, 9000, 10000, 11000),
                (7112, 7874, 8890, 9906, 10922),
            ),
        }

        def oracle(starts, width, centre):
            return next(
                (
                    i
                    for i, start in enumerate(starts)
                    if start + 100 <= centre <= start + width - 100
                ),
                None,
            )

        for style, (metric, imperial) in tables.items():
            columns = self.india_columns(style)
            for mm in range(680, 1271):
                a, b = oracle(metric, 500, mm * 10), oracle(imperial, 508, mm * 10)
                expected = (
                    "disagree"
                    if a != b
                    else ("neither_unique" if a is None else "same_unique")
                )
                self.assertEqual(
                    chart_review.compare_columns(
                        *columns, Decimal(mm) / 10, error_mm=Decimal(10)
                    ),
                    expected,
                    (style, mm),
                )

    def test_dual_columns_disagreement_and_unknown_bound(self):
        check = chart_review.compare_columns
        cm, inch = self.india_columns("2714")
        self.assertEqual(check(cm, inch, Decimal(90), error_mm=Decimal(10)), "disagree")
        self.assertEqual(
            check(cm, inch[::-1], Decimal(92), error_mm=Decimal(10)), "same_unique"
        )
        self.assertEqual(check(cm, inch, Decimal(92), error_mm=None), "neither_unique")
        self.assertEqual(
            check(cm, inch, Decimal(97), error_mm=Decimal(10)), "neither_unique"
        )
        for bad in ([], inch[:-1], inch + [inch[0]], cm, self.india_columns("SP27")[1]):
            with self.assertRaises(chart_review.ReviewError):
                check(cm, bad, Decimal(92), error_mm=Decimal(10))
        for key, value in (
            ("size_market", "US"),
            ("basis", "garment"),
            ("dimension", "waist"),
            ("landmark", "waistline"),
            ("style_id", "other"),
            ("source_ref", ""),
            ("min_cm", Decimal(80)),
            ("size_label", "XS"),
            ("colour", "white"),
        ):
            with self.assertRaises(chart_review.ReviewError):
                check(
                    cm,
                    [dict(inch[0], **{key: value}), *inch[1:]],
                    Decimal(92),
                    error_mm=Decimal(10),
                )

    @staticmethod
    def chart_rows():
        # Separate rules per published table. The normalized cm endpoints
        # below are independently supplied, never computed by the matcher.
        tables = (
            (
                "https://www.nike.com/size-fit/mens_tops_alpha",
                "in",
                (
                    ("M", "37.5-41", "95.25", "104.14"),
                    ("L", "41-44", "104.14", "111.76"),
                ),
            ),
            (
                "https://www.nike.com/gb/size-fit/mens-tops-asian-alpha",
                "in",
                (
                    ("M", "36-38", "91.44", "96.52"),
                    ("L", "38-40.5", "96.52", "102.87"),
                    ("XL", "40.5-43", "102.87", "109.22"),
                ),
            ),
            (
                "https://www.adidas.com/us/help/size_charts/men-shirts_tops",
                "cm",
                (
                    ("M", "93-100", "93", "100"),
                    ("L", "101-108", "101", "108"),
                ),
            ),
        )
        for url, unit, sizes in tables:
            yield (
                url,
                [
                    {
                        "source_ref": url,
                        "source_unit": unit,
                        "source_value": value,
                        "min_cm": Decimal(low),
                        "max_cm": Decimal(high),
                        "garment_type": "shirt",
                        "size_label": label,
                        "variant_id": label,
                        "style_id": "fixture",
                        "colour": "fixture",
                        "brand": "fixture",
                    }
                    for label, value, low, high in sizes
                ],
            )

    def test_trial_chest_by_market(self):
        # Hand-checked with a full 10 mm margin on either side.
        cases = (
            ("38", "96.52", ("M", None, "M")),
            ("39", "99.06", ("M", "L", None)),
            ("39.5", "100.33", ("M", "L", None)),
            ("40", "101.6", ("M", "L", None)),
            ("41", "104.14", (None, "XL", "L")),
        )
        for index, (url, rows) in enumerate(self.chart_rows()):
            for inches, cm, expected in cases:
                for unit, value in (("cm", cm), ("in", inches)):
                    with self.subTest(source=url, value=value, unit=unit):
                        result = fittings.trial_candidates(
                            rows, "chest", Decimal(value), unit, error_mm=Decimal(10)
                        )
                        ((row, status, _),) = result["shirt"]
                        if expected[index] is None:
                            self.assertEqual(status, "fit_unconfirmed")
                        else:
                            self.assertEqual(
                                (status, row["size_label"]),
                                ("chart_match", expected[index]),
                            )

    def test_trial_waist_boundaries_and_competitors(self):
        _, example = next(self.chart_rows())

        def band(low, high, label):
            return dict(
                example[0],
                garment_type="trousers",
                source_unit="cm",
                source_value=f"{low}-{high}",
                min_cm=Decimal(low),
                max_cm=Decimal(high),
                size_label=label,
                variant_id=label,
            )

        a, b = band("80", "83", "A"), band("83", "86", "B")

        def pick(value, rows, error=Decimal(10)):
            choices = fittings.trial_candidates(
                rows, "waist", Decimal(value), "cm", error_mm=error
            )
            if not choices:
                return "excluded"
            ((row, status, _),) = choices["trousers"]
            return row["size_label"] if status == "chart_match" else status

        # Independent integer oracle, in tenths of a millimetre.
        for n in range(7899, 8702):
            expected = "fit_unconfirmed"
            if n < 7900 or n > 8700:
                expected = "excluded"
            elif 8100 <= n < 8200:
                expected = "A"
            elif 8400 < n <= 8500:
                expected = "B"
            self.assertEqual(pick(Decimal(n) / 100, [b, a]), expected, n)
        for other in (
            band("81.4", "81.6", "C"),
            dict(b, min_cm=None),
            dict(b, source_ref=""),
        ):
            self.assertEqual(pick("81.5", [a, other]), "fit_unconfirmed")
        self.assertEqual(pick("82", [a, b], Decimal("0.1")), "fit_unconfirmed")
        self.assertEqual(pick("82", [a]), "A")
        for error in (
            None,
            True,
            Decimal("NaN"),
            Decimal("Infinity"),
            Decimal(-1),
            Decimal(0),
            Decimal("10.001"),
        ):
            self.assertEqual(pick("81.5", [a], error), "fit_unconfirmed")
        for site, value, unit in (
            ("hip", "81", "cm"),
            ("waist", "NaN", "cm"),
            ("waist", "0", "cm"),
            ("waist", "81", "mm"),
        ):
            with self.assertRaises(ValueError):
                fittings.trial_candidates(
                    [a], site, Decimal(value), unit, error_mm=Decimal(10)
                )

    def test_market_specific_chest_examples(self):
        # None is an ambiguous pair. An empty string is a gap with no match.
        cases = (
            ("38", "96.52", ("M", None, "M")),
            ("39", "99.06", ("M", "L", "M")),
            ("39.5", "100.33", ("M", "L", "")),
            ("40", "101.6", ("M", "L", "L")),
            ("41", "104.14", (None, "XL", "L")),
        )
        for table_index, (url, rows) in enumerate(self.chart_rows()):
            for inches, cm, labels in cases:
                for entry_unit, amount in (("cm", cm), ("in", inches)):
                    with self.subTest(source=url, value=amount, unit=entry_unit):
                        chest = contracts.Manual(
                            dimension="chest",
                            source="manual",
                            amount=Decimal(amount),
                            unit=entry_unit,
                        )
                        choices = fittings.candidates(rows, {"chest": chest})
                        expected = labels[table_index]
                        if expected == "":
                            self.assertFalse(choices)
                            continue
                        ((row, status, reason),) = choices["shirt"]
                        if expected is None:
                            self.assertEqual(
                                (status, reason), ("fit_unconfirmed", "ambiguous_range")
                            )
                        else:
                            self.assertEqual(
                                (status, row["size_label"]), ("chart_match", expected)
                            )


class ApiChecks(unittest.TestCase):
    shirt_colour = "grey"
    shirt_chart = SHIRT_CHART

    @classmethod
    def setUpClass(cls):
        cm = cluster()
        cls.admin = cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)
        password = secrets.token_urlsafe(32)
        with psycopg.connect(**cls.admin, autocommit=True) as conn:
            for f in sorted((ROOT.parent / "database/migrations").glob("*.sql")):
                conn.execute(f.read_text(encoding="utf8"))
            conn.execute(
                sql.SQL(
                    "CREATE ROLE test_service LOGIN NOINHERIT PASSWORD {} IN ROLE fv_backend"
                ).format(sql.Literal(password))
            )
        cls.db = dict(cls.admin, user="test_service", password=password)
        cls.app = create_app(cls.db, secrets.token_bytes(32))

    def setUp(self):
        self.shop, self.phone, self.other = uuid4(), uuid4(), uuid4()
        self.tokens = {}
        self.cookies = {}
        self.reviewers = {}
        with psycopg.connect(**self.admin) as c:
            for name, shop in [("a", self.shop), ("b", self.other)]:
                c.execute("INSERT INTO fv.store(id,name) VALUES (%s,%s)", (shop, name))
                for u, role in [("staff", "owner"), ("cash", "cashier")]:
                    actor = uuid4()
                    self.reviewers[name + u] = actor
                    c.execute(
                        "INSERT INTO fv.membership(store_id,account_id,staff_role) VALUES (%s,%s,%s)",
                        (shop, actor, role),
                    )
                    self.session(c, name + u, "staff", actor, shop)
                for i in range(2):
                    dev = self.phone if name == "a" and i == 0 else uuid4()
                    c.execute(
                        "INSERT INTO fv.device(store_id,id,expires_at) VALUES (%s,%s,now()+interval '1 day')",
                        (shop, dev),
                    )
                    self.session(c, f"{name}{i}", "device", dev, shop)
            self.session(c, "me", "shopper", uuid4(), None)
            self.session(c, "other", "shopper", uuid4(), None)
            self.shirt = self.product(c, self.shop, "shirt", "M", "alpha")
            self.pant = self.product(c, self.shop, "trousers", "32", "waist-us")
            self.foreign = self.product(c, self.other, "shirt", "M", "alpha")
            c.execute(
                """INSERT INTO fv.chart_value
                    (store_id,variant_id,revision,dimension,landmark,basis,source_unit,source_value,min_cm,max_cm,source_ref)
                    VALUES (%s,%s,1,'chest','underarm','body','cm','96-101',96,101,'synthetic'),
                           (%s,%s,1,'waist','waistline','body','cm','80-83',80,83,'synthetic')""",
                (self.shop, self.shirt, self.shop, self.pant),
            )
            self.owner = self.reviewers["astaff"]
            self.shirt_review = chart_review.approve(
                c, self.shop, self.shirt, 1, self.owner, self.shirt_chart
            )
            self.pant_review = chart_review.approve(
                c, self.shop, self.pant, 1, self.owner, PANT_CHART
            )

    def session(self, c, name, kind, actor, store):
        token = secrets.token_urlsafe(32)
        self.tokens[name] = token
        c.execute(
            """INSERT INTO fv.api_session(digest,kind,actor_id,store_id,expires_at)
                     VALUES (%s,%s,%s,%s,now()+interval '1 day')""",
            (sha256(token.encode()).digest(), kind, actor, store),
        )

    def product(self, c, shop, kind, size, system, *, supplier_key=None):
        vid = uuid4()
        c.execute(
            "INSERT INTO fv.variant(store_id,id,supplier_key) VALUES (%s,%s,%s)",
            (shop, vid, supplier_key or kind + size),
        )
        c.execute(
            """INSERT INTO fv.edition(store_id,variant_id,revision,style_id,brand,collection,category,
                  garment_type,colour,size_label,size_system,display_code,published_at,size_market)
                  VALUES (%s,%s,1,%s,'Test','men','formal',%s,%s,%s,%s,%s,now(),'IN')""",
            (
                shop,
                vid,
                kind,
                kind,
                self.shirt_colour if kind == "shirt" else "grey",
                size,
                system,
                "item-" + kind,
            ),
        )
        return str(vid)

    def call(
        self, who, path, body=None, status=200, key=None, browser=None, *, version=1
    ):
        async def send():
            headers = {}
            if who:
                headers["Authorization"] = "Bearer " + self.tokens.get(who, who)
            if body is not None:
                headers["Idempotency-Key"] = key or str(uuid4())
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="https://test.invalid",
                cookies=self.cookies.get(browser),
            ) as client:
                res = await client.request(
                    "GET" if body is None else "POST",
                    f"/v{version}" + path,
                    json=body,
                    headers=headers,
                )
                if browser is not None:
                    self.cookies[browser] = client.cookies
                return res

        res = asyncio.run(send())
        if status is not None:
            self.assertEqual(res.status_code, status, res.text[:250])
        self.assertIn("no-store", res.headers.get("cache-control", ""))
        if res.status_code >= 400:
            self.assertEqual(set(res.json()), {"code", "retryable"})
        return res

    def receive(self, tag, vid):
        return self.call(
            "astaff", "/stock/receipts", {"piece_tag": tag, "variant_id": vid}
        ).json()

    def fitting(self, selection=SELECT):
        return (
            "/fittings/" + self.call("a0", "/fittings", selection).json()["fitting_id"]
        )

    def ranked(self, selection=SELECT, analysis=ANALYSE):
        prefix = self.fitting(selection)
        info = self.call("a0", prefix + "/recommendations", analysis).json()
        return prefix, info["shortlist_id"]

    def staff_issuer(self, token_key=None, issuer=None, kid="staff-2026-12"):
        """Build an app instance bound to an ephemeral staff signing key."""
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from fashion_api import staff

        self.signing = ec.generate_private_key(ec.SECP256R1())
        self.issuer = issuer or "https://staff.fv.test.invalid/auth/v1"
        self.kid = kid
        self.environment = {
            "FV_STAFF_ISSUER": self.issuer,
            "FV_STAFF_JWT_KID": kid,
            "FV_STAFF_JWT_PUBLIC_KEY": self.signing.public_key()
            .public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            .decode(),
            "FV_STAFF_TOKEN_KEY": (token_key or secrets.token_bytes(32)).hex(),
        }
        config = staff.configure(self.environment)
        self.app = create_app(self.db, secrets.token_bytes(32), config)
        return config

    def staff_jwt(
        self, subject, *, ttl=300, headers=None, alg="ES256", signer=None, **claims
    ):
        import jwt

        issued = int(time.time())
        payload = {
            "iss": self.issuer,
            "aud": "authenticated",
            "sub": str(subject),
            "role": "authenticated",
            "session_id": str(uuid4()),
            "is_anonymous": False,
            "iat": issued,
            "exp": issued + ttl,
        }
        payload.update(claims)
        head = {"kid": self.kid}
        head.update(headers or {})
        key = self.signing if alg == "ES256" and signer is None else signer
        return jwt.encode(
            {k: v for k, v in payload.items() if v is not None},
            key,
            algorithm=alg,
            headers=head,
        )

    def staff_link(self, role="owner", shop=None, issuer=None):
        account, subject = uuid4(), uuid4()
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "INSERT INTO fv.membership(store_id,account_id,staff_role) VALUES (%s,%s,%s)",
                (shop or self.shop, account, role),
            )
            c.execute(
                "INSERT INTO fv.staff_link(issuer,subject,account_id) VALUES (%s,%s,%s)",
                (issuer or self.issuer, subject, account),
            )
        return account, subject

    def test_staff_bootstrap_lists_branches_and_issues_a_branch_session(self):
        from datetime import datetime, timedelta, timezone

        self.staff_issuer()
        account, subject = self.staff_link()
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "INSERT INTO fv.membership(store_id,account_id,staff_role)"
                " VALUES (%s,%s,'cashier')",
                (self.other, account),
            )
        proof = self.staff_jwt(subject)
        listed = self.call(proof, "/memberships", version=2).json()["branches"]
        self.assertEqual(
            sorted((b["name"], b["staff_role"]) for b in listed),
            [("a", "owner"), ("b", "cashier")],
        )
        grant = self.call(
            proof, "/sessions/select-store", {"store_id": str(self.shop)}, version=2
        ).json()
        self.assertEqual(grant["staff_role"], "owner")
        self.assertEqual(grant["store_id"], str(self.shop))
        # Python 3.10 fromisoformat rejects "Z" and has no datetime.UTC.
        ends = datetime.fromisoformat(grant["expires_at"].replace("Z", "+00:00"))  # noqa: FURB162
        self.assertLessEqual(ends, datetime.now(timezone.utc) + timedelta(minutes=15))  # noqa: UP017
        # The opaque grant works on the normal API; the provider token never does.
        self.call(grant["access_token"], "/catalogue")
        self.call(grant["access_token"], "/devices", version=2)
        self.call(proof, "/catalogue", status=401)
        self.call(grant["access_token"], "/memberships", status=401, version=2)
        with psycopg.connect(**self.admin) as c:
            kept = c.execute(
                "SELECT count(*) FROM fv.api_session WHERE digest=%s AND kind='staff'",
                (sha256(grant["access_token"].encode()).digest(),),
            ).fetchone()[0]
        self.assertEqual(kept, 1)

    def test_staff_token_claims_and_keys_are_strictly_separated(self):
        from cryptography.hazmat.primitives.asymmetric import ec

        self.staff_issuer()
        _, subject = self.staff_link()
        stranger = ec.generate_private_key(ec.SECP256R1())
        refused = [
            None,
            "not-a-token",
            "a.b." + "x" * 5000,
            self.tokens["astaff"],
            self.staff_jwt(subject, alg="HS256", signer="h" * 48),
            self.staff_jwt(subject, alg="none", signer=None),
            self.staff_jwt(subject, headers={"kid": "other-key"}),
            self.staff_jwt(subject, headers={"jwk": {"kty": "EC"}}),
            self.staff_jwt(subject, signer=stranger),
            self.staff_jwt(subject, iss="https://evil.test.invalid/auth/v1"),
            self.staff_jwt(subject, aud="anon"),
            self.staff_jwt(subject, aud=["authenticated", "other"]),
            self.staff_jwt(subject, role="anon"),
            self.staff_jwt(subject, is_anonymous=True),
            self.staff_jwt(subject, is_anonymous="false"),
            self.staff_jwt(subject, ttl=-30),
            self.staff_jwt(subject, session_id=None),
            self.staff_jwt(subject, session_id="not-a-uuid"),
            self.staff_jwt(subject, sub="not-a-uuid"),
            self.staff_jwt(subject, iat="yesterday"),
            self.staff_jwt(subject, exp=None),
        ]
        for token in refused:
            self.assertEqual(
                self.call(token, "/memberships", status=401, version=2).json()["code"],
                "invalid_token" if token else "authentication_required",
            )
        self.call(
            refused[4],
            "/sessions/select-store",
            {"store_id": str(self.shop)},
            status=401,
            version=2,
        )
        self.call(self.staff_jwt(subject), "/memberships", version=2)

    def test_staff_access_needs_an_active_link_and_membership(self):
        self.staff_issuer()
        account, subject = self.staff_link()
        unlinked = self.staff_jwt(uuid4())
        choice = {"store_id": str(self.shop)}
        self.call(unlinked, "/memberships", status=403, version=2)
        self.call(unlinked, "/sessions/select-store", choice, status=403, version=2)
        proof = self.staff_jwt(subject)
        for shop in (self.other, uuid4()):
            self.call(
                proof,
                "/sessions/select-store",
                {"store_id": str(shop)},
                status=403,
                version=2,
            )
        self.call(
            proof,
            "/sessions/select-store",
            {"store_id": str(self.shop), "staff_role": "owner"},
            status=422,
            version=2,
        )
        self.call(proof, "/sessions/select-store", {}, status=422, version=2)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET revoked_at=now() WHERE account_id=%s",
                (account,),
            )
        self.assertEqual(
            self.call(proof, "/memberships", version=2).json()["branches"], []
        )
        self.call(proof, "/sessions/select-store", choice, status=403, version=2)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.staff_link SET revoked_at=now() WHERE account_id=%s",
                (account,),
            )
        self.call(proof, "/memberships", status=403, version=2)

    def test_staff_session_retry_concurrency_and_revocation(self):
        self.staff_issuer()
        account, subject = self.staff_link()
        proof = self.staff_jwt(subject)
        choice = {"store_id": str(self.shop)}
        key = str(uuid4())
        with ThreadPoolExecutor(max_workers=4) as pool:
            racing = [
                pool.submit(
                    self.call,
                    proof,
                    "/sessions/select-store",
                    choice,
                    200,
                    key,
                    version=2,
                )
                for _ in range(4)
            ]
            minted = {r.result().json()["access_token"] for r in racing}
        self.assertEqual(len(minted), 1)
        first = self.call(
            proof, "/sessions/select-store", choice, key=key, version=2
        ).json()
        again = self.call(
            proof, "/sessions/select-store", choice, key=key, version=2
        ).json()
        self.assertEqual(first, again)
        self.assertEqual({first["access_token"]}, minted)
        with psycopg.connect(**self.admin) as c:
            rows = c.execute(
                "SELECT count(*) FROM fv.api_session WHERE kind='staff' AND actor_id=%s",
                (account,),
            ).fetchone()[0]
        self.assertEqual(rows, 1)
        # The same key may never be moved to another branch.
        self.call(
            proof,
            "/sessions/select-store",
            {"store_id": str(self.other)},
            409,
            key,
            version=2,
        )
        digest = sha256(first["access_token"].encode()).digest()
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.api_session SET revoked_at=now() WHERE digest=%s", (digest,)
            )
        self.call(first["access_token"], "/catalogue", status=401)
        self.call(proof, "/sessions/select-store", choice, 403, key, version=2)
        fresh = self.call(
            proof, "/sessions/select-store", choice, key=str(uuid4()), version=2
        ).json()["access_token"]
        self.call(fresh, "/catalogue")
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.staff_link SET revoked_at=now() WHERE account_id=%s",
                (account,),
            )
        self.call(fresh, "/catalogue", status=401)
        self.call("astaff", "/catalogue")

    def test_membership_restoration_never_resurrects_old_grants(self):
        self.staff_issuer()
        account, subject = self.staff_link()
        proof = self.staff_jwt(subject)
        choice = {"store_id": str(self.shop)}
        old = self.call(proof, "/sessions/select-store", choice, version=2).json()
        self.call(old["access_token"], "/catalogue")
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET revoked_at=now() WHERE account_id=%s",
                (account,),
            )
        self.call(old["access_token"], "/catalogue", status=401)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET revoked_at=NULL WHERE account_id=%s",
                (account,),
            )
        self.call(old["access_token"], "/catalogue", status=401)
        fresh = self.call(proof, "/sessions/select-store", choice, version=2).json()
        self.assertEqual(fresh["staff_role"], "owner")
        self.call(fresh["access_token"], "/catalogue")
        self.call("astaff", "/catalogue")
        self.call("a0", "/catalogue")

    def test_staff_routes_fail_closed_without_trusted_configuration(self):
        from fashion_api import staff

        token = "unconfigured"
        self.call(token, "/memberships", status=503, version=2)
        self.call(
            token,
            "/sessions/select-store",
            {"store_id": str(self.shop)},
            status=503,
            version=2,
        )
        self.assertIsNone(staff.configure({}))
        shared = secrets.token_bytes(32)
        self.staff_issuer(token_key=shared)
        complete = self.environment
        for name in complete:
            with self.assertRaises(ValueError):
                staff.configure({k: v for k, v in complete.items() if k != name})
        broken = [
            ("FV_STAFF_ISSUER", "http://staff.fv.test.invalid/auth/v1"),
            ("FV_STAFF_ISSUER", "https://staff.fv.test.invalid"),
            ("FV_STAFF_ISSUER", "https://staff.fv.test.invalid/auth/v1 "),
            ("FV_STAFF_JWT_PUBLIC_KEY", "-----BEGIN PUBLIC KEY-----\nno\n"),
            ("FV_STAFF_TOKEN_KEY", secrets.token_bytes(16).hex()),
            ("FV_STAFF_TOKEN_KEY", "not-hex"),
        ]
        for name, value in broken:
            with self.assertRaises(ValueError):
                staff.configure(dict(complete, **{name: value}))
        with self.assertRaises(ValueError):
            create_app(self.db, shared, staff.configure(complete))

    def test_no_anonymous_or_forged_access(self):
        for who in [None, "unrecognised"]:
            self.call(who, "/catalogue", status=401)
        self.call("a0", "/fittings", dict(SELECT, store_id=str(self.other)), 422)
        self.call("a0", "/sales", {"piece_tags": ["z"]}, 403)
        self.call(
            "acash",
            "/stock/receipts",
            {"variant_id": self.shirt, "piece_tag": "x"},
            403,
        )
        self.call("astaff", "/fittings", SELECT, 403)
        self.call("me", "/catalogue", status=403)

    def test_stock_replay_and_sold_out(self):
        receipt = {"variant_id": self.shirt, "piece_tag": "x"}
        key = str(uuid4())
        first = self.call("astaff", "/stock/receipts", receipt, key=key).json()
        self.assertEqual(
            first, self.call("astaff", "/stock/receipts", receipt, key=key).json()
        )
        self.call("astaff", "/stock/receipts", dict(receipt, piece_tag="z"), 409, key)
        self.call(
            "astaff", "/stock/receipts", dict(receipt, variant_id=self.foreign), 404
        )
        self.assertEqual(self.call("b0", "/catalogue").json()["items"], [])
        self.assertEqual(
            self.call("a0", "/catalogue").json()["items"][0]["quantity"], 1
        )
        sale = self.call("acash", "/sales", {"piece_tags": ["x"]}, key=key).json()
        self.assertEqual(
            sale, self.call("acash", "/sales", {"piece_tags": ["x"]}, key=key).json()
        )
        self.call("acash", "/sales", {"piece_tags": ["x"]}, 409)
        self.assertEqual(self.call("a0", "/catalogue").json()["items"], [])
        self.call(
            "astaff", "/returns", {"piece_tags": ["x"], "sale_id": sale["sale_id"]}
        )
        self.assertEqual(
            self.call("a0", "/catalogue").json()["items"][0]["quantity"], 1
        )

    def devices(self, actor="astaff"):
        return self.call(actor, "/devices", version=2).json()["devices"]

    def revoke(self, device, status=204, key=None, actor="astaff"):
        return self.call(actor, f"/devices/{device}/revoke", {}, status, key, version=2)

    def device_key(self, curve=None):
        """A local stand-in for an Android Keystore installation key."""
        from base64 import b64encode

        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        private = ec.generate_private_key(curve or ec.SECP256R1())
        spki = private.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        return private, b64encode(spki).decode()

    def open_challenge(self, proof, encoded, shop=None, request=None, status=200):
        body = {"store_id": str(shop or self.shop), "public_key": encoded}
        return body, self.call(
            proof, "/devices/challenge", body, status, request, version=2
        )

    def signed(self, private, challenge):
        from base64 import b64decode

        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec

        raw = b64decode(challenge.json()["challenge"], validate=True)
        self.assertEqual(len(raw), 32)
        return private.sign(raw, ec.ECDSA(hashes.SHA256()))

    def send_enrolment(self, proof, body, signature, request, status=200):
        from base64 import b64encode

        payload = dict(body, signature=b64encode(signature).decode())
        return self.call(proof, "/devices/enrol", payload, status, request, version=2)

    def install(self, proof, shop=None, request=None):
        """One full challenge/response enrolment with a real P-256 signature."""
        request = request or str(uuid4())
        private, encoded = self.device_key()
        body, challenge = self.open_challenge(proof, encoded, shop, request)
        grant = self.send_enrolment(
            proof, body, self.signed(private, challenge), request
        ).json()
        return private, body, request, grant

    def test_signed_installation_key_earns_a_restricted_device_grant(self):
        from datetime import datetime, timedelta

        from fashion_api import staff

        self.call(
            "astaff",
            "/devices/enrol",
            {"store_id": str(self.shop), "public_key": "A" * 88, "signature": "A" * 8},
            503,
            version=2,
        )
        self.staff_issuer()
        _, subject = self.staff_link()
        proof = self.staff_jwt(subject)
        _, _, _, grant = self.install(proof)
        self.assertEqual(grant["store_id"], str(self.shop))
        self.assertEqual(
            set(grant),
            {"access_token", "token_type", "device_id", "store_id", "expires_at"},
        )
        ends = datetime.fromisoformat(grant["expires_at"].replace("Z", "+00:00"))  # noqa: FURB162
        self.assertLessEqual(ends, datetime.now(staff.UTC) + timedelta(minutes=15))
        token = grant["access_token"]
        # The grant reads the catalogue and runs a fitting, nothing else.
        self.call(token, "/catalogue")
        self.call(token, "/fittings", SELECT)
        self.call(token, "/devices", status=403, version=2)
        self.revoke(self.phone, 403, actor=token)
        self.call(
            token,
            "/stock/receipts",
            {"piece_tag": "d-1", "variant_id": self.shirt},
            403,
        )
        self.call(token, "/memberships", status=401, version=2)
        self.assertIn(grant["device_id"], [d["device_id"] for d in self.devices()])

    def test_device_enrolment_replay_expiry_and_owner_revocation(self):
        self.staff_issuer()
        _, subject = self.staff_link()
        _, stranger = self.staff_link(shop=self.other)
        proof = self.staff_jwt(subject)
        private, body, request, grant = self.install(proof)
        installed = body["public_key"]
        # A lost response recovers the same device and bearer, never a new one.
        again = self.open_challenge(proof, installed, request=request)[1]
        repeat = self.send_enrolment(proof, body, self.signed(private, again), request)
        self.assertEqual(repeat.json(), grant)
        # Racing retries of one attempt never mint a second device.
        with ThreadPoolExecutor(2) as pool:
            futures = [
                pool.submit(
                    self.send_enrolment,
                    proof,
                    body,
                    self.signed(private, again),
                    request,
                    None,
                )
                for _ in range(2)
            ]
            racing = [f.result() for f in futures]
        self.assertLessEqual({r.status_code for r in racing}, {200, 503})
        self.assertEqual(len(self.devices()), 3)
        # Changed parameters under the same request key are a collision.
        self.open_challenge(proof, self.device_key()[1], request=request, status=409)
        self.open_challenge(proof, installed, self.other, request, status=403)
        # The key cannot be rebound to another branch by any owner.
        self.open_challenge(self.staff_jwt(stranger), installed, self.other, status=409)
        # Owner revocation ends the grant and closes the recovery path.
        self.revoke(grant["device_id"])
        self.call(grant["access_token"], "/catalogue", status=401)
        self.send_enrolment(proof, body, self.signed(private, again), request, 403)
        # A revoked device never resurrects; a new installation key is required.
        self.open_challenge(proof, installed, status=409)
        # An attempt that has run out of time cannot be redeemed afterwards.
        later, encoded = self.device_key()
        attempt = str(uuid4())
        body, challenge = self.open_challenge(proof, encoded, request=attempt)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.device_enrolment SET expires_at=now()-interval '1 second'"
                " WHERE request_key=%s",
                (attempt,),
            )
        self.send_enrolment(proof, body, self.signed(later, challenge), attempt, 403)
        self.assertEqual(len(self.devices()), 3)

    def test_queued_recovery_denied_after_session_revoked_while_waiting(self):
        # A lost-response retry that queues on the device lock must see a
        # revocation committed while it waited, not the pre-lock snapshot.
        self.staff_issuer()
        _, subject = self.staff_link()
        proof = self.staff_jwt(subject)
        private, body, request, grant = self.install(proof)
        again = self.open_challenge(proof, body["public_key"], request=request)[1]
        signature = self.signed(private, again)
        with ThreadPoolExecutor(1) as pool, psycopg.connect(**self.admin) as c:
            c.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                (grant["device_id"],),
            )
            queued = pool.submit(
                self.send_enrolment, proof, body, signature, request, None
            )
            deadline = time.monotonic() + 4
            while not c.execute("""SELECT 1 FROM pg_locks
                WHERE locktype='advisory' AND NOT granted AND pg_backend_pid()=ANY(pg_blocking_pids(pid))""").fetchone():
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.01)
            c.execute(
                "UPDATE fv.api_session SET revoked_at=now() WHERE actor_id=%s",
                (grant["device_id"],),
            )
            c.commit()
            self.assertEqual(queued.result(timeout=5).status_code, 403)

    def test_first_redemption_race_mints_one_device_and_one_grant(self):
        self.staff_issuer()
        _, subject = self.staff_link()
        proof = self.staff_jwt(subject)
        request = str(uuid4())
        private, encoded = self.device_key()
        body, challenge = self.open_challenge(proof, encoded, request=request)
        signature = self.signed(private, challenge)
        with ThreadPoolExecutor(2) as pool:
            futures = [
                pool.submit(self.send_enrolment, proof, body, signature, request, None)
                for _ in range(2)
            ]
            first, second = [f.result() for f in futures]
        self.assertEqual(first.status_code, 200, first.text[:250])
        self.assertEqual(second.status_code, 200, second.text[:250])
        self.assertEqual(first.json(), second.json())
        self.assertEqual(len(self.devices()), 3)

    def test_membership_withdrawn_after_challenge_blocks_redemption(self):
        self.staff_issuer()
        account, subject = self.staff_link()
        proof = self.staff_jwt(subject)
        request = str(uuid4())
        private, encoded = self.device_key()
        body, challenge = self.open_challenge(proof, encoded, request=request)
        # The link survives, but the owner role behind it is gone.
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET revoked_at=now() WHERE account_id=%s",
                (account,),
            )
        self.send_enrolment(proof, body, self.signed(private, challenge), request, 403)
        self.assertEqual(len(self.devices()), 2)

    def test_outstanding_enrolment_attempts_are_capped_at_five(self):
        self.staff_issuer()
        _, subject = self.staff_link()
        proof = self.staff_jwt(subject)
        for _ in range(5):
            self.open_challenge(proof, self.device_key()[1])
        self.open_challenge(proof, self.device_key()[1], status=403)

    def owner_logout(self, proof, device, shop=None, status=200, key=None):
        """The owner's logout command: one named branch, one target, one key."""
        body = {"store_id": str(shop or self.shop)}
        return self.call(
            proof, f"/devices/{device}/owner-logout", body, status, key, version=2
        )

    def test_owner_logout_ends_one_phone_and_returns_no_credential(self):
        self.staff_issuer()
        account, subject = self.staff_link()
        _, cashier = self.staff_link(role="cashier")
        proof = self.staff_jwt(subject)
        _, _, _, first = self.install(proof)
        _, _, _, second = self.install(proof)
        device, token = first["device_id"], first["access_token"]
        self.call(token, "/catalogue")
        # Only a live owner of that exact branch, never the phone itself.
        self.owner_logout(None, device, status=401)
        self.owner_logout(token, device, status=401)
        self.owner_logout(self.staff_jwt(cashier), device, status=403)
        self.owner_logout(self.staff_jwt(uuid4()), device, status=403)
        self.owner_logout(proof, device, self.other, status=403)
        self.owner_logout(proof, uuid4(), status=404)
        self.call(token, "/catalogue")
        key = str(uuid4())
        receipt = self.owner_logout(proof, device, key=key).json()
        self.assertEqual(
            receipt,
            {"store_id": str(self.shop), "device_id": device, "revoked": True},
        )
        self.call(token, "/catalogue", status=401)
        self.call(token, "/fittings", SELECT, status=401)
        # A replay repeats the receipt; the same key on another phone is refused.
        self.assertEqual(self.owner_logout(proof, device, key=key).json(), receipt)
        conflict = self.owner_logout(proof, second["device_id"], status=409, key=key)
        self.assertEqual(conflict.json()["code"], "request_key_reused")
        self.call(second["access_token"], "/catalogue")
        states = {d["device_id"]: d["state"] for d in self.devices()}
        self.assertEqual(states[device], "revoked")
        self.assertEqual(states[second["device_id"]], "active")
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.membership SET revoked_at=now() WHERE account_id=%s",
                (account,),
            )
        self.owner_logout(proof, second["device_id"], status=403)
        self.call(second["access_token"], "/catalogue")

    def test_device_enrolment_rejects_wrong_authority_and_bad_proof(self):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec

        self.staff_issuer()
        _, subject = self.staff_link()
        _, cashier = self.staff_link(role="cashier")
        proof = self.staff_jwt(subject)
        private, encoded = self.device_key()
        # Only a live owner of that exact branch may start an enrolment.
        self.call(
            None,
            "/devices/challenge",
            {"store_id": str(self.shop), "public_key": encoded},
            401,
            version=2,
        )
        self.open_challenge(self.staff_jwt(cashier), encoded, status=403)
        self.open_challenge(self.staff_jwt(uuid4()), encoded, status=403)
        self.open_challenge(proof, encoded, self.other, status=403)
        # A malformed or non P-256 key never reaches the database.
        self.open_challenge(proof, "not+base64!", status=422)
        self.open_challenge(proof, self.device_key(ec.SECP384R1())[1], status=422)
        request = str(uuid4())
        body, challenge = self.open_challenge(proof, encoded, request=request)
        signature = self.signed(private, challenge)
        stray = self.send_enrolment(proof, body, signature, str(uuid4()), 401)
        self.assertEqual(stray.json()["code"], "invalid_token")
        self.send_enrolment(
            proof, body, private.sign(b"other", ec.ECDSA(hashes.SHA256())), request, 401
        )
        self.send_enrolment(
            proof, body, self.signed(self.device_key()[0], challenge), request, 401
        )
        self.send_enrolment(proof, body, b"\x30\x06bogus", request, 401)
        # A new provider session between the steps invalidates the challenge.
        self.send_enrolment(self.staff_jwt(subject), body, signature, request, 401)
        # A link revoked mid-flow denies redemption despite a valid signature.
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.staff_link SET revoked_at=now() WHERE subject=%s", (subject,)
            )
        self.send_enrolment(proof, body, signature, request, 403)
        self.assertEqual(len(self.devices()), 2)

    def renew_challenge(self, bearer, encoded, request=None, status=200):
        body = {"public_key": encoded}
        return body, self.call(
            bearer, "/devices/renew/challenge", body, status, request, version=2
        )

    def renew(self, bearer, body, signature, request, status=200):
        from base64 import b64encode

        payload = dict(body, signature=b64encode(signature).decode())
        return self.call(bearer, "/devices/renew", payload, status, request, version=2)

    def rotatable(self, ttl=3600):
        """Enrol one phone whose fresh credential may rotate its own bearer."""
        self.staff_issuer()
        _, subject = self.staff_link()
        private, body, _, grant = self.install(self.staff_jwt(subject, ttl=ttl))
        return private, body["public_key"], grant, grant["access_token"]

    def ends(self, stamped):
        from datetime import datetime

        return datetime.fromisoformat(stamped["expires_at"].replace("Z", "+00:00"))  # noqa: FURB162

    def test_renewal_rotates_the_bearer_and_keeps_the_same_device(self):
        from datetime import datetime, timedelta

        from fashion_api import staff

        private, encoded, grant, old = self.rotatable()
        self.phone_v2("/fittings", SELECT, actor=old)
        before = self.phone_v2("/device/active-fitting", actor=old)
        request = str(uuid4())
        body, challenge = self.renew_challenge(old, encoded, request=request)
        self.assertEqual(set(challenge.json()), {"challenge", "expires_at"})
        fresh = self.renew(old, body, self.signed(private, challenge), request).json()
        self.assertEqual(
            set(fresh),
            {"access_token", "token_type", "device_id", "store_id", "expires_at"},
        )
        self.assertEqual(fresh["device_id"], grant["device_id"])
        self.assertEqual(fresh["store_id"], str(self.shop))
        self.assertNotEqual(fresh["access_token"], old)
        self.assertLessEqual(
            self.ends(fresh), datetime.now(staff.UTC) + timedelta(minutes=15)
        )
        token = fresh["access_token"]
        # Same device, same branch: the fitting survives with identical
        # deadlines, not merely as some active row.
        self.assertIsNotNone(before["active"])
        self.assertEqual(self.phone_v2("/device/active-fitting", actor=token), before)
        self.call(token, "/catalogue")
        self.call(token, "/devices", status=403, version=2)
        # The spent bearer is dead everywhere except the exact signed retry.
        self.call(old, "/catalogue", status=401)
        self.renew_challenge(old, encoded, status=403)
        # A fresh signature over the same challenge recovers the identical grant.
        repeat = self.renew(old, body, self.signed(private, challenge), request)
        self.assertEqual(repeat.json(), fresh)
        # The successor digest changes the derived challenge, so this signature
        # fails cryptographically before any database decision is reached.
        denied = self.renew(token, body, self.signed(private, challenge), request, 401)
        self.assertIn("invalid_token", denied.text)
        self.assertEqual(len(self.devices()), 3)

    def test_renewal_never_slides_past_the_original_owner_deadline(self):
        # Under a 90 second owner JWT the persisted deadline binds at once:
        # rotation must still succeed, yet nothing may outlive the first grant.
        private, encoded, grant, old = self.rotatable(ttl=90)
        request = str(uuid4())
        body, challenge = self.renew_challenge(old, encoded, request=request)
        self.assertLessEqual(self.ends(challenge.json()), self.ends(grant))
        fresh = self.renew(old, body, self.signed(private, challenge), request).json()
        self.assertLessEqual(self.ends(fresh), self.ends(grant))
        self.call(fresh["access_token"], "/catalogue")
        again = str(uuid4())
        body, challenge = self.renew_challenge(
            fresh["access_token"], encoded, request=again
        )
        second = self.renew(
            fresh["access_token"], body, self.signed(private, challenge), again
        ).json()
        self.assertLessEqual(self.ends(second), self.ends(grant))

    def test_long_owner_tokens_cap_renewal_at_eight_hours(self):
        from datetime import datetime, timedelta

        from fashion_api import staff

        private, encoded, _, old = self.rotatable(ttl=12 * 3600)
        request = str(uuid4())
        body, challenge = self.renew_challenge(old, encoded, request=request)
        fresh = self.renew(old, body, self.signed(private, challenge), request).json()
        with psycopg.connect(**self.admin) as c:
            stamped = c.execute(
                "SELECT renew_until FROM fv.device WHERE id=%s::uuid",
                (fresh["device_id"],),
            ).fetchone()[0]
            now = datetime.now(staff.UTC)
            self.assertLessEqual(stamped, now + timedelta(hours=8))
            self.assertGreater(stamped, now + timedelta(hours=7))
            c.execute(
                "UPDATE fv.device_renewal SET expires_at=clock_timestamp()"
                " - interval '1 second' WHERE request_key=%s::uuid",
                (request,),
            )
        self.renew(old, body, self.signed(private, challenge), request, 403)

    def test_competing_renewal_attempts_let_exactly_one_win(self):
        private, encoded, grant, old = self.rotatable()
        attempts = []
        for _ in range(2):
            request = str(uuid4())
            body, challenge = self.renew_challenge(old, encoded, request=request)
            attempts.append((body, self.signed(private, challenge), request))
        with ThreadPoolExecutor(2) as pool:
            futures = [
                pool.submit(self.renew, old, b, s, r, None) for b, s, r in attempts
            ]
            results = [f.result() for f in futures]
        self.assertEqual(sorted(r.status_code for r in results), [200, 403])
        winner = next(r for r in results if r.status_code == 200).json()
        self.assertEqual(winner["device_id"], grant["device_id"])
        self.call(winner["access_token"], "/catalogue")
        self.assertEqual(len(self.devices()), 3)

    def test_racing_identical_renewal_retries_share_one_grant(self):
        private, encoded, grant, old = self.rotatable()
        request = str(uuid4())
        body, challenge = self.renew_challenge(old, encoded, request=request)
        signature = self.signed(private, challenge)
        with ThreadPoolExecutor(2) as pool:
            futures = [
                pool.submit(self.renew, old, body, signature, request, None)
                for _ in range(2)
            ]
            first, second = [f.result() for f in futures]
        self.assertEqual(first.status_code, 200, first.text[:250])
        self.assertEqual(second.status_code, 200, second.text[:250])
        self.assertEqual(first.json(), second.json())
        self.assertEqual(first.json()["device_id"], grant["device_id"])
        self.assertEqual(len(self.devices()), 3)

    def test_queued_renewal_retry_sees_revocation_committed_while_waiting(self):
        private, encoded, grant, old = self.rotatable()
        request = str(uuid4())
        body, challenge = self.renew_challenge(old, encoded, request=request)
        fresh = self.renew(old, body, self.signed(private, challenge), request).json()
        signature = self.signed(private, challenge)
        with ThreadPoolExecutor(1) as pool, psycopg.connect(**self.admin) as c:
            c.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                (grant["device_id"],),
            )
            queued = pool.submit(self.renew, old, body, signature, request, None)
            deadline = time.monotonic() + 4
            while not c.execute("""SELECT 1 FROM pg_locks
                WHERE locktype='advisory' AND NOT granted AND pg_backend_pid()=ANY(pg_blocking_pids(pid))""").fetchone():
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.01)
            c.execute(
                "UPDATE fv.api_session SET revoked_at=now() WHERE actor_id=%s",
                (grant["device_id"],),
            )
            c.commit()
            self.assertEqual(queued.result(timeout=5).status_code, 403)
        self.call(fresh["access_token"], "/catalogue", status=401)

    def test_outstanding_renewal_attempts_are_capped_at_five(self):
        _, encoded, _, old = self.rotatable()
        for _ in range(5):
            self.renew_challenge(old, encoded)
        self.renew_challenge(old, encoded, status=403)

    def test_renewal_rejects_wrong_bearers_keys_and_dead_credentials(self):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec

        self.call(
            "a0", "/devices/renew/challenge", {"public_key": "A" * 88}, 503, version=2
        )
        private, encoded, grant, old = self.rotatable()
        # Credentials enrolled before the deadline existed are not renewable.
        self.renew_challenge("a0", encoded, status=403)
        self.call(
            None, "/devices/renew/challenge", {"public_key": encoded}, 401, version=2
        )
        for wrong in ("me", "astaff", "acash"):
            self.renew_challenge(wrong, encoded, status=403)
        self.renew_challenge(old, "not+base64!", status=422)
        self.renew_challenge(old, self.device_key(ec.SECP384R1())[1], status=422)
        # Only this installation's enrolled key may open a renewal.
        self.renew_challenge(old, self.device_key()[1], status=403)
        request = str(uuid4())
        body, challenge = self.renew_challenge(old, encoded, request=request)
        other = self.renew_challenge(old, encoded, request=str(uuid4()))[1]
        signature = self.signed(private, challenge)
        bad = self.renew(
            old, body, private.sign(b"else", ec.ECDSA(hashes.SHA256())), request, 401
        )
        self.assertEqual(bad.json()["code"], "invalid_token")
        self.assertNotIn(old, bad.text)
        self.renew(
            old, body, self.signed(self.device_key()[0], challenge), request, 401
        )
        self.renew(old, body, b"\x30\x06bogus", request, 401)
        # A signature from one attempt never redeems a different request key.
        self.renew(old, body, self.signed(private, other), request, 401)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.api_session SET expires_at=now()-interval '1 second'"
                " WHERE digest=%s",
                (sha256(old.encode()).digest(),),
            )
        self.renew(old, body, signature, request, 403)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.api_session SET expires_at=now()+interval '1 hour'"
                " WHERE digest=%s",
                (sha256(old.encode()).digest(),),
            )
        self.revoke(grant["device_id"])
        self.renew_challenge(old, encoded, status=403)
        denied = self.renew(old, body, signature, request, 403)
        self.assertNotIn(old, denied.text)
        self.assertEqual(len(self.devices()), 3)

    def test_owner_device_scope_and_minimal_directory(self):
        for actor, status in [(None, 401), ("me", 403), ("a0", 403), ("acash", 403)]:
            self.call(actor, "/devices", status=status, version=2)
            self.revoke(self.phone, status, actor=actor)
        rows = self.devices()
        self.assertEqual(len(rows), 2)
        self.assertIn(str(self.phone), [r["device_id"] for r in rows])
        for row in rows:
            self.assertEqual(
                set(row), {"device_id", "state", "expires_at", "revoked_at"}
            )
            self.assertEqual(row["state"], "active")
        foreign = self.revoke(self.phone, 404, actor="bstaff")
        self.assertEqual(
            foreign.json(), self.revoke(uuid4(), 404, actor="bstaff").json()
        )
        self.call(
            "astaff",
            f"/devices/{self.phone}/revoke",
            {"store_id": str(self.other)},
            422,
            version=2,
        )
        self.call("a0", "/catalogue")
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.device SET expires_at=now() WHERE id=%s", (self.phone,)
            )
        self.assertEqual(
            sorted(d["state"] for d in self.devices()), ["active", "expired"]
        )
        self.revoke(self.phone)
        self.assertEqual(
            sorted(d["state"] for d in self.devices()), ["active", "revoked"]
        )

    def test_revoke_replays_once_and_ends_only_target_v2(self):
        self.receive("test", self.shirt)
        fid = self.phone_v2("/fittings", SELECT)["fitting_id"]
        self.phone_v2(f"/fittings/{fid}/recommendations", ANALYSE)
        self.phone_v2(
            f"/fittings/{fid}/display-choice",
            {"revision": 1, "display_version": 0, "show_on_device": True},
        )
        with psycopg.connect(**self.admin) as c:
            self.session(c, "additional", "device", self.phone, self.shop)
        key = str(uuid4())
        with ThreadPoolExecutor(2) as pool:
            results = list(
                pool.map(lambda _: self.revoke(self.phone, key=key), range(2))
            )
        self.assertEqual([r.content for r in results], [b"", b""])
        self.assertEqual(self.stored_inputs(fid), [])
        self.assertEqual(self.rank_storage(fid), (0, 0, 0, 0, 1))
        rows = self.devices()
        other = next(r["device_id"] for r in rows if r["state"] == "active")
        self.assertEqual(
            self.revoke(other, 409, key).json()["code"], "request_key_reused"
        )
        self.revoke(self.phone)
        self.assertEqual(self.devices(), rows)
        for actor in ["a0", "additional"]:
            self.call(actor, "/catalogue", status=401)
            self.phone_v2("/device/active-fitting", status=401, actor=actor)
        for actor in ["a1", "b0", "astaff"]:
            self.call(actor, "/catalogue")
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(
                c.execute(
                    "SELECT ended_at IS NOT NULL,show_on_device,display_version FROM fv.fitting WHERE id=%s",
                    (fid,),
                ).fetchone(),
                (True, False, 0),
            )
            c.execute(
                "UPDATE fv.membership SET revoked_at=now() WHERE store_id=%s",
                (self.shop,),
            )
        self.revoke(self.phone, 403, key)

    def test_revoke_cancels_even_finished_reservations_preserving_saved_history(self):
        f, sid, _, claim = self.issue()
        self.call(None, "/claims", claim, browser="saved")
        self.call("me", "/claims/complete", {}, browser="saved")
        self.call("a0", f + "/finish", {"revision": 1}, 204)
        pending, pid = self.ranked()
        token = self.call("a0", f"/shortlists/{pid}/handoff", {}).json()["token"]
        self.call(None, "/claims", {"token": token}, browser="pending")
        self.call("a0", pending + "/finish", {"revision": 1}, 204)
        _, active = self.ranked()
        unused = self.call("a0", f"/shortlists/{active}/handoff", {}).json()["token"]
        self.revoke(self.phone)
        self.call(None, "/claims", {"token": unused}, 409)
        self.call("other", "/claims/complete", {}, 409, browser="pending")
        self.assertEqual(
            self.call("me", "/me/shortlists").json()["shortlist_ids"], [sid]
        )
        self.call("me", f"/me/shortlists/{sid}")

    def test_queued_device_rechecks_after_revocation(self):
        # Hold the same lock as a revoke while the phone's GET waits in Postgres.
        with ThreadPoolExecutor(1) as pool, psycopg.connect(**self.admin) as c:
            c.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                (str(self.phone),),
            )
            queued = pool.submit(self.call, "a0", "/catalogue", status=None)
            deadline = time.monotonic() + 4
            while not c.execute("""SELECT 1 FROM pg_locks
                WHERE locktype='advisory' AND NOT granted AND pg_backend_pid()=ANY(pg_blocking_pids(pid))""").fetchone():
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.01)
            c.execute(
                "UPDATE fv.api_session SET revoked_at=now() WHERE actor_id=%s",
                (self.phone,),
            )
            c.commit()
            self.assertEqual(queued.result(timeout=5).status_code, 401)

    def test_device_revoked_or_session_expired_is_denied(self):
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.device SET revoked_at=now() WHERE id=%s", (self.phone,)
            )
            c.execute(
                "UPDATE fv.api_session SET expires_at=now() WHERE digest=%s",
                (sha256(self.tokens["b0"].encode()).digest(),),
            )
        self.call("a0", "/catalogue", status=403)
        self.call("b0", "/catalogue", status=401)

    def test_new_fitting_is_idempotent_and_stale_requests_do_not_reopen(self):
        key = str(uuid4())
        a = self.call("a0", "/fittings", SELECT, key=key).json()
        self.assertEqual(a, self.call("a0", "/fittings", SELECT, key=key).json())
        self.call("a0", "/fittings", dict(SELECT, category="other"), 409, key)
        self.call("a0", "/fittings", SELECT, 409)
        f = "/fittings/" + a["fitting_id"]
        self.call("a0", f + "/recommendations", dict(ANALYSE, revision=2), 409)
        self.call("a0", f + "/finish", {"revision": 1}, 204)
        self.call("a0", f + "/finish", {"revision": 1}, 204)
        self.call("a0", "/fittings", SELECT, 409, key)
        self.assertNotEqual(self.fitting(), f)

    def test_wear_replay_requires_same_stocked_recommendation(self):
        self.receive("x", self.shirt)
        self.receive("y", self.pant)
        f, _ = self.ranked()

        def first_look():
            data = self.call("a0", f + "/shortlist").json()
            return [
                contracts.LookItem.model_validate(row, strict=False)
                for row in data["looks"][0]["items"]
            ]

        shirt, label = first_look()
        self.call(
            "astaff", "/sales", {"piece_tags": ["x"], "fitting_id": f.split("/")[-1]}
        )
        sold, _ = first_look()
        plan = (shirt, shirt, shirt, shirt, shirt, shirt, None, sold, label)
        variant, rev = shirt.variant_id, shirt.revision
        outcomes = [
            (1, variant, rev, "fits"),
            (2, variant, rev, "too_small"),
            (3, variant, rev, "too_large"),
            (4, uuid4(), rev, "fits"),
            (5, variant, rev + 1, "fits"),
            (8, variant, rev, "fits"),
            (9, label.variant_id, label.revision, "fits"),
        ]
        self.assertEqual(
            replay_public.score_wear(plan, outcomes),
            {
                "planned": 9,
                "no_advice": 3,
                "missing": 1,
                "different_item": 2,
                "fits": 1,
                "too_small": 1,
                "too_large": 1,
                "paired": 3,
                "fit_among_paired": 1 / 3,
                "observed_fits_per_plan": 1 / 9,
            },
        )
        self.assertIsNone(replay_public.score_wear(plan, [])["fit_among_paired"])
        for bad in (
            outcomes[:1],
            [(True, variant, rev, "fits")],
            [(7, variant, rev, "bought")],
            [(10, variant, rev, "fits")],
            [(6, variant, True, "fits")],
            [(6, variant, rev, "fits", "extra")],
        ):
            with self.assertRaises(ValueError):
                replay_public.score_wear(plan, outcomes + bad)

    def test_shirt_and_companion_same_session_live_stock(self):
        self.receive("x", self.shirt)
        self.receive("y", self.pant)
        f, sid = self.ranked()
        result = self.call("a0", f + "/shortlist").json()
        self.assertEqual(result["shortlist_id"], sid)
        items = result["looks"][0]["items"]
        self.assertEqual(
            [(i["role"], i["size_label"], i["fit_status"]) for i in items],
            [("requested", "M", "chart_match"), ("suggested", "32", "label_match")],
        )
        self.assertEqual(items[1]["caption"], "This is suggested for you")
        self.assertEqual(result["looks"][0]["preview_status"], "unavailable")
        self.call(
            "astaff", "/sales", {"piece_tags": ["x"], "fitting_id": f.split("/")[-1]}
        )
        self.assertFalse(
            self.call("a0", f + "/shortlist").json()["looks"][0]["items"][0][
                "available"
            ]
        )
        self.call("a0", f + "/finish", {"revision": 1}, 204)
        second, _ = self.ranked()
        self.assertEqual(self.call("a0", second + "/shortlist").json()["looks"], [])
        self.call("a0", f + "/shortlist", status=404)

    def test_fitting_isolation_and_measurement_errors(self):
        f = self.fitting()
        for actor in ["a1", "b0"]:
            self.call(actor, f + "/recommendations", ANALYSE, 404)
            self.call(actor, f + "/finish", {"revision": 1}, 404)
        for invalid in [
            [dict(CHEST, amount=-1)],
            [dict(CHEST, unit="lbs")],
            [CHEST, CHEST],
            [dict(WAIST, amount=32)],
        ]:
            self.call(
                "a0",
                f + "/recommendations",
                {"revision": 1, "observations": invalid},
                422,
            )
        result = self.call("a0", f + "/recommendations", ANALYSE).json()
        self.assertEqual(
            result, self.call("a0", f + "/recommendations", ANALYSE).json()
        )
        self.call("a0", f + "/recommendations", dict(ANALYSE, observations=[]), 409)
        self.call("a1", f + "/shortlist", status=404)
        self.call("b0", f + "/shortlist", status=404)

    def test_garment_width_alone_is_not_a_fit(self):
        self.receive("x", self.shirt)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.chart_value SET basis='garment_flat' WHERE variant_id=%s",
                (self.shirt,),
            )
        f, _ = self.ranked()
        items = self.call("a0", f + "/shortlist").json()["looks"][0]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["fit_status"], "fit_unconfirmed")
        self.assertIsNone(items[0]["recommended_size"])

    def test_reverse_full_set_and_wrong_label(self):
        self.receive("a", self.shirt)
        self.receive("b", self.pant)
        for req, roles in [
            ("trousers", ["requested", "suggested"]),
            ("full_set", ["set", "set"]),
        ]:
            f, _ = self.ranked(
                dict(SELECT, requested_type=req),
                {
                    "revision": 1,
                    "observations": [
                        CHEST,
                        dict(CHEST, dimension="waist", amount=32, unit="in"),
                    ],
                },
            )
            items = self.call("a0", f + "/shortlist").json()["looks"][0]["items"]
            self.assertEqual([x["role"] for x in items], roles)
            self.assertEqual(
                [x["fit_status"] for x in items], ["chart_match", "chart_match"]
            )
            if req == "trousers":
                self.assertEqual(items[0]["variant_id"], self.pant)
            self.call("a0", f + "/finish", {"revision": 1}, 204)
        f, _ = self.ranked(
            dict(SELECT, requested_type="trousers"),
            {"revision": 1, "observations": [dict(WAIST, size_label="40")]},
        )
        self.assertEqual(self.call("a0", f + "/shortlist").json()["looks"], [])

    def issue(self):
        self.receive("X", self.shirt)
        f, sid = self.ranked()
        path = f"/shortlists/{sid}/handoff"
        key = str(uuid4())
        issue = self.call("a0", path, {}, key=key).json()
        self.assertEqual(issue, self.call("a0", path, {}, key=key).json())
        self.assertEqual(issue["valid_for_seconds"], 60)
        return f, sid, path, {"token": issue["token"]}

    def test_republished_size_is_not_stock_for_an_older_look(self):
        self.receive("pants", self.pant)
        path, sid, _, claim = self.issue()
        self.call(None, "/claims", claim, browser="phone")
        self.call("me", "/claims/complete", {}, browser="phone")
        saved = f"/me/shortlists/{sid}"
        before = self.call("a0", path + "/shortlist").json()
        original = before["looks"][0]["items"][1]
        self.assertTrue(original["available"])
        self.assertEqual(original["size_label"], "32")
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.edition SET retired_at=now() WHERE variant_id=%s",
                (self.pant,),
            )
            c.execute(
                """INSERT INTO fv.edition(store_id,variant_id,revision,style_id,brand,
                      collection,category,garment_type,colour,size_label,size_system,
                      display_code,published_at,size_market)
                   SELECT store_id,variant_id,2,style_id,brand,collection,category,
                          garment_type,colour,'34',size_system,display_code,now(),size_market
                   FROM fv.edition WHERE variant_id=%s AND revision=1""",
                (self.pant,),
            )
        stock = self.call("a0", "/catalogue").json()["items"]
        pants = [item for item in stock if item["variant_id"] == self.pant]
        self.assertEqual([(p["revision"], p["size_label"]) for p in pants], [(2, "34")])
        for actor, url in (("a0", path + "/shortlist"), ("me", saved)):
            with self.subTest(actor=actor):
                current = self.call(actor, url).json()
                top, bottom = current["looks"][0]["items"]
                self.assertEqual(top, before["looks"][0]["items"][0])
                self.assertEqual(bottom, dict(original, available=False))
        self.call("a0", path + "/finish", {"revision": 1}, 204)
        self.call("other", saved, status=404)
        self.assertFalse(
            self.call("me", saved).json()["looks"][0]["items"][1]["available"]
        )
        with psycopg.connect(**self.admin) as c:
            frozen = c.execute(
                "SELECT presentation FROM fv.shortlist WHERE id=%s", (sid,)
            ).fetchone()[0]
        self.assertEqual(frozen, before)

    def test_v2_size_correction_invalidates_only_the_affected_item(self):
        self.receive("shirt", self.shirt)
        self.receive("pants", self.pant)
        path = "/fittings/" + self.phone_v2("/fittings", SELECT)["fitting_id"]
        self.phone_v2(path + "/recommendations", ANALYSE)
        self.phone_v2(
            path + "/display-choice",
            {"revision": 1, "display_version": 0, "show_on_device": True},
        )
        read = path + "/shortlist?revision=1&display_version=1"
        before = self.phone_v2(read)["looks"][0]["items"]
        self.assertTrue(all(item["available"] for item in before))
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.edition SET size_system='changed' WHERE variant_id=%s",
                (self.shirt,),
            )
        shirt, pants = self.phone_v2(read)["looks"][0]["items"]
        self.assertIsNone(shirt["recommended_size"])
        self.assertFalse(shirt["available"])
        self.assertEqual(pants, before[1])

    def test_withdrawal_hides_size_in_active_and_saved_reads(self):
        self.receive("pants", self.pant)
        path, sid, _, claim = self.issue()
        self.call(None, "/claims", claim, browser="phone")
        self.call("me", "/claims/complete", {}, browser="phone")
        saved = f"/me/shortlists/{sid}"
        before = self.call("me", saved).json()
        self.assertEqual(before["looks"][0]["items"][0]["recommended_size"], "M")
        with psycopg.connect(**self.admin) as c:
            chart_review.revoke(c, self.shop, self.shirt_review, self.owner)
        expected = self.call("a0", path + "/shortlist").json()
        self.assertEqual(expected, self.call("me", saved).json())
        shirt, label = expected["looks"][0]["items"]
        self.assertIsNone(shirt["recommended_size"])
        self.assertEqual(shirt["fit_status"], "fit_unconfirmed")
        self.assertEqual(label, before["looks"][0]["items"][1])
        self.call("a0", path + "/finish", {"revision": 1}, 204)
        with psycopg.connect(**self.admin) as c:
            chart_review.approve(c, self.shop, self.shirt, 1, self.owner, SHIRT_CHART)
            original = c.execute(
                "SELECT presentation FROM fv.shortlist WHERE id=%s", (sid,)
            ).fetchone()[0]
        self.assertEqual(original, before)
        self.assertEqual(self.call("me", saved).json(), expected)
        self.call("other", saved, status=404)

    def test_reserved_before_expiry_and_saved_after_finish(self):
        f, sid, _path, claim = self.issue()
        response = self.call(None, "/claims", claim, browser="phone")
        self.assertIn("httponly", response.headers["set-cookie"].lower())
        self.assertIn("secure", response.headers["set-cookie"].lower())
        self.call(None, "/claims", claim, 409, browser="stranger")
        self.call("me", "/claims/complete", {}, 409, browser="stranger")
        self.call("a0", f + "/finish", {"revision": 1}, 204)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.handoff SET expires_at=now()-interval '1 second' WHERE shortlist_id=%s",
                (sid,),
            )
        saved = self.call("me", "/claims/complete", {}, browser="phone").json()
        self.assertEqual(sid, saved["shortlist_id"])
        self.call("other", "/claims/complete", {}, 409, browser="phone")
        self.call("other", f"/me/shortlists/{sid}", status=404)
        self.call("astaff", f"/me/shortlists/{sid}", status=403)
        self.assertEqual(
            self.call("me", "/me/shortlists").json()["shortlist_ids"], [sid]
        )
        self.call("astaff", "/sales", {"piece_tags": ["X"]})
        visit = self.call("me", f"/me/shortlists/{sid}").json()
        self.assertEqual(visit["shortlist_id"], sid)
        self.assertFalse(visit["looks"][0]["items"][0]["available"])
        self.assertNotIn("observations", str(visit))

    def test_qr_reissue_expiry_and_finish(self):
        f, sid, path, first = self.issue()
        self.call("a1", path, {}, 404)
        self.call("b0", path, {}, 404)
        second = self.call("a0", path, {}).json()
        self.call(None, "/claims", first, 409)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.handoff SET expires_at=now()-interval '1 second' WHERE shortlist_id=%s",
                (sid,),
            )
        self.call(None, "/claims", {"token": second["token"]}, 409)
        third = self.call("a0", path, {}).json()
        self.call("a0", f + "/finish", {"revision": 1}, 204)
        self.call(None, "/claims", {"token": third["token"]}, 409)
        self.call("a0", path, {}, 404)

    def test_concurrent_qr_has_one_claim_and_no_second_active_reservation(self):
        _f, _sid, path, claim = self.issue()
        with ThreadPoolExecutor(2) as pool:
            attempts = [
                pool.submit(self.call, None, "/claims", claim, None, None, b)
                for b in ("first", "second")
            ]
            self.assertCountEqual(
                [result.result().status_code for result in attempts], [200, 409]
            )
        self.call("a0", path, {}, 409)

    def test_revision_invalidates_old_selection_and_link(self):
        f, _sid, _path, claim = self.issue()
        change = dict(SELECT, requested_type="trousers", revision=1)
        result = self.call("a0", f + "/revise", change).json()
        self.assertEqual(result["revision"], 2)
        self.call("a0", f + "/recommendations", ANALYSE, 409)
        self.call("a0", f + "/shortlist", status=404)
        self.call(None, "/claims", claim, 409)
        self.call("a0", f + "/recommendations", dict(ANALYSE, revision=2))
        self.assertEqual(self.call("a0", f + "/shortlist").json()["looks"], [])

    def test_claim_retry_after_lost_response_does_not_extend_deadline(self):
        _, sid, _, claim = self.issue()
        key = str(uuid4())
        self.call(None, "/claims", claim, key=key)
        with psycopg.connect(**self.admin) as c:
            deadline = c.execute(
                "SELECT reserved_until FROM fv.handoff WHERE shortlist_id=%s", (sid,)
            ).fetchone()[0]
        self.call(None, "/claims", claim, key=key, browser="recovered")
        with psycopg.connect(**self.admin) as c:
            row = c.execute(
                "SELECT reserved_until FROM fv.handoff WHERE shortlist_id=%s", (sid,)
            ).fetchone()
            self.assertEqual(row[0], deadline)
            c.execute(
                "UPDATE fv.handoff SET reserved_until=now()-interval '1 minute' WHERE shortlist_id=%s",
                (sid,),
            )
        self.call("me", "/claims/complete", {}, 409, browser="recovered")
        self.call(None, "/claims", claim, 409, key=key)

    def test_camera_circle_and_scale_limits(self):
        from fashion_api.access import Failure
        from fashion_api.camera import CameraAnalysis, intervals

        def circle(station, diameter):
            pair = [[diameter, 2500]] * 2
            return intervals(
                CameraAnalysis(
                    source="two_view_v1",
                    revision=1,
                    station=station,
                    front=pair,
                    side=pair,
                ),
                station,
            )

        # Circumference = pi * diameter. Survey adds 2 mm to the 10.2 mm margin.
        self.assertEqual(
            circle("2000,2000,1,1,500", 3000),
            {
                "chest": (Decimal("93.02"), Decimal("95.47")),
                "waist": (Decimal("77.31"), Decimal("79.76")),
            },
        )
        # Nominal 799.92 mm, but allowed station variation crosses 800 mm.
        with self.assertRaises(Failure) as failure:
            circle("1500,1800,1,1,100", 6666)
        self.assertIn("invalid_span", str(failure.exception.code))
        self.assertIn("chest", circle("1500,1800,1,1,100", 6600))

    def test_camera_new_unstocked_peer_revokes_recommendation(self):
        self.receive("camera-shirt", self.shirt)
        station = "2000,2000,1,1,500"
        self.app = create_app(self.db, secrets.token_bytes(32), camera_station=station)
        base = "/fittings/" + self.phone_v2("/fittings", SELECT)["fitting_id"]
        self.phone_v2(
            base + "/camera-recommendations",
            {
                "revision": 1,
                "station": station,
                "source": "two_view_v1",
                "front": [[3600, 3000]] * 2,
                "side": [[2600, 2150]] * 2,
            },
        )
        self.phone_v2(
            base + "/display-choice",
            {
                "revision": 1,
                "display_version": 0,
                "show_on_device": True,
            },
        )

        def item():
            result = self.phone_v2(base + "/shortlist?revision=1&display_version=1")
            return result["looks"][0]["items"][0]

        self.assertEqual(item()["recommended_size"], "M")
        with psycopg.connect(**self.admin) as c:
            self.product(c, self.shop, "shirt", "L", "alpha")
        current = item()
        self.assertTrue(current["available"])
        self.assertIsNone(current["recommended_size"])
        self.assertEqual(current["reason"], "chart_no_longer_verified")

    def test_camera_fit(self):
        self.receive("camera-shirt", self.shirt)
        self.receive("camera-pants", self.pant)
        station = "2000,2000,1,1,500"
        body = {
            "revision": 1,
            "station": station,
            "source": "two_view_v1",
            "front": [[3600, 3000], [3600, 3000]],
            "side": [[2600, 2150], [2600, 2150]],
        }
        fid = self.phone_v2("/fittings", dict(SELECT, requested_type="full_set"))[
            "fitting_id"
        ]
        base = "/fittings/" + fid
        path = base + "/camera-recommendations"
        self.phone_v2(path, body, 403)
        self.app = create_app(self.db, secrets.token_bytes(32), camera_station=station)
        self.phone_v2(path, body, 404, actor="b0")
        self.phone_v2(base + "/recommendations", body, 422)
        for bad in [
            {"source": "manual"},
            {"size": "M"},
            {"front": [[3600, 3000]]},
            {"side": [[2600, 2150], [2700, 2150]]},
            {"front": [[True, 3000]] * 2},
            {"station": "2050,2000,1,1,500"},
        ]:
            self.phone_v2(path, body | bad, 422)
        key = str(uuid4())
        first = self.phone_v2(path, body, key=key)
        self.assertEqual(first["look_count"], 1)
        self.assertEqual(first["rules_version"], "camera-chart-v1")
        self.assertEqual(self.phone_v2(path, body, key=key), first)
        self.phone_v2(path, body | {"front": [[3601, 3000]] * 2}, 409, key=key)
        self.phone_v2(base + "/shortlist?revision=1&display_version=0", status=403)
        self.phone_v2(
            base + "/display-choice",
            {"revision": 1, "display_version": 0, "show_on_device": True},
        )

        def sizes():
            details = self.phone_v2(base + "/shortlist?revision=1&display_version=1")
            return [x["recommended_size"] for x in details["looks"][0]["items"]]

        self.assertEqual(sizes(), ["M", "32"])
        self.call("acash", "/sales", {"piece_tags": ["camera-shirt"]})
        self.assertEqual(sizes(), [None, "32"])
        self.phone_v2(base + "/finish", {"revision": 1}, 204)
        self.phone_v2(path, body, 404)

    def test_camera_ambiguous_and_stale(self):
        station = "2000,2000,1,1,500"
        self.app = create_app(self.db, secrets.token_bytes(32), camera_station=station)
        self.receive("camera-shirt", self.shirt)
        self.adjacent_shirt(low=97, high=104)
        fid = self.phone_v2("/fittings", SELECT)["fitting_id"]
        base = "/fittings/" + fid
        body = {
            "source": "two_view_v1",
            "station": station,
            "revision": 1,
            "front": [[3600, 3000]] * 2,
            "side": [[2600, 2150]] * 2,
        }
        path = base + "/camera-recommendations"
        self.assertEqual(self.phone_v2(path, body)["look_count"], 0)
        self.phone_v2(base + "/revise", SELECT | {"revision": 1})
        self.phone_v2(path, body, 409)

    def test_camera_uncertain(self):
        self.receive("top", self.shirt)
        station = "2000,2000,1,1,500"
        self.app = create_app(self.db, secrets.token_bytes(32), camera_station=station)
        fid = self.phone_v2("/fittings", SELECT)["fitting_id"]
        path = "/fittings/" + fid + "/camera-recommendations"
        # 354 x 260 is inside 96–101 cm, but one front sample near the
        # lower edge brings the whole uncertainty interval outside the chart.
        body = {
            "revision": 1,
            "station": station,
            "source": "two_view_v1",
            "front": [[3480, 3000], [3540, 3000]],
            "side": [[2600, 2150]] * 2,
        }
        self.assertEqual(self.phone_v2(path, body)["look_count"], 0)

    def test_empty_shortlist_cannot_be_shared(self):
        _, sid = self.ranked()
        self.call("a0", f"/shortlists/{sid}/handoff", {}, 409)

    def phone_v2(self, path, body=None, status=200, *, key=None, actor="a0"):
        res = self.call(actor, path, body, status, key, version=2)
        return res.json() if res.content else None

    def adjacent_shirt(
        self,
        *,
        brand="Test",
        low=101,
        high=108,
        chart=True,
        market="IN",
        system="alpha",
    ):
        """Another stocked label for the same style and colour."""
        with psycopg.connect(**self.admin) as c:
            vid = self.product(c, self.shop, "shirt", "L", system)
            c.execute(
                "UPDATE fv.edition SET brand=%s,size_market=%s WHERE variant_id=%s",
                (brand, market, vid),
            )
            if chart:
                c.execute(
                    """INSERT INTO fv.chart_value
                       (store_id,variant_id,revision,dimension,landmark,basis,source_unit,
                        source_value,min_cm,max_cm,source_ref)
                       VALUES (%s,%s,1,'chest','underarm','body','cm',%s,%s,%s,'synthetic')""",
                    (self.shop, vid, f"{low}-{high}", low, high),
                )
                chart_review.approve(
                    c,
                    self.shop,
                    vid,
                    1,
                    self.owner,
                    dict(
                        SHIRT_CHART,
                        supplier_key="shirtL",
                        size_label="L",
                        size_market=market,
                        size_system=system,
                        brand=brand,
                        source_value=f"{low}-{high}",
                    ),
                )
        self.receive("adjacent-shirt", vid)

    def manual_items(self, observation, garment="shirt"):
        visit = self.phone_v2("/fittings", dict(SELECT, requested_type=garment))
        path = "/fittings/" + visit["fitting_id"]
        summary = self.phone_v2(
            path + "/recommendations", {"revision": 1, "observations": [observation]}
        )
        items = []
        if summary["look_count"]:
            self.phone_v2(
                path + "/display-choice",
                {"revision": 1, "display_version": 0, "show_on_device": True},
            )
            details = self.phone_v2(path + "/shortlist?revision=1&display_version=1")
            items = [look["items"][0] for look in details["looks"]]
        self.phone_v2(path + "/finish", {"revision": 1}, 204)
        return items

    def test_chart_endpoint_sweep_against_integer_units(self):
        # Oracle uses 1/100000 cm ticks. One milli-inch is exactly 254 ticks.
        # PostgreSQL stores 100 ticks per step. Exercise all rounding residues.
        for i in range(100):
            lower, upper = 32000 + i, 33000 + i
            row = {
                "garment_type": "trousers",
                "source_ref": "synthetic",
                "source_unit": "in",
                "source_value": f"32.{i:03}-33.{i:03}",
                "min_cm": Decimal((lower * 254 + 50) // 100) / 1000,
                "max_cm": Decimal((upper * 254 + 50) // 100) / 1000,
            }
            for unit, step in (("in", 254), ("cm", 100)):
                for edge in (lower, upper):
                    for delta in (-1, 0, 1):
                        value = (edge * 254) // step + delta
                        observation = contracts.Manual(
                            dimension="waist",
                            source="manual",
                            amount=Decimal(value) / 1000,
                            unit=unit,
                        )
                        expected = lower * 254 <= value * step <= upper * 254
                        self.assertEqual(
                            fittings.measure_fit(row, {"waist": observation}),
                            ("chart_match", "within_body_range") if expected else None,
                            (i, unit, value),
                        )

    def test_brand_change_requires_fresh_supplier_review(self):
        self.receive("unit", self.shirt)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.edition SET brand='Different' WHERE variant_id=%s",
                (self.shirt,),
            )
        (item,) = self.manual_items(CHEST)
        self.assertIsNone(item["recommended_size"])
        self.assertEqual(item["fit_status"], "fit_unconfirmed")

    def test_offline_review_needs_exact_supplier_and_active_staff(self):
        with psycopg.connect(**self.admin) as c:

            def approve(expected=SHIRT_CHART, actor=self.owner, revision=1):
                return chart_review.approve(
                    c, self.shop, self.shirt, revision, actor, expected
                )

            with self.assertRaisesRegex(chart_review.ReviewError, "revoke_existing"):
                approve()
            for actor in (self.reviewers["bstaff"], self.reviewers["acash"]):
                with self.assertRaisesRegex(
                    chart_review.ReviewError, "reviewer_unavailable"
                ):
                    approve(actor=actor)
                with self.assertRaisesRegex(
                    chart_review.ReviewError, "reviewer_unavailable"
                ):
                    chart_review.revoke(c, self.shop, self.shirt_review, actor)
            self.assertTrue(
                chart_review.revoke(c, self.shop, self.shirt_review, self.owner)
            )
            with self.assertRaisesRegex(chart_review.ReviewError, "supplier_mismatch"):
                approve(revision=2)
            for field in SHIRT_CHART:
                with (
                    self.subTest(field=field),
                    self.assertRaisesRegex(
                        chart_review.ReviewError, "supplier_mismatch"
                    ),
                ):
                    approve(dict(SHIRT_CHART, **{field: "other"}))
            with self.assertRaisesRegex(chart_review.ReviewError, "invalid_evidence"):
                approve(dict(SHIRT_CHART, brand="   "))
            c.execute(
                "UPDATE fv.edition SET size_market=NULL WHERE variant_id=%s",
                (self.shirt,),
            )
            with self.assertRaisesRegex(chart_review.ReviewError, "supplier_mismatch"):
                approve()
            c.execute(
                "UPDATE fv.edition SET size_market='IN' WHERE variant_id=%s",
                (self.shirt,),
            )
            c.execute(
                "UPDATE fv.chart_value SET min_cm=94 WHERE variant_id=%s", (self.shirt,)
            )
            with self.assertRaisesRegex(chart_review.ReviewError, "invalid_range"):
                approve()
            c.execute(
                "UPDATE fv.membership SET revoked_at=now() WHERE account_id=%s",
                (self.owner,),
            )
            with self.assertRaisesRegex(
                chart_review.ReviewError, "reviewer_unavailable"
            ):
                approve()

    def test_chart_drift_is_ineligible_even_if_range_still_fits(self):
        with psycopg.connect(**self.admin) as c:
            c.execute(
                """SELECT set_config('fv.store_id', %s, true),
                         set_config('fv.actor_id', %s, true), set_config('fv.kind','device',true)""",
                (str(self.shop), str(self.phone)),
            )

            def visible():
                return c.execute(
                    "SELECT count(*) FROM fv.reviewed_body_chart WHERE variant_id=%s",
                    (self.shirt,),
                ).fetchone()[0]

            self.assertEqual(visible(), 1)
            for update in (
                "edition SET size_market='US'",
                "edition SET size_system='local'",
                "edition SET size_label='One'",
                "edition SET style_id='different'",
                "chart_value SET landmark='back'",
                "chart_value SET source_ref='different'",
                "chart_value SET min_cm=95,source_value='95-101'",
                "chart_value SET max_cm=102",
                "chart_value SET basis='garment'",
            ):
                with self.subTest(update=update), c.transaction(force_rollback=True):
                    c.execute(
                        "UPDATE fv." + update + " WHERE variant_id=%s", (self.shirt,)
                    )
                    self.assertEqual(visible(), 0)
            c.execute(
                "UPDATE fv.variant SET supplier_key='other' WHERE id=%s", (self.shirt,)
            )
            self.assertEqual(visible(), 0)

    def test_new_ranking_rechecks_market_and_review_withdrawal(self):
        self.receive("unit", self.shirt)

        def size():
            (item,) = self.manual_items(CHEST)
            return item["recommended_size"]

        self.assertEqual(size(), "M")
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.edition SET size_market='US' WHERE variant_id=%s",
                (self.shirt,),
            )
        self.assertIsNone(size())
        with psycopg.connect(**self.admin) as c:
            chart_review.revoke(c, self.shop, self.shirt_review, self.owner)
            replacement = chart_review.approve(
                c,
                self.shop,
                self.shirt,
                1,
                self.owner,
                dict(SHIRT_CHART, size_market="US"),
            )
            self.assertFalse(
                chart_review.revoke(c, self.shop, self.shirt_review, self.owner)
            )
        self.assertEqual(size(), "M")
        with psycopg.connect(**self.admin) as c:
            self.assertTrue(chart_review.revoke(c, self.shop, replacement, self.owner))
        self.assertIsNone(size())

    def test_manual_unverified_source_cannot_confirm_a_size(self):
        self.receive("unit", self.shirt)
        for unit, value, ref in (
            ("unknown", "96-101", "synthetic"),
            ("in", "96-101", "synthetic"),
            ("cm", "90-95", "synthetic"),
            ("cm", "101-96", "synthetic"),
            ("cm", "96-101", "   "),
            ("cm", "around 98", "synthetic"),
        ):
            with self.subTest(unit=unit, value=value, ref=ref):
                with psycopg.connect(**self.admin) as c:
                    c.execute(
                        """UPDATE fv.chart_value SET source_unit=%s, source_value=%s,
                           source_ref=%s WHERE variant_id=%s""",
                        (unit, value, ref, self.shirt),
                    )
                (item,) = self.manual_items(CHEST)
                self.assertIsNone(item["recommended_size"])
                self.assertEqual(item["fit_status"], "fit_unconfirmed")

    def test_v2_mixed_markets_cannot_eliminate_a_stocked_neighbour(self):
        self.receive("shirt", self.shirt)
        self.adjacent_shirt(market="US")
        for amount in (98, 105):
            (item,) = self.manual_items(dict(CHEST, amount=amount))
            self.assertIsNone(item["recommended_size"])
            self.assertEqual(item["reason"], "incompatible_size_charts")
        self.call("acash", "/sales", {"piece_tags": ["adjacent-shirt"]})
        (item,) = self.manual_items(CHEST)
        self.assertEqual(item["recommended_size"], "M")

    def test_v2_mixed_size_systems_cannot_confirm_a_measurement(self):
        self.receive("shirt", self.shirt)
        self.adjacent_shirt(system="supplier-alpha")
        (item,) = self.manual_items(CHEST)
        self.assertEqual(item["fit_status"], "fit_unconfirmed")
        self.assertIsNone(item["recommended_size"])
        self.assertEqual(item["reason"], "incompatible_size_charts")

    def test_legacy_mixed_market_advice_cannot_survive_a_read(self):
        self.adjacent_shirt(market="US")
        # Recreate v4's original decision only. The real supplier reviews,
        # stock and the subsequent device and saved reads stay untouched.
        current = fittings.candidates

        def legacy(rows, inputs):
            return current((dict(r, size_market="IN") for r in rows), inputs)

        with (
            patch.object(fittings, "candidates", legacy),
            patch.object(fittings, "VERSION", "manual-chart-v4"),
        ):
            path, sid, _, claim = self.issue()
        with psycopg.connect(**self.admin) as c:
            (original,) = c.execute(
                "SELECT presentation FROM fv.shortlist WHERE id=%s", (sid,)
            ).fetchone()
        self.assertEqual(original["looks"][0]["items"][0]["recommended_size"], "M")
        self.call(None, "/claims", claim, browser="phone")
        self.call("me", "/claims/complete", {}, browser="phone")
        for actor, url in (
            ("a0", path + "/shortlist"),
            ("me", f"/me/shortlists/{sid}"),
        ):
            item = self.call(actor, url).json()["looks"][0]["items"][0]
            self.assertIsNone(item["recommended_size"])
            self.assertEqual(item["reason"], "chart_no_longer_verified")
            self.assertTrue(item["available"])
        self.call("a0", path + "/finish", {"revision": 1}, 204)

    def test_sold_out_chart_advice_disappears_on_active_and_saved_reads(self):
        path, sid, _, claim = self.issue()
        self.call(None, "/claims", claim, browser="phone")
        self.call("me", "/claims/complete", {}, browser="phone")
        paths = [("a0", path + "/shortlist"), ("me", f"/me/shortlists/{sid}")]

        def item(actor, url):
            return self.call(actor, url).json()["looks"][0]["items"][0]

        original = item(*paths[0])
        self.assertEqual(original["recommended_size"], "M")
        sale = self.call("acash", "/sales", {"piece_tags": ["X"]}).json()
        for route in paths:
            self.assertEqual(
                item(*route),
                dict(
                    original,
                    available=False,
                    recommended_size=None,
                    fit_status="fit_unconfirmed",
                    reason="size_unavailable",
                ),
            )
        self.call(
            "astaff", "/returns", {"piece_tags": ["X"], "sale_id": sale["sale_id"]}
        )
        for route in paths:
            self.assertEqual(item(*route), original)
        self.call("a0", path + "/finish", {"revision": 1}, 204)

    def test_v2_returned_overlapping_size_invalidates_old_chart_match(self):
        self.receive("shirt", self.shirt)
        self.receive("pants", self.pant)
        self.adjacent_shirt(low=97)
        tags = {"piece_tags": ["adjacent-shirt"]}
        sale = self.call("acash", "/sales", tags).json()
        path = "/fittings/" + self.phone_v2("/fittings", SELECT)["fitting_id"]
        key = str(uuid4())
        ranked = self.phone_v2(path + "/recommendations", ANALYSE, key=key)
        self.phone_v2(
            path + "/display-choice",
            {"revision": 1, "display_version": 0, "show_on_device": True},
        )
        read = path + "/shortlist?revision=1&display_version=1"
        top, label = self.phone_v2(read)["looks"][0]["items"]
        self.assertEqual(top["recommended_size"], "M")
        self.receive("more-shirts", self.shirt)
        self.assertEqual(self.phone_v2(read)["looks"][0]["items"], [top, label])

        # Both M and L now cover 98 cm. An old rank cannot rule out L.
        self.call("astaff", "/returns", dict(tags, sale_id=sale["sale_id"]))
        self.assertEqual(
            ranked, self.phone_v2(path + "/recommendations", ANALYSE, key=key)
        )
        changed, other = self.phone_v2(read)["looks"][0]["items"]
        self.assertEqual(other, label)
        self.assertEqual(
            changed,
            dict(
                top,
                fit_status="fit_unconfirmed",
                recommended_size=None,
                reason="chart_no_longer_verified",
            ),
        )
        self.call("acash", "/sales", tags)
        self.assertEqual(self.phone_v2(read)["looks"][0]["items"], [top, label])
        self.phone_v2(path + "/finish", {"revision": 1}, 204)

    def test_new_brand_does_not_unconfirm_a_different_brand(self):
        self.receive("shirt", self.shirt)
        path, _ = self.ranked()
        self.adjacent_shirt(brand="Unrelated", chart=False)
        item = self.call("a0", path + "/shortlist").json()["looks"][0]["items"][0]
        self.assertEqual(
            (item["fit_status"], item["recommended_size"]), ("chart_match", "M")
        )
        self.call("a0", path + "/finish", {"revision": 1}, 204)

    def test_saved_match_requires_coverage_of_new_stock(self):
        path, sid, _, claim = self.issue()
        self.call(None, "/claims", claim, browser="phone")
        self.call("a0", path + "/finish", {"revision": 1}, 204)
        self.call("me", "/claims/complete", {}, browser="phone")

        def item():
            saved = self.call("me", f"/me/shortlists/{sid}").json()
            return saved["looks"][0]["items"][0]

        original = item()
        self.assertEqual(original["recommended_size"], "M")
        self.receive("different-garment", self.pant)
        self.assertEqual(item(), original)
        self.adjacent_shirt(chart=False)
        after = item()
        self.assertTrue(after["available"])
        self.assertEqual(after["fit_status"], "fit_unconfirmed")
        self.assertIsNone(after["recommended_size"])

    def test_v2_excluded_neighbour_withdrawal_and_replay(self):
        self.receive("shirt", self.shirt)
        self.receive("pants", self.pant)
        self.adjacent_shirt()
        path = "/fittings/" + self.phone_v2("/fittings", SELECT)["fitting_id"]
        key = str(uuid4())
        ranked = self.phone_v2(path + "/recommendations", ANALYSE, key=key)
        read = path + "/shortlist?revision=1&display_version=1"
        self.phone_v2(
            path + "/display-choice",
            {"revision": 1, "display_version": 0, "show_on_device": True},
        )
        original = self.phone_v2(read)
        top, label = original["looks"][0]["items"]
        self.assertEqual(top["recommended_size"], "M")
        with psycopg.connect(**self.admin) as c:
            adjacent = c.execute(
                """SELECT id FROM fv.chart_review WHERE store_id=%s
                AND evidence->>'size_label'='L'""",
                (self.shop,),
            ).fetchone()[0]
            self.assertTrue(chart_review.revoke(c, self.shop, adjacent, self.owner))
        self.assertEqual(
            ranked, self.phone_v2(path + "/recommendations", ANALYSE, key=key)
        )
        after = self.phone_v2(read)
        self.assertEqual(after["shortlist_id"], original["shortlist_id"])
        changed, unchanged = after["looks"][0]["items"]
        self.assertEqual(
            changed,
            dict(
                top,
                fit_status="fit_unconfirmed",
                recommended_size=None,
                reason="chart_no_longer_verified",
            ),
        )
        self.assertEqual(unchanged, label)
        self.assertNotIn("chart_reviews", str(after))
        self.phone_v2(
            path + "/display-choice",
            {"revision": 1, "display_version": 1, "show_on_device": False},
        )
        self.phone_v2(read, status=409)
        self.phone_v2(path + "/finish", {"revision": 1}, 204)

    def test_saved_chart_drift_legacy_and_unrelated_reviews(self):
        path, sid, _, claim = self.issue()
        self.call(None, "/claims", claim, browser="phone")
        self.call("a0", path + "/finish", {"revision": 1}, 204)
        self.call("me", "/claims/complete", {}, browser="phone")

        def size():
            saved = self.call("me", f"/me/shortlists/{sid}")
            self.assertEqual(saved.headers["cache-control"], "no-store")
            return saved.json()["looks"][0]["items"][0]["recommended_size"]

        with psycopg.connect(**self.admin) as c:
            chart_review.revoke(c, self.shop, self.pant_review, self.owner)
        self.assertEqual(size(), "M")
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.edition SET size_market='US' WHERE variant_id=%s",
                (self.shirt,),
            )
        self.assertIsNone(size())
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.edition SET size_market='IN' WHERE variant_id=%s",
                (self.shirt,),
            )
            c.execute(
                "UPDATE fv.look_item SET chart_reviews=NULL WHERE variant_id=%s",
                (self.shirt,),
            )
        self.assertIsNone(size())

    def test_public_range_rehearsal_with_disposable_stock(self):
        # Copy only the numerical metric ranges into fictitious, reviewed
        # records. No vendor name, approval, SKU or stock is inferred.
        pieces = {}
        with psycopg.connect(**self.admin) as c:
            for brand, style in (("FixtureA", "IM33"), ("FixtureB", "T25/2965M")):
                for row in replay_public.columns(style)[0]:
                    label = row["size_label"]
                    key = brand + "-" + label
                    vid = self.product(
                        c, self.shop, "shirt", label, "alpha", supplier_key=key
                    )
                    pieces[key] = vid
                    c.execute(
                        "UPDATE fv.edition SET brand=%s WHERE variant_id=%s",
                        (brand, vid),
                    )
                    c.execute(
                        """INSERT INTO fv.chart_value
                        (store_id,variant_id,revision,dimension,landmark,basis,source_unit,
                        source_value,min_cm,max_cm,source_ref)
                        VALUES (%s,%s,1,'chest','underarm','body','cm',%s,%s,%s,'synthetic')""",
                        (
                            self.shop,
                            vid,
                            row["source_value"],
                            row["min_cm"],
                            row["max_cm"],
                        ),
                    )
                    chart_review.approve(
                        c,
                        self.shop,
                        vid,
                        1,
                        self.owner,
                        dict(
                            SHIRT_CHART,
                            brand=brand,
                            supplier_key=key,
                            size_label=label,
                            source_value=row["source_value"],
                        ),
                    )

        def sizes(cm):
            return sorted(
                (i["brand"], i["recommended_size"])
                for i in self.manual_items(dict(CHEST, amount=cm))
            )

        self.assertEqual(sizes(92), [])
        for key, vid in pieces.items():
            self.receive(key, vid)
        self.assertEqual(sizes(92), [("FixtureA", "M"), ("FixtureB", "S")])
        self.assertEqual(sizes(98), [("FixtureB", "M")])
        self.assertEqual(sizes(132), [("FixtureB", None)])
        self.call("acash", "/sales", {"piece_tags": ["FixtureB-S"]})
        self.assertEqual(sizes(92), [("FixtureA", "M")])

    def test_unverified_pants_require_manual_choice(self):
        with psycopg.connect(**self.admin) as c:
            vid = self.product(c, self.shop, "trousers", "M", "alpha")
        self.receive("unverified-pants", vid)
        (item,) = self.manual_items(
            dict(CHEST, dimension="waist", amount=82), "trousers"
        )
        self.assertEqual(
            (item["fit_status"], item["recommended_size"]), ("fit_unconfirmed", None)
        )
        (chosen,) = self.manual_items(
            dict(WAIST, size_label="M", size_system="alpha"), "trousers"
        )
        self.assertEqual(
            (chosen["fit_status"], chosen["recommended_size"]), ("label_match", "M")
        )
        self.assertEqual(self.manual_items(dict(WAIST, size_label="M"), "trousers"), [])

    def test_manual_missing_neighbour_chart_keeps_choice_open(self):
        self.receive("unit", self.shirt)
        self.adjacent_shirt(chart=False)
        (item,) = self.manual_items(CHEST)
        self.assertEqual(item["fit_status"], "fit_unconfirmed")
        self.assertIsNone(item["recommended_size"])

    def test_manual_same_style_overlap_excludes_sold_out_label(self):
        self.receive("unit", self.shirt)
        self.adjacent_shirt(low=97)
        (item,) = self.manual_items(CHEST)
        self.assertEqual(
            (item["reason"], item["recommended_size"]), ("ambiguous_range", None)
        )
        self.call("acash", "/sales", {"piece_tags": ["adjacent-shirt"]})
        (item,) = self.manual_items(CHEST)
        self.assertEqual(
            (item["variant_id"], item["recommended_size"]), (self.shirt, "M")
        )
        self.assertEqual(self.manual_items(dict(CHEST, amount=105)), [])

    def test_manual_shared_boundary_and_neighbours(self):
        self.receive("unit", self.shirt)
        self.adjacent_shirt()
        for amount, expected in (
            ("95.999", []),
            ("96", ["M"]),
            ("100.999", ["M"]),
            ("101", [None]),
            ("101.001", ["L"]),
            ("108", ["L"]),
            ("108.001", []),
        ):
            with self.subTest(amount=amount):
                items = self.manual_items(dict(CHEST, amount=amount))
                self.assertEqual([item["recommended_size"] for item in items], expected)

    def test_manual_brand_isolation(self):
        self.receive("unit", self.shirt)
        self.adjacent_shirt(brand="Second", low=97, high=102)
        items = self.manual_items(CHEST)
        self.assertCountEqual(
            [(item["brand"], item["recommended_size"]) for item in items],
            [("Test", "M"), ("Second", "L")],
        )

    def test_manual_source_inches_compare_before_database_rounding(self):
        self.receive("unit", self.pant)
        # Source endpoints are 81.28254 and 83.82254 cm. Stored at 3 decimals.
        with psycopg.connect(**self.admin) as c:
            c.execute(
                """UPDATE fv.chart_value SET source_unit='in', source_value='32.001 – 33.001',
                   min_cm=81.283, max_cm=83.823 WHERE variant_id=%s""",
                (self.pant,),
            )
            chart_review.revoke(c, self.shop, self.pant_review, self.owner)
            chart_review.approve(
                c,
                self.shop,
                self.pant,
                1,
                self.owner,
                dict(PANT_CHART, source_unit="in", source_value="32.001 – 33.001"),
            )
        for unit, value, expected in (
            ("in", "32", []),
            ("in", "32.001", ["32"]),
            ("in", "33.001", ["32"]),
            ("cm", "81.282", []),
            ("cm", "81.283", ["32"]),
            ("cm", "83.822", ["32"]),
            ("cm", "83.823", []),
        ):
            with self.subTest(unit=unit, value=value):
                obs = dict(CHEST, dimension="waist", amount=value, unit=unit)
                items = self.manual_items(obs, "trousers")
                self.assertEqual([i["recommended_size"] for i in items], expected)
        (item,) = self.manual_items(WAIST, "trousers")
        self.assertEqual(
            (item["fit_status"], item["reason"]), ("label_match", "requested_label")
        )
        self.assertEqual(
            self.manual_items(dict(WAIST, size_system="other"), "trousers"), []
        )

    def test_manual_conflicting_inputs_leave_no_rank_or_observations(self):
        fid = self.phone_v2("/fittings", SELECT)["fitting_id"]
        path = "/fittings/" + fid + "/recommendations"
        key = str(uuid4())
        for conflict in (
            [WAIST, dict(CHEST, dimension="waist")],
            [CHEST, dict(CHEST, unit="in")],
        ):
            self.phone_v2(path, {"revision": 1, "observations": conflict}, 422, key=key)
        self.assertEqual(self.stored_inputs(fid), [])
        self.assertEqual(self.rank_storage(fid), (0, 0, 0, 0, 0))
        self.phone_v2(path, ANALYSE, key=key)
        self.assertEqual(self.stored_inputs(fid), [(1, "label"), (1, "manual")])

    def stored_inputs(self, fid):
        # Count even closed and superseded inputs, outside device row policies.
        with psycopg.connect(**self.admin) as c:
            return c.execute(
                """SELECT revision, source FROM fv.observation
                   WHERE store_id=%s AND fitting_id=%s ORDER BY revision, source""",
                (self.shop, fid),
            ).fetchall()

    def rank_storage(self, fid):
        # Bypass the API's visibility filter. Track both representations of
        # the result and both places a measurement fingerprint could remain.
        with psycopg.connect(**self.admin) as c:
            return c.execute(
                """WITH results AS (
                    SELECT store_id,id FROM fv.shortlist WHERE store_id=%s AND fitting_id=%s
                ), outfits AS (
                    SELECT o.store_id,o.id FROM fv.outfit o JOIN results r
                    ON (o.store_id,o.shortlist_id)=(r.store_id,r.id)
                )
                SELECT (SELECT count(*) FROM results), (SELECT count(*) FROM outfits),
                       (SELECT count(*) FROM fv.look_item i JOIN outfits o
                        ON (i.store_id,i.outfit_id)=(o.store_id,o.id)),
                       count(fingerprint), count(*)
                FROM fv.fitting_command
                WHERE store_id=%s AND fitting_id=%s AND operation='rank'""",
                (self.shop, fid, self.shop, fid),
            ).fetchone()

    def test_v2_retire_results_without_reopening_rank_keys(self):
        self.receive("unit", self.shirt)
        fid = self.phone_v2("/fittings", SELECT)["fitting_id"]
        path = "/fittings/" + fid
        rank = path + "/recommendations"
        first, second = str(uuid4()), str(uuid4())
        summary = self.phone_v2(rank, ANALYSE, key=first)
        self.assertEqual(self.phone_v2(rank, ANALYSE, key=second), summary)
        self.phone_v2(rank, {"revision": 1}, 409, key=first)
        self.assertEqual(self.rank_storage(fid), (1, 1, 1, 2, 2))
        self.phone_v2(path + "/revise", dict(SELECT, revision=1))
        self.assertEqual(self.rank_storage(fid), (0, 0, 0, 0, 2))
        revised = dict(ANALYSE, revision=2)
        for key in (first, second):
            stale = self.phone_v2(rank, ANALYSE, 409, key=key)
            self.assertEqual(stale, self.phone_v2(rank, {"revision": 1}, 409, key=key))
            self.phone_v2(rank, revised, 409, key=key)
        third = str(uuid4())
        self.phone_v2(rank, revised, key=third)
        self.assertEqual(self.rank_storage(fid), (1, 1, 1, 1, 3))
        self.phone_v2(path + "/finish", {"revision": 2}, 204)
        self.assertEqual(self.rank_storage(fid), (0, 0, 0, 0, 3))
        self.phone_v2(rank, revised, 404, key=third)
        later = self.phone_v2("/fittings", SELECT)["fitting_id"]
        self.phone_v2(f"/fittings/{later}/recommendations", ANALYSE, 409, key=first)
        self.assertEqual(self.rank_storage(later), (0, 0, 0, 0, 0))

    def test_expiry_bounded_backoff_and_backlog(self):
        delays, events = [], []
        failure = psycopg.OperationalError("private connection detail")
        backlog = {"closed": 100, "overdue": 3, "oldest_seconds": 67}
        busy = dict(backlog, closed=0)
        results = [failure] * 6 + [backlog, busy, failure]

        class Clock:
            def is_set(self):
                return len(delays) >= len(results)

            def wait(self, seconds):
                delays.append(seconds)

        with patch.object(expiry, "tick", side_effect=results):
            expiry.run({}, Clock(), events.append)
        self.assertEqual(delays, [5, 10, 20, 40, 60, 60, 2, 30, 5])
        self.assertNotIn("private connection detail", str(events))
        self.assertEqual(events[-1], {"event": "expiry_failed", "consecutive": 1})

    def test_expiry_worker_scoped_recovery_and_locked_visit(self):
        # Synthetic login without application or table privileges.
        password = secrets.token_urlsafe(32)
        db = dict(self.admin, user="test_expiry", password=password)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                sql.SQL(
                    "CREATE ROLE test_expiry LOGIN NOINHERIT PASSWORD {} IN ROLE fv_expiry"
                ).format(sql.Literal(password))
            )
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            expiry.tick(self.db)
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            expiry.tick(db)
        with psycopg.connect(**db) as c:
            c.execute("SET LOCAL ROLE fv_expiry")
            for query in (
                "SELECT * FROM fv.observation",
                "SELECT * FROM fv.expiry_assignment",
                "SELECT fv.expire_manual_fittings(gen_random_uuid())",
            ):
                with (
                    self.assertRaises(psycopg.errors.InsufficientPrivilege),
                    c.transaction(),
                ):
                    c.execute(query)

        self.receive("worker-unit", self.shirt)
        ids = []
        for actor in ("a0", "b0"):
            fid = self.phone_v2("/fittings", SELECT, actor=actor)["fitting_id"]
            self.phone_v2(f"/fittings/{fid}/recommendations", ANALYSE, actor=actor)
            ids.append(fid)
        with psycopg.connect(**self.admin) as c:
            c.execute(
                """UPDATE fv.fitting SET last_activity_at=now()-interval '4 minutes'
                   WHERE store_id IN (%s,%s)""",
                (self.shop, self.other),
            )
            c.execute(
                "INSERT INTO fv.expiry_assignment VALUES ('test_expiry'::regrole,%s)",
                (self.shop,),
            )
        with psycopg.connect(**self.admin) as busy:
            busy.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s::text,0))",
                (self.phone,),
            )
            blocked = expiry.tick(db)
            self.assertEqual((blocked["closed"], blocked["overdue"]), (0, 1))
            self.assertGreaterEqual(blocked["oldest_seconds"], 120)
            self.assertEqual(self.rank_storage(ids[0]), (1, 1, 1, 1, 1))

        # First tick fails to connect. Advance a simulated clock and restore
        # the test cluster address. No device request can cause the cleanup.
        events, delays = [], []
        settings = dict(db, port=0)

        class Clock:
            def is_set(self):
                return len(delays) >= 3

            def wait(self, seconds):
                delays.append(seconds)
                settings.update(db)

        expiry.run(settings, Clock(), events.append)
        self.assertEqual(delays, [5, 30, 30])
        self.assertEqual(events[0], {"event": "expiry_failed", "consecutive": 1})
        self.assertEqual(
            events[1],
            {
                "event": "expiry_checked",
                "closed": 1,
                "overdue": 0,
                "oldest_seconds": 0,
            },
        )
        self.assertEqual(events[2], dict(events[1], closed=0))
        self.assertEqual(self.rank_storage(ids[0]), (0, 0, 0, 0, 1))
        self.assertEqual(self.stored_inputs(ids[0]), [])
        with psycopg.connect(**self.admin) as c:
            self.assertEqual(
                c.execute(
                    """SELECT count(*) FROM fv.observation o JOIN fv.fitting f
                   ON (f.store_id,f.id)=(o.store_id,o.fitting_id)
                   WHERE f.store_id=%s AND f.ended_at IS NULL""",
                    (self.other,),
                ).fetchone()[0],
                2,
            )

    def test_v2_unsaved_inputs_follow_revision_and_finish(self):
        self.receive("unit", self.shirt)
        fid = self.phone_v2("/fittings", SELECT)["fitting_id"]
        path = "/fittings/" + fid
        other = self.phone_v2("/fittings", SELECT, actor="a1")["fitting_id"]
        self.phone_v2(f"/fittings/{other}/recommendations", ANALYSE, actor="a1")
        self.phone_v2(path + "/recommendations", ANALYSE)
        both = [(1, "label"), (1, "manual")]
        self.assertEqual(self.stored_inputs(fid), both)
        key = str(uuid4())
        self.phone_v2(path + "/revise", dict(SELECT, revision=1), key=key)
        self.assertEqual(self.stored_inputs(fid), [])
        self.phone_v2(
            path + "/recommendations", {"revision": 2, "observations": [CHEST]}
        )
        self.phone_v2(path + "/revise", dict(SELECT, revision=1), key=key)
        self.phone_v2(path + "/finish", {"revision": 1}, 409)
        self.assertEqual(self.stored_inputs(fid), [(2, "manual")])
        end_key = str(uuid4())
        for _ in range(2):
            self.phone_v2(path + "/finish", {"revision": 2}, 204, key=end_key)
            self.assertEqual(self.stored_inputs(fid), [])
            self.assertEqual(self.stored_inputs(other), both)

    def test_v2_one_manual_fitting_stock_change_and_new_shopper(self):
        self.receive("shirt-tag", self.shirt)
        self.receive("bottom-tag", self.pant)
        path = "/fittings/" + self.phone_v2("/fittings", SELECT)["fitting_id"]
        key = str(uuid4())
        summary = self.phone_v2(path + "/recommendations", ANALYSE, key=key)
        reordered = {"revision": 1, "observations": [WAIST, CHEST]}
        self.assertEqual(
            summary, self.phone_v2(path + "/recommendations", reordered, key=key)
        )
        self.phone_v2(path + "/recommendations", {"revision": 1}, 409, key=key)
        self.assertEqual(summary["look_count"], 1)
        self.assertTrue(
            {"looks", "items", "recommended_size", "display_code"}.isdisjoint(summary)
        )
        choice = {"revision": 1, "display_version": 0, "show_on_device": True}
        self.phone_v2(path + "/display-choice", choice)
        read = path + "/shortlist?revision=1&display_version=1"
        before = self.phone_v2(read)
        top, bottom = before["looks"][0]["items"]
        self.assertEqual((top["role"], top["recommended_size"]), ("requested", "M"))
        self.assertEqual(
            (bottom["role"], bottom["recommended_size"]), ("suggested", "32")
        )
        self.call("acash", "/sales", {"piece_tags": ["shirt-tag"]})
        after = self.phone_v2(read)
        self.assertEqual(before["shortlist_id"], after["shortlist_id"])
        self.assertGreater(
            after["current_stock_revision"], before["current_stock_revision"]
        )
        self.assertEqual(
            [i["available"] for i in after["looks"][0]["items"]], [False, True]
        )
        sold, still_available = after["looks"][0]["items"]
        self.assertIsNone(sold["recommended_size"])
        self.assertEqual(sold["reason"], "size_unavailable")
        self.assertEqual(still_available, bottom)
        self.phone_v2(path + "/finish", {"revision": 1}, 204)
        self.phone_v2(read, status=404)
        next_visit = self.phone_v2("/fittings", dict(SELECT, requested_type="trousers"))
        second = "/fittings/" + next_visit["fitting_id"]
        self.phone_v2(second + "/recommendations", {"revision": 1})
        self.phone_v2(second + "/shortlist?revision=1&display_version=0", status=403)
        self.phone_v2(second + "/display-choice", choice)
        item = self.phone_v2(second + "/shortlist?revision=1&display_version=1")[
            "looks"
        ][0]["items"][0]
        self.assertEqual(item["fit_status"], "fit_unconfirmed")
        self.assertIsNone(item["recommended_size"])

    def test_v2_empty_and_unranked_never_disclose(self):
        path = "/fittings/" + self.phone_v2("/fittings", SELECT)["fitting_id"]
        yes = {"revision": 1, "display_version": 0, "show_on_device": True}
        self.phone_v2(path + "/display-choice", yes, 409)
        summary = self.phone_v2(path + "/recommendations", ANALYSE)
        self.assertEqual(summary["look_count"], 0)
        self.assertEqual(summary["empty_reason"], "no_eligible_stock")
        self.assertEqual(
            set(summary),
            {
                "revision",
                "shortlist_id",
                "rules_version",
                "catalogue_revision",
                "stock_revision",
                "look_count",
                "empty_reason",
            },
        )
        self.phone_v2(path + "/display-choice", yes, 409)
        self.phone_v2(path + "/shortlist?revision=1&display_version=0", status=403)
        self.phone_v2(path + "/shortlist", status=422)

    def test_v2_display_requires_explicit_boolean_and_current_device(self):
        self.receive("unit", self.shirt)
        path = "/fittings/" + self.phone_v2("/fittings", SELECT)["fitting_id"]
        self.phone_v2(path + "/recommendations", ANALYSE)
        choice = path + "/display-choice"
        yes = {"revision": 1, "display_version": 0, "show_on_device": True}
        for invalid in (0, 1, "true", "false", None):
            self.phone_v2(choice, dict(yes, show_on_device=invalid), 422)
        for actor, status in [
            ("a1", 404),
            ("b0", 404),
            ("astaff", 403),
            ("me", 403),
            (None, 401),
        ]:
            self.phone_v2(choice, yes, status, actor=actor)
        self.phone_v2(path + "/shortlist?revision=1&display_version=0", status=403)
        self.phone_v2(choice, yes)
        for actor in ("a1", "b0"):
            self.assertIsNone(
                self.phone_v2("/device/active-fitting", actor=actor)["active"]
            )
            self.phone_v2(
                path + "/shortlist?revision=1&display_version=1",
                status=404,
                actor=actor,
            )
        with psycopg.connect(**self.admin) as c:
            c.execute(
                "UPDATE fv.device SET revoked_at=now() WHERE id=%s", (self.phone,)
            )
        self.phone_v2(path + "/shortlist?revision=1&display_version=1", status=403)

    def test_v2_reconcile_lost_revision_and_finish(self):
        self.receive("unit", self.shirt)
        start_key = str(uuid4())
        initial = self.phone_v2("/fittings", SELECT, key=start_key)
        path = "/fittings/" + initial["fitting_id"]
        self.assertEqual(self.phone_v2("/fittings", SELECT, key=start_key), initial)
        self.phone_v2(path + "/recommendations", ANALYSE)
        self.phone_v2(
            path + "/display-choice",
            {"revision": 1, "display_version": 0, "show_on_device": True},
        )
        key = str(uuid4())
        change = dict(SELECT, revision=1, requested_type="full_set")
        updated = self.phone_v2(path + "/revise", change, key=key)
        self.assertEqual(updated["revision"], 2)
        self.assertEqual(updated["display_version"], 0)
        self.assertEqual(self.phone_v2(path + "/revise", change, key=key), updated)
        current = self.phone_v2("/device/active-fitting")["active"]
        self.assertEqual(current, updated)
        self.assertEqual(
            set(current),
            {
                "fitting_id",
                "revision",
                "display_version",
                "idle_expires_at",
                "expires_at",
            },
        )
        self.phone_v2(
            path + "/revise", dict(change, requested_type="trousers"), 409, key=key
        )
        self.phone_v2(path + "/shortlist?revision=1&display_version=1", status=409)
        self.phone_v2(path + "/shortlist?revision=2&display_version=0", status=403)
        self.phone_v2(path + "/finish", {"revision": 1}, 409)
        end_key = str(uuid4())
        self.phone_v2(path + "/finish", {"revision": 2}, 204, key=end_key)
        self.assertIsNone(self.phone_v2("/device/active-fitting")["active"])
        self.phone_v2(path + "/revise", change, 404, key=key)
        self.phone_v2("/fittings", SELECT, 409, key=start_key)
        second = self.phone_v2("/fittings", SELECT)
        self.phone_v2(path + "/finish", {"revision": 2}, 204, key=end_key)
        self.assertEqual(self.phone_v2("/device/active-fitting")["active"], second)

    def test_v2_isolated_from_legacy_reads_writes_and_handoff(self):
        self.receive("unit", self.shirt)
        path = "/fittings/" + self.phone_v2("/fittings", SELECT)["fitting_id"]
        rank = self.phone_v2(path + "/recommendations", ANALYSE)
        self.call("a0", path + "/shortlist", status=404)
        self.call("a0", path + "/revise", dict(SELECT, revision=1), 404)
        self.call("a0", path + "/recommendations", ANALYSE, 404)
        self.call("a0", path + "/finish", {"revision": 1}, 404)
        self.call("a0", "/shortlists/" + rank["shortlist_id"] + "/handoff", {}, 404)
        self.phone_v2(path + "/finish", {"revision": 1}, 204)
        old, _sid = self.ranked()
        self.assertIsNone(self.phone_v2("/device/active-fitting")["active"])
        self.phone_v2(old + "/finish", {"revision": 1}, 404)
        self.phone_v2(old + "/shortlist?revision=1&display_version=0", status=404)
        self.assertTrue(self.call("a0", old + "/shortlist").json()["looks"])

    def test_v2_deadlines_reads_and_retries_do_not_renew(self):
        self.receive("unit", self.shirt)
        for expression in (
            "last_activity_at=now()-interval '121 seconds'",
            "started_at=now()-interval '16 minutes'",
        ):
            initial = self.phone_v2("/fittings", SELECT)
            fid = initial["fitting_id"]
            path = "/fittings/" + fid
            key = str(uuid4())
            active = self.phone_v2(path + "/activity", {"revision": 1}, key=key)
            self.assertEqual(
                active, self.phone_v2(path + "/activity", {"revision": 1}, key=key)
            )
            self.assertEqual(active, self.phone_v2("/device/active-fitting")["active"])
            self.phone_v2(path + "/recommendations", ANALYSE)
            self.phone_v2(
                path + "/display-choice",
                {"revision": 1, "display_version": 0, "show_on_device": True},
            )
            with psycopg.connect(**self.admin) as c:
                c.execute(
                    sql.SQL("UPDATE fv.fitting SET {} WHERE id=%s").format(
                        sql.SQL(expression)
                    ),
                    (fid,),
                )
            self.phone_v2(path + "/shortlist?revision=1&display_version=1", status=404)
            self.phone_v2(path + "/activity", {"revision": 1}, 404, key=key)
            # Failed calls roll the expiry transaction back. Recovery commits it.
            self.assertEqual(self.stored_inputs(fid), [(1, "label"), (1, "manual")])
            self.assertIsNone(self.phone_v2("/device/active-fitting")["active"])
            self.assertEqual(self.stored_inputs(fid), [])
            self.assertEqual(self.rank_storage(fid), (0, 0, 0, 0, 1))
            self.phone_v2(path + "/recommendations", ANALYSE, 404)

    def test_v2_competing_display_choices_commit_once(self):
        self.receive("unit", self.shirt)
        path = "/fittings/" + self.phone_v2("/fittings", SELECT)["fitting_id"]
        self.phone_v2(path + "/recommendations", ANALYSE)
        with ThreadPoolExecutor(2) as pool:
            attempts = [
                pool.submit(
                    self.call,
                    "a0",
                    path + "/display-choice",
                    {"revision": 1, "display_version": 0, "show_on_device": choice},
                    None,
                    version=2,
                )
                for choice in (True, False)
            ]
            results = [future.result() for future in attempts]
        self.assertCountEqual([r.status_code for r in results], [200, 409])
        self.assertEqual(
            self.phone_v2("/device/active-fitting")["active"]["display_version"], 1
        )
        self.phone_v2(
            path + "/shortlist?revision=1&display_version=1",
            status=200 if results[0].status_code == 200 else 403,
        )

    def test_stale_yes_after_no_then_redraw(self):
        self.receive("unit", self.shirt)
        path = "/fittings/" + self.phone_v2("/fittings", SELECT)["fitting_id"]
        rank = self.phone_v2(path + "/recommendations", ANALYSE)
        self.assertEqual(rank["look_count"], 1)
        self.assertIsNone(rank["empty_reason"])
        self.assertNotIn("looks", rank)
        choice = path + "/display-choice"
        read = path + "/shortlist?revision=1&display_version="
        self.phone_v2(read + "0", status=403)
        yes = {"revision": 1, "display_version": 0, "show_on_device": True}
        key = str(uuid4())
        first = self.phone_v2(choice, yes, key=key)
        self.assertEqual(first["display_version"], 1)
        self.assertIs(first["show_on_device"], True)
        self.assertEqual(self.phone_v2(choice, yes, key=key), first)
        self.assertEqual(len(self.phone_v2(read + "1")["looks"]), 1)
        no = dict(yes, display_version=1, show_on_device=False)
        self.phone_v2(choice, no, 409, key=key)
        hidden = self.phone_v2(choice, no)
        self.assertEqual(hidden["display_version"], 2)
        self.assertIs(hidden["show_on_device"], False)
        self.phone_v2(choice, yes, 409, key=key)
        self.phone_v2(choice, yes, 409)
        self.phone_v2(read + "1", status=409)
        self.phone_v2(read + "2", status=403)
        self.assertEqual(self.phone_v2(path + "/recommendations", ANALYSE), rank)
        self.phone_v2(read + "2", status=403)
        again = self.phone_v2(choice, dict(yes, display_version=2))
        self.assertEqual(again["display_version"], 3)
        data = self.phone_v2(read + "3")
        self.assertEqual((data["revision"], data["display_version"]), (1, 3))
        self.phone_v2(read + "2", status=409)

    def test_openapi_lists_explicit_errors(self):
        spec = self.app.openapi()
        for path in [
            "/v1/fittings",
            "/v1/stock/receipts",
            "/v1/sales",
            "/v1/fittings/{fitting_id}/recommendations",
        ]:
            route = spec["paths"][path]["post"]
            self.assertTrue(route["security"])
            self.assertTrue(
                {"401", "403", "404", "409", "422"} <= route["responses"].keys()
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
