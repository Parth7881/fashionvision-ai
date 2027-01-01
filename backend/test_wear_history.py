import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / ".deps"))
from wear_history import Row, article_control, compare, peers, previous, unique_pairs


class FeedbackTest(unittest.TestCase):
    def test_article_ignores_test_sizes_and_ties(self):
        first = Row(1, 3, "shirt", 0, "fit", year=2016)
        second = Row(2, 3, "shirt", 2, "fit", year=2016)
        target = Row(3, 3, "shirt", 2, "large", year=2018)
        self.assertEqual(article_control([first, target], [target]), [0])
        self.assertEqual(article_control([first, second, target], [target]), [None])
        self.assertEqual(article_control([target], [target]), [None])

    def test_only_exact_pairs(self):
        rows = [
            Row(1, 1, "tops", 0, result)
            for result in ("fit", "small", "large", "fit", "fit")
        ]
        scores = compare(rows, [0, 0, 0, None, 2])
        self.assertEqual(scores["paired"], 3)
        self.assertEqual(scores["fit_among_paired"], 1 / 3)
        self.assertEqual(scores["observed_fits_per_plan"], 1 / 5)
        self.assertEqual(scores["different_size"], 1)
        self.assertEqual(scores["no_advice"], 1)
        self.assertEqual(scores["too_large"], 1)
        self.assertEqual(scores["too_small"], 1)

    def test_peers_never_see_target_size_or_feedback(self):
        train = [Row(i, 4, "tops", 3, "fit", 35) for i in (1, 2)]
        for size, result in ((3, "fit"), (9, "large")):
            target = Row(5, 4, "tops", size, result, 35)
            self.assertEqual(peers([*train, target])[-1], 3)
            self.assertIsNone(peers([train[0], target])[-1])
        self.assertIsNone(peers([*train, Row(6, 4, "tops", 3, "fit", 35)])[-1])
        self.assertIsNone(peers([*train, Row(5, 4, "tops", 3, "fit")])[-1])
        self.assertIsNone(peers([*train, Row(5, 5, "tops", 3, "fit", 35)])[-1])

    def test_repeats_removed_and_ties_withheld(self):
        a = Row(1, 2, "top", 1, "fit", year=2016)
        b = Row(1, 3, "top", 2, "fit", year=2016)
        c = Row(1, 4, "top", 1, "large", year=2017)
        offer = Row(2, 4, "top", 1, "fit", year=2015)
        self.assertEqual(unique_pairs([a, a, b]), [b])
        self.assertEqual(previous([a, b, offer, c]), ([c], [None]))
        self.assertEqual(previous([a, offer, c]), ([c], [1]))
        self.assertEqual(previous([a, c]), ([c], [None]))
        self.assertEqual(previous([c, offer]), ([c], [None]))

    def test_different_category_and_unseen_data(self):
        r = Row(1, 3, "pants", 1, "fit", year=2018)
        other = Row(1, 2, "shirt", 1, "fit", year=2016)
        offer = Row(2, 3, "pants", 1, "fit", year=2016)
        self.assertEqual(previous([other, offer, r]), ([r], [None]))
        self.assertIsNone(compare([r], [None])["fit_among_paired"])
        with self.assertRaises(ValueError):
            compare([r], [])


if __name__ == "__main__":
    unittest.main()
