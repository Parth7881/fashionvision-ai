"""Independent rule examples and an exhaustive small-catalogue oracle."""

import sys
import unittest
from collections import Counter
from decimal import Decimal
from itertools import product
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
from fashion_api.contracts import Analysis
from fashion_api.outfit_ranking import Signals, compare
from ranking_replay import MANUAL, SHOP, evaluate, fitting, garment, ref, signals


def replay(rows, kind="shirt", **options):
    return compare(rows, fitting(kind), MANUAL, signals(**options))


def ids(results):
    return [tuple(key[0].int for key in x.ids) for x in results]


class Rules(unittest.TestCase):
    def setUp(self):
        self.rows = [
            garment(1),
            garment(2, colour="teal"),
            garment(3, "trousers"),
            garment(4, "trousers", colour="sand"),
        ]

    def test_fixed_examples(self):
        result = evaluate()
        self.assertEqual(len(result["cases"]), 12)
        for case in result["cases"]:
            expected = [case["target"]] if case["target"] else []
            self.assertEqual(case["challenger"][:1], expected, case["case"])
        for counts in result["totals"].values():
            self.assertEqual(
                (counts["sold_pieces"], counts["unsupported_sizes"]), (0, 0)
            )
            self.assertEqual(counts["correct_empty"], 2)
        self.assertEqual(result["totals"]["baseline"]["rule_top1"], 4)
        self.assertEqual(result["totals"]["baseline"]["denied_pairings"], 2)
        self.assertEqual(result["totals"]["challenger"]["denied_pairings"], 0)

    def test_preference_cannot_force_a_failed_fit(self):
        self.rows[1].update(
            min_cm=Decimal(101), max_cm=Decimal(106), source_value="101-106"
        )
        result = replay(self.rows, preferred=[2], approved=[(2, 4)])
        self.assertEqual(ids(result.challenger), [(1, 3)])

    def test_no_chart_does_not_confirm_a_size(self):
        self.rows[1].update(min_cm=None, max_cm=None, review_id=None)
        result = replay(self.rows, preferred=[2], approved=[(2, 4)])
        self.assertEqual(ids(result.challenger), [(1, 3), (2, 4)])
        p = result.challenger[1].pieces[0]
        self.assertEqual(
            (p.basis, p.reason, p.recommended_size),
            ("fit_unconfirmed", "body_range_missing", None),
        )

    def test_companion_fit_before_preference(self):
        self.rows[3].update(review_id=None, min_cm=None, max_cm=None)
        self.assertEqual(
            ids(replay(self.rows, preferred=[4], approved=[(1, 4)]).challenger),
            [(1, 3), (2, 3)],
        )

    def test_same_style_ambiguous(self):
        self.rows[1].update(style_id="1", colour="navy", size_label="L")
        trial = replay(self.rows)
        self.assertEqual(len(trial.challenger), 1)
        self.assertIsNone(trial.challenger[0].pieces[0].recommended_size)
        self.assertEqual(trial.challenger[0].pieces[0].reason, "ambiguous_range")

    def test_wrong_label_and_no_set(self):
        data = Analysis.model_validate(
            {
                "revision": 1,
                "observations": [
                    {
                        "dimension": "waist",
                        "source": "label",
                        "size_label": "33",
                        "size_system": "waist-us",
                    }
                ],
            }
        )
        self.assertFalse(
            compare(
                self.rows, fitting("full_set"), data, signals(preferred=[3])
            ).challenger
        )
        top = compare(self.rows, fitting("shirt"), data, signals()).challenger[0]
        self.assertEqual(len(top.pieces), 1)
        self.assertIsNone(top.pieces[0].recommended_size)

    def test_replay_and_opt_in(self):
        trial = replay(self.rows)
        self.assertEqual(trial, replay(reversed(self.rows), colours=["teal"]))
        updated = replay(self.rows, colours=["teal"], consent=True)
        self.assertEqual(trial.snapshot, updated.snapshot)
        self.assertNotEqual(trial.policy, updated.policy)
        self.assertNotEqual(trial.challenger, updated.challenger)
        self.rows[1]["quantity"] = 7
        other = replay(self.rows)
        self.assertNotEqual(trial.snapshot, other.snapshot)
        self.assertEqual(trial.challenger, other.challenger)
        self.assertEqual(dict(other.counts)["stocked_units"], 10)

    def test_stale_edition_preferences_are_neutral(self):
        self.rows[1]["revision"] = 2
        result = replay(self.rows, preferred=[2], approved=[(2, 4)], excluded=[(2, 3)])
        self.assertEqual(ids(result.challenger), [(1, 3), (2, 4)])
        self.assertEqual(result.challenger[1].ids[0][1], 2)

    def test_top_ten_after_scoring_and_no_padding(self):
        rows = [garment(n) for n in range(1, 17)]
        trial = replay(rows, preferred=[16])
        self.assertEqual(ids(trial.challenger), [(16,)] + [(i,) for i in range(1, 10)])
        self.assertEqual(ids(trial.baseline), [(i,) for i in range(1, 11)])
        self.assertFalse(replay([]).challenger)

    def test_no_unapproved_substitution(self):
        rows = self.rows + [
            garment(9, "blazer", review_id=None, min_cm=None, max_cm=None)
        ]
        result = replay(rows, "blazer", preferred=[1, 4])
        self.assertEqual(ids(result.challenger), [(9,)])
        self.assertIsNone(result.challenger[0].pieces[0].recommended_size)

    def test_snapshot_isolation(self):
        for patch in (
            {"quantity": -1},
            {"quantity": True},
            {"published_at": None},
            {"retired_at": "old"},
            {"stock_revision": 2},
            {"store_id": UUID(int=1)},
            {"category": "casual"},
            {"collection": "women"},
            {"review_id": None},
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                replay([self.rows[0], self.rows[1] | patch])
        with self.assertRaises(ValueError):
            replay(self.rows + self.rows)
        with self.assertRaises(ValueError):
            compare(self.rows, fitting("shirt") | {"revision": 2}, MANUAL, signals())

    def test_invalid_signals(self):
        with self.assertRaises(ValueError):
            signals(approved=[(1, 4)], excluded=[(1, 4)])
        with self.assertRaises(ValueError):
            Signals(SHOP, colour_opt_in=1)
        with self.assertRaises(TypeError):
            Signals(SHOP, preferred={ref(2)})
        with self.assertRaises(ValueError):
            Signals(SHOP, preferred=frozenset({(UUID(int=1), True)}))

    def test_equal_choices_rotate_but_approval_wins(self):
        self.assertEqual(ids(replay(self.rows).challenger), [(1, 3), (2, 4)])
        self.assertEqual(
            ids(replay(self.rows, approved=[(1, 3), (2, 3)]).challenger),
            [(1, 3), (2, 3)],
        )

    def test_exhaustive_against_cartesian_oracle(self):
        # Explicitly build every possible pair. The ranker uses sparse edges.
        edges = list(product((1, 2), (3, 4)))
        for values in product((-1, 0, 1), repeat=4):
            rule = dict(zip(edges, values, strict=True))
            positive = [k for k, v in rule.items() if v == 1]
            denied = [k for k, v in rule.items() if v == -1]
            for request in ("shirt", "trousers", "full_set"):
                for prefs in ((), (2, 3)):
                    primary, other = (
                        ((3, 4), (1, 2)) if request == "trousers" else ((1, 2), (3, 4))
                    )
                    winners = []
                    for a in primary:
                        candidate = []
                        for b in other:
                            verdict = rule[tuple(sorted((a, b)))]
                            if verdict < 0:
                                continue
                            score = (
                                1,
                                1,
                                int(a in prefs) + int(b in prefs),
                                verdict,
                                int(4 in (a, b)),
                            )
                            candidate.append((score, b))
                        if not candidate and request != "full_set":
                            candidate = [
                                ((1, 0, int(a in prefs), 0, int(a == 4)), None)
                            ]
                        if candidate:
                            high = max(score for score, _ in candidate)
                            winners.append(
                                (
                                    high,
                                    a,
                                    [b for score, b in candidate if score == high],
                                )
                            )
                    uses = Counter()
                    expected = []
                    for score, a, partners in sorted(
                        winners, key=lambda w: w[0], reverse=True
                    ):
                        b = min(partners, key=lambda t: (uses[t], t))
                        uses[b] += 1
                        expected.append(((a, b) if b else (a,), score))
                    actual = replay(
                        self.rows,
                        request,
                        preferred=prefs,
                        approved=positive,
                        excluded=denied,
                        colours=["sand"],
                        consent=True,
                    ).challenger
                    self.assertEqual(
                        list(zip(ids(actual), [x.score for x in actual], strict=True)),
                        expected,
                        (request, prefs, rule),
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
