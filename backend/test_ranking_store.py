"""Synthetic stores only. Verify the offline baseline against the actual device API."""

import secrets
import sys
import unittest
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
import test_api
from fashion_api import fittings, manual
from fashion_api.camera import CameraAnalysis
from fashion_api.contracts import Analysis
from fashion_api.main import create_app
from fashion_api.outfit_ranking import Signals, compare
from fastapi.security import HTTPAuthorizationCredentials

STATION = "2000,2000,1,1,500"
CAMERA = CameraAnalysis(
    revision=1,
    station=STATION,
    source="two_view_v1",
    front=[[3600, 3000]] * 2,
    side=[[2600, 2150]] * 2,
)
MANUAL = Analysis.model_validate(test_api.ANALYSE)


class Store(test_api.ApiChecks):
    def setUp(self):
        super().setUp()
        self.receive("shirt-a", self.shirt)
        self.receive("pants-a", self.pant)
        self.app = create_app(self.db, secrets.token_bytes(32), camera_station=STATION)
        self.auth = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=self.tokens["a0"]
        )

    def start(self, kind):
        self.fid = UUID(
            self.phone_v2("/fittings", dict(test_api.SELECT, requested_type=kind))[
                "fitting_id"
            ]
        )
        self.base = f"/fittings/{self.fid}"

    def replay(self, data, signals=None):
        with manual.device(self.db, self.auth) as c:
            fitting = fittings.current(c, self.fid, 1)
            rows = fittings.catalogue_rows(c, fitting)
            self.assertTrue(all(row["store_id"] == self.shop for row in rows))
            return compare(
                rows,
                fitting,
                data,
                signals or Signals(self.shop),
                camera_station=STATION,
            )

    def published(self, data):
        endpoint = (
            "/camera-recommendations"
            if isinstance(data, CameraAnalysis)
            else "/recommendations"
        )
        self.phone_v2(self.base + endpoint, data.model_dump(mode="json"))
        self.phone_v2(
            self.base + "/display-choice",
            {"revision": 1, "display_version": 0, "show_on_device": True},
        )
        items = self.phone_v2(self.base + "/shortlist?revision=1&display_version=1")[
            "looks"
        ]
        return [
            [
                (
                    UUID(i["variant_id"]),
                    i["revision"],
                    i["role"],
                    i["fit_status"],
                    i["recommended_size"],
                )
                for i in look["items"]
            ]
            for look in items
        ]

    def parity(self, data):
        trial = self.replay(data)
        self.assertTrue(trial.baseline)
        self.assertEqual(
            self.published(data),
            [
                [(*p.edition, p.role, p.basis, p.recommended_size) for p in r.pieces]
                for r in trial.baseline
            ],
        )
        return trial

    def test_ranking_production_order_unchanged(self):
        self.adjacent_shirt(brand="Second", low=92, high=99)
        self.start("shirt")
        snapshot = self.replay(MANUAL)
        self.assertEqual(len(snapshot.baseline), 2)
        last = snapshot.baseline[-1].ids[0]
        reorder = self.replay(MANUAL, Signals(self.shop, preferred=frozenset({last})))
        self.assertEqual(reorder.challenger[0].ids[0], last)
        self.assertEqual(self.parity(MANUAL).baseline, reorder.baseline)
        with self.assertRaises(ValueError):
            self.replay(MANUAL, Signals(self.other))

    def test_ranking_last_unit(self):
        self.start("shirt")
        signals = Signals(
            self.shop,
            preferred=frozenset({(UUID(self.pant), 1), (UUID(self.foreign), 1)}),
        )
        first = self.replay(MANUAL, signals)
        self.assertEqual(len(first.challenger[0].pieces), 2)
        self.call("acash", "/sales", {"piece_tags": ["pants-a"]})
        second = self.replay(MANUAL, signals)
        self.assertNotEqual(first.snapshot, second.snapshot)
        self.assertEqual(second.challenger[0].ids, ((UUID(self.shirt), 1),))
        self.assertEqual(self.parity(MANUAL).baseline, second.baseline)
        self.call("acash", "/sales", {"piece_tags": ["shirt-a"]})
        self.assertEqual(self.replay(MANUAL, signals).challenger, ())

    def test_ranking_reverse_label(self):
        self.start("trousers")
        result = self.parity(MANUAL)
        self.assertEqual(
            [p.basis for p in result.challenger[0].pieces],
            ["label_match", "chart_match"],
        )

    def test_ranking_camera_set(self):
        self.start("full_set")
        result = self.parity(CAMERA)
        self.assertEqual(
            [(p.role, p.basis) for p in result.challenger[0].pieces],
            [("set", "chart_match")] * 2,
        )
        self.call("acash", "/sales", {"piece_tags": ["pants-a"]})
        self.assertFalse(self.replay(CAMERA).challenger)

    def test_ranking_incomplete_chart(self):
        self.adjacent_shirt(chart=False)
        self.start("shirt")
        self.assertFalse(self.replay(CAMERA).challenger)
        result = self.parity(MANUAL)
        self.assertIsNone(result.challenger[0].pieces[0].recommended_size)
        self.assertEqual(result.challenger[0].pieces[0].basis, "fit_unconfirmed")


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(
        Store(n) for n in vars(Store) if n.startswith("test_ranking_")
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
