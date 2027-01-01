"""Offline trial only. Synthetic examples, no connection or real wearer records."""

import sys
import unittest
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).parent / ".deps"))
from field_trial import freeze, run, score
from lab_chart import bands, compile_catalog
from replay_public import public_rows


def shirt(number=1, **edits):
    item = {
        "brand": "demo",
        "style_id": "f",
        "colour": "black",
        "size_market": "IN",
        "size_system": "alpha",
        "size_label": "A",
        "source_ref": "generated",
        "garment_type": "shirt",
        "dimension": "chest",
        "basis": "body",
        "landmark": "underarm",
        "source_unit": "cm",
        "source_value": "90-96",
        "min_cm": "90",
        "max_cm": "96",
        "variant_id": str(UUID(int=number)),
        "revision": 5,
        "quantity": 1,
    }
    return dict(item, **edits)


def sample(chest=930, waist=800, mode="marked"):
    return {"chest": chest, "waist": waist, "mode": mode}


class TrialTest(unittest.TestCase):
    def test_portable_chart_is_exact_and_removes_store_identifiers(self):
        rows = public_rows()
        package = compile_catalog(rows)
        self.assertEqual(compile_catalog(list(reversed(rows))), package)
        self.assertNotIn("https", package)
        self.assertNotIn(rows[0]["variant_id"], package)
        for i, style in enumerate(("IM33", "IM26")):
            encoded = package.split("~")[i].split("|")[-1].split(";")
            self.assertEqual(
                encoded,
                [
                    f"{label},{lo},{hi}"
                    for label, (lo, hi) in zip(
                        ("S", "M", "L", "XL", "XXL"), bands(style), strict=True
                    )
                ],
            )

    def test_other_chart_and_stock(self):
        out = compile_catalog([shirt(size_label="40"), self.trousers(quantity=0)])
        self.assertIn("40,9100,9500", out)
        self.assertTrue(out.endswith("~_"))
        self.assertNotIn("IM33", out)
        with self.assertRaises(ValueError):
            compile_catalog([shirt(quantity=0)])

    def test_portable_chart_rejects_incompatible_inputs(self):
        for rows in (
            [],
            public_rows()[:-1],
            [shirt(), shirt(2, size_label="B", quantity=0)],
            [shirt(brand="A|B")],
            [shirt(landmark="arm")],
            [shirt(basis="garment")],
            [shirt(size_label="M;L")],
            [shirt(min_cm="90.001", source_value="90.001-96")],
        ):
            with self.assertRaises(ValueError):
                compile_catalog(rows)

    def test_station_auto_replay_prior_rgb_with_assumed_scale(self):
        # Prior generated RGB result. 4 mm is a stress input, not a survey.
        # 724.3 - 14.05 = 710.25, below the 28 inch (711.2 mm) limit.
        trial = freeze(sample(922, 724.3, "auto"), public_rows(), scale_mm=4)
        self.assertNotIn("724.3", repr(trial))
        r = score(
            trial,
            (921.968, 724.317),
            0,
            (UUID(int=2), 1, "fits"),
            (UUID(int=10), 1, "too_large"),
        )
        self.assertEqual(r["errors_mm"], [0.032, -0.017])
        self.assertTrue(r["blind_check"]["within_budget"])
        self.assertEqual(r["blind_check"]["shirt"]["fits"], 1)
        self.assertEqual(r["blind_check"]["trousers"]["no_advice"], 1)
        # At 3 mm the lower edge of 711.25 clears both source columns.
        second = freeze(sample(922, 724.3, "auto"), public_rows(), scale_mm=3)
        result = score(second, None, None, None, (UUID(int=10), 1, "too_large"))
        self.assertEqual(result["blind_check"]["trousers"]["too_large"], 1)

    def test_auto_does_not_rescue_out_of_range_or_stock(self):
        rows = [shirt(quantity=0), self.trousers()]
        trial = freeze(sample(930, 820, "auto"), rows, scale_mm=4)
        blind = score(
            trial, None, None, (UUID(int=1), 5, "fits"), (UUID(int=2), 5, "fits")
        )["blind_check"]
        for garment in ("shirt", "trousers"):
            self.assertEqual(blind[garment]["no_advice"], 1)
            self.assertIsNone(blind[garment]["fit_among_paired"])

    def test_station_scale_and_rounding_at_budget(self):
        trial = freeze(sample(), scale_mm=4)
        # 4.95 + 1 reference + 4 station + .05 rounding = 10 mm.
        result = score(trial, (925.05, 795), 1)
        self.assertEqual(result["within_by_site"], {"chest": True, "waist": False})
        self.assertFalse(result["within_budget"])
        self.assertEqual(result["errors_mm"], [4.95, 5])
        self.assertIsNone(score(trial, (930, 800), None)["within_budget"])

    def test_blind_auto_station_never_issues_advice(self):
        rows = [shirt(), self.trousers()]
        trial = freeze(sample(mode="auto"), rows, scale_mm=4)
        rows[0]["revision"] = 6
        self.assertIsNone(trial.choice)
        self.assertIsNone(trial.trousers)
        r = score(
            trial,
            (930, 801),
            1,
            (UUID(int=1), 5, "too_small"),
            (UUID(int=2), 6, "fits"),
        )
        self.assertIsNone(r["within_budget"])
        self.assertTrue(r["blind_check"]["within_budget"])
        self.assertEqual(r["blind_check"]["shirt"]["too_small"], 1)
        self.assertEqual(r["blind_check"]["trousers"]["different_item"], 1)
        self.assertEqual(r["wear"]["no_advice"], 1)
        self.assertIsNone(score(freeze(sample(mode="auto")), None, None)["blind_check"])

    def test_auto_console_does_not_show_size_or_variant(self):
        answers = iter(["Station-Auto 920 821 4", "", str(UUID(int=2)) + " 1 fits", ""])
        shown = []
        r = run(public_rows(), lambda _: next(answers), shown.append)
        self.assertEqual(r["blind_check"]["shirt"]["fits"], 1)
        self.assertIsNone(r["blind_check"]["within_budget"])
        self.assertEqual(r["blind_check"]["trousers"]["missing"], 1)
        self.assertNotIn(str(UUID(int=2)), str(shown))
        self.assertNotIn("shirt M", str(shown))

    def test_station_interval_can_withhold_either_item(self):
        rows = public_rows()
        self.assertIsNotNone(freeze(sample(929, 821.7), rows).choice)
        f = freeze(sample(929, 821.7), rows, scale_mm=4)
        self.assertIsNone(f.choice)
        self.assertEqual(f.trousers.size_label, "M")
        f = freeze(sample(920, 827), rows, scale_mm=4)
        self.assertEqual(f.choice.size_label, "M")
        self.assertIsNone(f.trousers)
        self.assertIsNone(freeze(sample(mode="auto"), rows, scale_mm=4).choice)

    def test_station_coverage_includes_display_rounding(self):
        for invalid in (True, -1, 0, 11, 0.1, float("nan")):
            with self.assertRaises(ValueError):
                freeze(sample(), public_rows(), scale_mm=invalid)
        for chest, permitted in (
            (914, False),
            (914.1, True),
            (925.7, True),
            (925.8, False),
        ):
            trial = freeze(sample(chest, 821), public_rows(), scale_mm=4)
            self.assertEqual(trial.choice is not None, permitted)

    def test_station_console_locks_before_reference(self):
        answers = iter(["Station-Marked 929 821.7 4", "", ""])
        messages = []
        result = run(public_rows(), lambda _: next(answers), messages.append)
        self.assertIn("shirt no size", messages[0])
        self.assertIn("trousers M", messages[0])
        self.assertIsNone(result["within_budget"])
        for bad in ("station-marked 929 821.7", "station-auto 929 821 0"):
            with self.assertRaises(ValueError):
                run([], lambda _, value=bad: value, messages.append)

    def test_lab_bands_match_full_backend_at_edges_and_gaps(self):
        for style, field, offset in (("IM33", "choice", 0), ("IM26", "trousers", 1)):
            chart = bands(style)
            samples = {6000, 15000}
            for low, high in chart:
                samples.update([low - 1, low, (low + high) // 2, high, high + 1])
            rows = public_rows()
            for point in sorted(samples):
                coords = [918.7, 821.7]
                coords[offset] = point / 10
                item = getattr(freeze(sample(*coords), rows), field)
                expected = [
                    label
                    for label, (lo, hi) in zip(
                        ("S", "M", "L", "XL", "XXL"), chart, strict=True
                    )
                    if lo <= point <= hi
                ]
                self.assertEqual([item.size_label] if item else [], expected)

    def test_synthetic_vivo_sections_public_charts(self):
        rows = public_rows()
        f = freeze(sample(918.7, 821.7), rows)
        self.assertEqual((f.choice.size_label, f.trousers.size_label), ("M", "M"))
        result = score(f, None, None)
        for key in ("wear", "trouser_wear"):
            self.assertEqual(result[key]["missing"], 1)
            self.assertIsNone(result[key]["fit_among_paired"])
        # 93.5 cm and 83.5 cm fit their metric ranges including the
        # margin. The inch columns do not cover the full interval.
        g = freeze(sample(935, 835), rows)
        self.assertIsNone(g.choice)
        self.assertIsNone(g.trousers)
        self.assertIsNone(freeze(sample(918.7, 821.7, "auto"), rows).choice)

    def test_unit_columns_require_same_variants_and_stock(self):
        for key, value in [
            ("quantity", 0),
            ("revision", 2),
            ("size_label", "other"),
            ("variant_id", str(UUID(int=99))),
            ("source_ref", "different"),
        ]:
            rows = public_rows()
            rows[-1][key] = value
            with self.assertRaises(ValueError):
                freeze(sample(918.7, 821.7), rows)
        with self.assertRaises(ValueError):
            freeze(sample(), public_rows()[:-1])

    def trousers(self, **edits):
        return dict(
            shirt(
                2,
                garment_type="trousers",
                dimension="waist",
                landmark="waistline",
                style_id="p",
                size_label="B",
                source_value="77-83",
                min_cm="77",
                max_cm="83",
            ),
            **edits,
        )

    def test_both_items_locked_and_scored_separately(self):
        rows = [self.trousers(), shirt()]
        f = freeze(sample(), rows)
        rows[0]["revision"] = 7
        self.assertEqual(f.choice.size_label, "A")
        self.assertEqual(f.trousers.size_label, "B")
        self.assertEqual(f.trousers.revision, 5)
        actual = score(
            f, (923, 811), 2, (UUID(int=1), 5, "fits"), (UUID(int=2), 5, "too_small")
        )
        self.assertEqual(actual["within_by_site"], {"chest": True, "waist": False})
        self.assertEqual(actual["wear"]["fits"], 1)
        self.assertEqual(actual["trouser_wear"]["too_small"], 1)
        self.assertEqual(
            score(f, None, None, None, (UUID(int=1), 5, "fits"))["trouser_wear"][
                "different_item"
            ],
            1,
        )

    def test_trousers_independent_refusals(self):
        for item in [
            self.trousers(quantity=0),
            self.trousers(min_cm="80", source_value="80-83"),
        ]:
            f = freeze(sample(), [shirt(), item])
            self.assertIsNotNone(f.choice)
            self.assertIsNone(f.trousers)
        self.assertIsNone(freeze(sample(mode="auto"), [self.trousers()]).trousers)
        self.assertIsNone(freeze(sample(), [self.trousers()]).choice)
        for item in [
            self.trousers(landmark="hip"),
            self.trousers(variant_id=str(UUID(int=1))),
            self.trousers(garment_type="hoodie"),
            self.trousers(basis="garment"),
        ]:
            with self.assertRaises(ValueError):
                freeze(sample(), [shirt(), item])

    def test_both_locked_before_reference_and_wear(self):
        log = []
        entries = iter(
            [
                "marked 930 800",
                "930 800",
                "1",
                f"{UUID(int=1)} 5 fits",
                f"{UUID(int=2)} 5 fits",
            ]
        )
        result = run(
            [shirt(), self.trousers()],
            lambda _: (log.append("read"), next(entries))[1],
            log.append,
        )
        self.assertIn("shirt", log[1])
        self.assertIn("trousers", log[1])
        self.assertEqual(result["trouser_wear"]["fits"], 1)

    def test_freeze_before_outcome(self):
        a = shirt()
        frozen = freeze(sample(), [a])
        a["revision"] = 6
        self.assertEqual(frozen.variant[1], 5)
        r = score(frozen, (924, 810), 2, (UUID(int=1), 5, "fits"))
        self.assertEqual(r["errors_mm"], [6, -10])
        self.assertIs(r["within_budget"], False)
        self.assertEqual(r["wear"]["fits"], 1)
        self.assertEqual(r["wear"]["fit_among_paired"], 1)

    def test_boundary(self):
        self.assertTrue(score(freeze(sample()), (922, 808), 2)["within_budget"])
        self.assertIsNone(score(freeze(sample()), (930, 800), None)["within_budget"])
        self.assertIsNone(score(freeze(None), None, None)["within_budget"])
        self.assertIsNone(
            score(freeze(sample(mode="auto")), (930, 800), 1)["within_budget"]
        )

    def test_held_out(self):
        self.assertIsNone(freeze(sample(mode="auto"), [shirt()]).variant)
        self.assertIsNone(freeze(sample(), [shirt(quantity=0)]).variant)
        self.assertIsNone(freeze(sample(chest=905), [shirt()]).variant)
        self.assertIsNone(freeze(sample(), [shirt(), shirt(2, size_label="B")]).variant)
        self.assertIsNone(freeze(None, [shirt()]).variant)

    def test_bad_chart(self):
        for edits in (
            {"basis": "garment"},
            {"landmark": "fullest"},
            {"revision": True},
            {"source_value": "90-98"},
            {"quantity": -1},
        ):
            with self.assertRaises(ValueError):
                freeze(sample(), [shirt(**edits)])
        with self.assertRaises(ValueError):
            freeze(sample(), [shirt(), shirt(2, size_label="B", size_market="GB")])

    def test_no_credit(self):
        f = freeze(sample(), [shirt()])
        self.assertEqual(score(f, None, None)["wear"]["missing"], 1)
        for variant, rev in [(2, 5), (1, 6)]:
            wear = score(f, None, None, (UUID(int=variant), rev, "fits"))["wear"]
            self.assertEqual(wear["different_item"], 1)
            self.assertIsNone(wear["fit_among_paired"])
        self.assertEqual(
            score(f, None, None, (UUID(int=1), 5, "too_small"))["wear"]["too_small"], 1
        )

    def test_refusals(self):
        for bad in [
            sample(True),
            sample(0),
            sample(float("nan")),
            sample(mode="manual"),
            dict(sample(), label="A"),
        ]:
            with self.assertRaises(ValueError):
                freeze(bad)
        for bad in (-1, True, float("inf")):
            with self.assertRaises(ValueError):
                score(freeze(sample()), (930, 800), bad)
        self.assertEqual(score(freeze(None), None, None)["wear"]["no_advice"], 1)

    def test_no_reference_before_lock(self):
        order = []
        answers = iter(["marked 930 800", "924 801", "2", str(UUID(int=1)) + " 5 fits"])
        result = run(
            [shirt()],
            lambda question: (order.append("read"), next(answers))[1],
            order.append,
        )
        self.assertEqual(result["wear"]["fits"], 1)
        self.assertIn("Locked", order[1])
        self.assertNotIn("930", order[1])
        self.assertEqual(order.count("read"), 4)


if __name__ == "__main__":
    unittest.main()
