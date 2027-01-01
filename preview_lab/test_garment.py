from base64 import b64decode
from dataclasses import replace
from hashlib import sha256
from unittest import TestCase

import numpy as np
from comparison import GOOGLE, MAX, V16
from garment import admit, decode, flat_screen
from image_trial import ASSET, ROOT, build, inspect_pair


class Gate(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "shirt.png").read_bytes()
        cls.key = ASSET.key

    def test_exact_image(self):
        self.assertEqual(admit(self.key, ASSET, self.raw), "eligible")
        self.assertEqual(sha256(self.raw).hexdigest(), ASSET.digest)

    def test_wrong_branch_product_or_revision(self):
        for field in ("store", "item", "variant", "revision"):
            key = replace(self.key, **{field: "different"})
            self.assertEqual(admit(key, ASSET, self.raw), "selection_mismatch")

    def test_unapproved_metadata(self):
        for field in ("listed", "stock", "rights", "reviewed", "unobstructed"):
            for value in (False, None, "true", 1):
                self.assertEqual(
                    admit(self.key, replace(ASSET, **{field: value}), self.raw),
                    "not_approved",
                )

    def test_category_and_view(self):
        for change in ({"category": "trousers"}, {"view": "on-model"}):
            self.assertEqual(
                admit(self.key, replace(ASSET, **change), self.raw), "unsupported"
            )

    def test_same_colour_wrong_print(self):
        alt = (ROOT / "plain.png").read_bytes()
        self.assertEqual(flat_screen(decode(alt)), "plausible")
        self.assertEqual(admit(self.key, ASSET, alt), "asset_mismatch")
        self.assertIsNone(
            inspect_pair(alt, (ROOT / "worn.png").read_bytes())["reference_motif"]
        )

    def test_folded_even_with_matching_record(self):
        alt = (ROOT / "folded.png").read_bytes()
        self.assertEqual(
            admit(self.key, replace(ASSET, digest=sha256(alt).hexdigest()), alt),
            "sleeves_unclear",
        )

    def test_bad_data(self):
        for data in (b"", self.raw[:64], self.raw[:-12000], b"x" * 7000001):
            self.assertEqual(
                admit(self.key, replace(ASSET, digest=sha256(data).hexdigest()), data),
                "invalid_media",
            )

    def test_obstruction_and_clipping(self):
        image = decode(self.raw)
        self.assertNotEqual(flat_screen(image[:, 150:-150]), "plausible")
        # Synthetic mask representing a missing area in the lower torso.
        block = np.full_like(image, 255)
        block[200:1100, 350:900] = 45
        block[300:600, 200:1050] = 45
        block[700:950, 450:750] = 255
        self.assertNotEqual(flat_screen(block), "plausible")

    def test_reject_person_as_catalogue(self):
        for filename in ("person.png", "worn.png"):
            self.assertNotEqual(
                flat_screen(decode((ROOT / filename).read_bytes())), "plausible"
            )

    def test_no_dispatch_when_wrong_roles(self):
        person = (ROOT / "person.png").read_bytes()
        self.assertFalse(build(self.raw, person))
        self.assertFalse(build(person, person))
        self.assertFalse(build(self.raw, self.raw))

    def test_real_png_to_three_local_contracts(self):
        person = (ROOT / "person.png").read_bytes()
        bodies = build(person, self.raw)
        for name, field in [(V16, "garment_image"), (MAX, "product_image")]:
            inputs = bodies[name]["inputs"]
            self.assertEqual(b64decode(inputs[field].split(",")[1]), self.raw)
            self.assertEqual(b64decode(inputs["model_image"].split(",")[1]), person)
        g = bodies[GOOGLE]["instances"][0]
        self.assertEqual(
            b64decode(g["productImages"][0]["image"]["bytesBase64Encoded"]), self.raw
        )

    def test_motif_diagnostic(self):
        result = inspect_pair(self.raw, (ROOT / "worn.png").read_bytes())
        self.assertEqual(result["reference_motif"]["white_lines"], 2)
        self.assertEqual(result["preview_motif"]["white_lines"], 2)
        self.assertTrue(730 < result["reference_motif"]["fabric_band_px"] < 790)
        self.assertTrue(380 < result["preview_motif"]["fabric_band_px"] < 460)
        self.assertEqual(result["quality_verdict"], "unmeasured")
        self.assertIsNotNone(result["fabric_delta_e00"])
        self.assertIsNone(
            inspect_pair(self.raw, (ROOT / "person.png").read_bytes())["preview_motif"]
        )
