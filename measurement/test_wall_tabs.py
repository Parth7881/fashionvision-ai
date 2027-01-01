import unittest

import numpy as np

from measurement.station import Retry
from measurement.wall_tabs import (
    automatic_wall_spans,
    detect_wall_tabs,
    foot_wall_spans,
    midpoint_audit,
    tab_centre,
    vertical_centre,
    wall_spans,
)


def scene():
    image = np.full((1800, 170, 3), 190, np.uint8)
    windows = []
    for row in (202, 755, 1515):
        image[row - 4 : row + 5, 90:131] = (8, 140, 212)
        windows.append((78, row - 16, 146, row + 16))
    return image, [(70, y) for y in (100, 500, 900, 1300, 1700)], windows


class TapeScaleTest(unittest.TestCase):
    def setUp(self):
        self.image = np.full((2200, 1000, 3), 192, np.uint8)
        for y in (510, 910, 1710):
            self.image[y : y + 10, 490:534] = (5, 200, 160)
        self.dots(450)

    def dots(self, x):
        for i in range(6):
            y = 200 + round(i * 304.8)
            self.image[y - 5 : y + 6, x - 4 : x + 5] = (25, 20, 180)

    def test_independent_pitch_and_unequal_intervals(self):
        output = foot_wall_spans(self.image)
        for key, expected in (("upper_mm", 400), ("lower_mm", 800), ("full_mm", 1200)):
            self.assertAlmostEqual(output[key], expected, delta=2)
        self.assertFalse(output["sizing_enabled"])

    def test_missing_and_displaced_control_refused(self):
        self.image[495:516, 440:470] = 192
        with self.assertRaises(Retry):
            foot_wall_spans(self.image)
        self.image[520:531, 446:455] = (25, 20, 180)
        with self.assertRaises(Retry):
            foot_wall_spans(self.image)

    def test_two_scales_refused(self):
        self.dots(410)
        with self.assertRaises(Retry):
            foot_wall_spans(self.image)

    def test_extra_badge_in_slot_or_seventh_badge_refused(self):
        for row in (526, 2029):
            other = self.image.copy()
            other[row - 5 : row + 6, 446:455] = (25, 20, 180)
            with self.assertRaises(Retry):
                foot_wall_spans(other)

    def test_extra_metric_label_and_low_contrast(self):
        self.image[680:691, 446:455] = (25, 20, 180)
        self.assertAlmostEqual(foot_wall_spans(self.image)["full_mm"], 1200, delta=2)
        self.image[500:511, 446:455] = (110, 110, 141)
        with self.assertRaises(Retry):
            foot_wall_spans(self.image)

    def test_perspective_and_uneven_spacing(self):
        # Independent forward projection, including roll.
        image = np.full_like(self.image, 180)

        def project(mm):
            y = 240 + mm / (1 + 0.00004 * mm)
            return round(420 + 0.02 * y), round(y)

        for i in range(6):
            x, y = project(i * 304.8)
            image[y - 5 : y + 6, x - 4 : x + 5] = (25, 20, 180)
        for mm in (220, 820, 1320):
            x, y = project(mm)
            image[y : y + 10, x + 30 : x + 74] = (5, 200, 160)
        result = foot_wall_spans(image)
        for key, span in (("upper_mm", 600), ("lower_mm", 500), ("full_mm", 1100)):
            self.assertAlmostEqual(result[key], span, delta=2)

    def test_never_project_outside_controls(self):
        self.image[1710:1720, 490:534] = 192
        self.image[1800:1810, 490:534] = (5, 200, 160)
        with self.assertRaises(Retry):
            foot_wall_spans(self.image)


class AutomaticTabsTest(unittest.TestCase):
    def test_reflective_foil_with_unequal_gaps_and_distractor(self):
        image, ticks, _ = scene()
        image[1511:1520, 90:131] = (5, 205, 112)
        image[1511:1520, 93:130:4] = 235
        image[1080:1089, 5:46] = (5, 155, 220)
        result = automatic_wall_spans(image, ticks)
        self.assertEqual([y for x, y in result["upper_edges"]], [198, 751, 1511])
        self.assertEqual(result["full"]["length_mm"], 1313)
        self.assertEqual(result["upper"]["length_mm"], 553)
        self.assertEqual(result["lower"]["length_mm"], 760)

    def test_scaled_frame_and_variable_thickness(self):
        image, ticks, _ = scene()
        image[760:763, 90:131] = (8, 140, 212)
        large = image.repeat(3, axis=0).repeat(3, axis=1)
        points = detect_wall_tabs(large)
        self.assertEqual([y for x, y in points], [594, 2253, 4533])
        self.assertEqual(
            automatic_wall_spans(large, [(3 * x, 3 * y) for x, y in ticks])["full"][
                "length_mm"
            ],
            1313,
        )

    def test_refuse_missing_wrong_colour_clipped_or_fourth_strip(self):
        for colour in (190, (0, 210, 0), (240, 90, 30), 25):
            image, _, _ = scene()
            image[751:760, 90:131] = colour
            with self.assertRaises(Retry):
                detect_wall_tabs(image)
        image, _, _ = scene()
        with self.assertRaises(Retry):
            detect_wall_tabs(image[:, :128])
        image[1010:1019, 90:131] = (5, 155, 220)
        with self.assertRaises(Retry):
            detect_wall_tabs(image)

    def test_refuse_shadow_and_unstable_top(self):
        for value in (20, 148):
            image, _, _ = scene()
            image[194:198, 90:131] = value
            with self.assertRaises(Retry):
                detect_wall_tabs(image)

    def test_bad_scale_never_rescued_by_marker_geometry(self):
        image, ticks, _ = scene()
        ticks[3] = (70, 1325)
        with self.assertRaisesRegex(Retry, "check_mark"):
            automatic_wall_spans(image, ticks)

    def test_wrong_side_or_out_of_frame_scale(self):
        image, ticks, _ = scene()
        for offset in (150, 200):
            with self.assertRaises(Retry):
                automatic_wall_spans(image, [(offset, y) for x, y in ticks])
        with self.assertRaises(Retry):
            automatic_wall_spans(image, ticks[::-1])

    def test_strip_positions_can_move_without_manual_windows(self):
        image, ticks, _ = scene()
        shifted = np.pad(image, ((50, 3), (301, 7), (0, 0)), constant_values=190)
        result = automatic_wall_spans(shifted, [(x + 301, y + 50) for x, y in ticks])
        self.assertEqual(result["full"]["length_mm"], 1313)
        self.assertEqual(result["upper_edges"][0][1], 248)
        shifted[50:1850, 301:471] = 190
        with self.assertRaises(Retry):
            detect_wall_tabs(shifted)


class WallTabsTest(unittest.TestCase):
    def test_symmetric_halo_preserves_midpoint_only(self):
        image, ticks, boxes = scene()
        image[195:198, 90:131] = image[207:210, 90:131] = (165, 195, 208)
        with self.assertRaises(Retry):
            wall_spans(image, ticks, boxes, method="vertical")
        result = wall_spans(image, ticks, boxes, method="midpoint")
        self.assertEqual(result["full"]["length_mm"], 1313)
        image[207:210, 90:131] = 190
        with self.assertRaises(Retry):
            midpoint_audit(image[182:222, 80:140])

    def test_displaced_dark_band_rejected_even_if_centred(self):
        image, _, _ = scene()
        image[188:217, 90:131] = 35
        image[198:207, 90:131] = (8, 140, 212)
        with self.assertRaises(Retry):
            midpoint_audit(image[180:226, 78:146])

    def test_vertical_check_uses_contrast_not_saturated_width(self):
        image, ticks, boxes = scene()
        image[198:207, 90:119] = (50, 84, 160)
        with self.assertRaises(Retry):
            wall_spans(image, ticks, boxes)
        self.assertEqual(vertical_centre(image[182:222, 80:140]), (30, 20))
        result = wall_spans(image, ticks, boxes, method="vertical")
        self.assertEqual(result["full"]["length_mm"], 1313)

    def test_shadow_disagreement_and_extra_row_refused(self):
        for value in (10, 145):
            image, _, _ = scene()
            image[192:198, 90:131] = value
            with self.assertRaises(Retry):
                vertical_centre(image[180:222, 78:146])
        image, _, _ = scene()
        image[187:192, 90:131] = 20
        with self.assertRaises(Retry):
            vertical_centre(image[180:222, 78:146])

    def test_no_implicit_switch(self):
        with self.assertRaises(Retry):
            wall_spans(*scene(), method="auto")

    def test_clipped_or_multiple_targets(self):
        image, _, _ = scene()
        with self.assertRaises(Retry):
            tab_centre(image[185:222, 92:145])
        image[187:193, 90:124] = (10, 90, 180)
        with self.assertRaises(Retry):
            tab_centre(image[180:220, 78:146])

    def test_faint_extension_changes_centre(self):
        image, _, _ = scene()
        image[189:198, 90:131] = (80, 112, 150)
        with self.assertRaises(Retry):
            tab_centre(image[180:222, 78:146])

    def test_gray_blue_and_green_are_not_gold(self):
        for bgr in [(90, 90, 90), (250, 140, 190), (10, 230, 10)]:
            with self.assertRaises(Retry):
                tab_centre(np.full((24, 52, 3), bgr, np.uint8))

    def test_local_centres_to_full_frame(self):
        image, ticks, boxes = scene()
        image[200:202, 91:130] = 255
        image[193, 88] = (0, 200, 240)
        out = wall_spans(image, ticks, boxes)
        self.assertEqual(out["centres"], [(110, 202), (110, 755), (110, 1515)])
        self.assertEqual(out["full"]["length_mm"], 1313)
        self.assertEqual(out["upper"]["length_mm"], 553)
        self.assertEqual(out["lower"]["length_mm"], 760)

    def test_boxes_and_type_validated(self):
        image, ticks, boxes = scene()
        for bad in (None, image[:, :, 0], image.astype(float)):
            with self.assertRaises(Retry):
                wall_spans(bad, ticks, boxes)
        for bad in (
            None,
            boxes[:2],
            boxes[::-1],
            [boxes[0]] * 3,
            [(-1, 5, 88, 70), *boxes[1:]],
            [(1, 2, 3), *boxes[1:]],
            [(78, 186, 171, 218), *boxes[1:]],
        ):
            with self.assertRaises(Retry):
                wall_spans(image, ticks, bad)

    def test_bad_tape_check_not_refitted(self):
        image, ticks, boxes = scene()
        ticks[1] = (70, 515)
        with self.assertRaisesRegex(Retry, "check_mark"):
            wall_spans(image, ticks, boxes)
