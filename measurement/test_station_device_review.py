import json
import unittest

from measurement.station_audit import fixture
from measurement.station_device_review import evaluate


class DeviceReviewTest(unittest.TestCase):
    def setUp(self):
        rows = fixture()["observations"]
        self.data = [
            f"INSTRUMENTATION_RESULT: fixture_{rotation}_{key}={json.dumps(value)}"
            for rotation in (90, 270)
            for key, value in rows.items()
        ] + ["INSTRUMENTATION_CODE: -1"]

    def test_complete_pair(self):
        self.assertEqual([r for r, _ in evaluate(self.data)], [90, 270])

    def test_rejects_horizontal_resampling_in_one_rotation(self):
        # The Android generator puts x at -100 and +100 mm. Preserve every y.
        lines = []
        for line in self.data:
            if "fixture_270_" in line:
                prefix, raw = line.split("=", 1)
                points = json.loads(raw)
                for tag in ("21", "22"):
                    points[tag][0] += 9
                line = prefix + "=" + json.dumps(points)
            lines.append(line)
        with self.assertRaises(ValueError):
            list(evaluate(lines))

    def test_cannot_mix_results_or_overwrite_a_marker(self):
        for lines in (
            self.data + ["INSTRUMENTATION_CODE: 0"],
            self.data[-1:] + self.data[:-1],
            [self.data[0].replace("={", '={"10":[0,0],')] + self.data[1:],
        ):
            with self.assertRaises(ValueError):
                list(evaluate(lines))

    def test_missing_refused_duplicate_and_failed_instrumentation(self):
        for lines in (
            self.data[1:],
            self.data[:-1],
            self.data[:1] + self.data,
            [self.data[0].split("=")[0] + "=null"] + self.data[1:],
        ):
            with self.assertRaises(ValueError):
                list(evaluate(lines))
