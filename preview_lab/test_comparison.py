import json
from base64 import b64decode
from dataclasses import replace
from decimal import Decimal
from unittest import TestCase

from comparison import GOOGLE, MAX, V16, Observation, plans, report, summarize


class PairedDryRun(TestCase):
    def test_roles_and_inputs(self):
        batches = list(plans())
        self.assertEqual(len(batches), 2)
        for person, garment, bodies in batches:
            self.assertNotEqual(person, garment)
            self.assertEqual(set(bodies), {MAX, V16, GOOGLE})
            for model, field in [(MAX, "product_image"), (V16, "garment_image")]:
                self.assertEqual(bodies[model]["model_name"], model)
                fields = bodies[model]["inputs"]
                self.assertTrue(fields["return_base64"])
                for key, data in [("model_image", person), (field, garment)]:
                    prefix, payload = fields[key].split(",")
                    self.assertEqual(prefix, "data:image/png;base64")
                    self.assertEqual(b64decode(payload, validate=True), data)
            (g,) = bodies[GOOGLE]["instances"]
            (product,) = g["productImages"]
            for record, data in [(g["personImage"], person), (product, garment)]:
                self.assertEqual(
                    b64decode(record["image"]["bytesBase64Encoded"], validate=True),
                    data,
                )
            self.assertNotIn("storageUri", bodies[GOOGLE]["parameters"])
        self.assertNotEqual(batches[0][1], batches[1][1])

    def test_exact_single_output_profiles(self):
        for _, _, b in plans():
            self.assertEqual(b[GOOGLE]["parameters"]["sampleCount"], 1)
            self.assertEqual(b[MAX]["inputs"]["num_images"], 1)
            self.assertEqual(b[MAX]["inputs"]["generation_mode"], "balanced")
            self.assertEqual(b[MAX]["inputs"]["resolution"], "1k")
            self.assertEqual(b[V16]["inputs"]["num_samples"], 1)
            self.assertEqual(b[V16]["inputs"]["category"], "tops")
            self.assertEqual(b[V16]["inputs"]["mode"], "balanced")

    def test_no_vendor_results_or_media_in_report(self):
        data = report()
        self.assertEqual(data["paid_calls"], 0)
        self.assertIsNone(data["winner"])
        self.assertEqual(data["planned_requests"], 6)
        self.assertEqual(
            data["projected_usd"], {MAX: "0.150", V16: "0.150", GOOGLE: "0.120"}
        )
        self.assertNotIn("iVBOR", json.dumps(data))
        for result in data["measured"].values():
            self.assertIsNone(result["p95_ms"])
            self.assertIsNone(result["cost_per_accepted_usd"])
            self.assertIsNone(result["accepted_rate"])
            self.assertEqual(result["missing"], 2)


class Scorecard(TestCase):
    def setUp(self):
        self.ids = ("a", "b")
        self.ok = Observation("a", "rendered", 100, 75000, True, True)
        self.timeout = Observation("b", "timeout", 10000, None, None, None)

    def test_lost_result_never_free_or_fast(self):
        r = summarize(self.ids, [self.ok, self.timeout])
        self.assertEqual(r["accepted_rate"], 0.5)
        self.assertEqual(r["p95_ms"], 10000)
        self.assertIsNone(r["cost_per_accepted_usd"])
        self.assertEqual(r["failures"], 1)

    def test_wrong_identity_or_garment_counted(self):
        r = summarize(
            self.ids,
            [
                replace(self.ok, identity=False),
                replace(self.ok, pair="b", detail=False),
            ],
        )
        self.assertEqual((r["identity_failures"], r["detail_failures"]), (1, 1))
        self.assertEqual(r["accepted_rate"], 0)
        self.assertIsNone(r["cost_per_accepted_usd"])

    def test_failed_cost_counts(self):
        r = summarize(
            self.ids, [self.ok, replace(self.timeout, charge_micro_usd=75000)]
        )
        self.assertEqual(r["cost_per_accepted_usd"], Decimal("0.15"))

    def test_incomplete_not_ranked(self):
        for rows in ([self.ok], [self.ok, replace(self.ok, pair="b", identity=None)]):
            self.assertIsNone(summarize(self.ids, rows)["accepted_rate"])

    def test_reject_duplicates_foreign_and_invalid_rows(self):
        for row in [
            self.ok,
            replace(self.ok, pair="z"),
            replace(self.timeout, detail=True),
            replace(self.timeout, ms=-1),
            replace(self.timeout, charge_micro_usd=True),
            replace(self.timeout, status="unknown"),
            replace(self.ok, pair="b", identity=1),
        ]:
            with self.assertRaises(ValueError):
                summarize(self.ids, [self.ok, row])
