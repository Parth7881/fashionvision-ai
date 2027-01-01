"""Offset matrix regression for the existing G3 Windows local replay.

Experimental measurement only. Synthetic MJPG frames, real marker decoding,
mocked pose stage. No capture, no device, no customer image. `depth_verified`
is never True and no case reports both an unsurveyed apparent height and a
surveyed standing-line height.

Discovered normally as a test module. Run as
``python -m measurement.test_offset_matrix`` it runs the same cases and prints
one JSON evidence object on stdout (runner output stays on stderr).
"""

import json
import sys
import unittest

# MODULE import: importing RunTest by name would re-run that whole TestCase.
from measurement import test_run as run_module

NOMINAL_CM = 170.0  # standing height encoded by projected_sample
LENS_CM = 74.0
TAPE_CM = 204.0  # camera -> tape plane, the surveyed reference
HORIZON_Y = 232.0
FLOOR_RISE_PX = 148.0
PX_CM_TAPE = FLOOR_RISE_PX / LENS_CM  # 2.0 px/cm, exactly at MIN_PX_CM
FLOOR_Y_TAPE = HORIZON_Y + FLOOR_RISE_PX  # 380.0
GAPS = (0, 5, 10)
STATION = ["--patterned-floor", "--station-window", "180", "540"]
WRONG_SURVEY = ["--survey-cm", "74", "204", "204"]
VETO_TOKENS = frozenset(
    ["red_floor_extension", "red_floor_uncertain", "red_floor_shadow_possible"]
)
EVIDENCE = []

ABSTENTIONS = [
    "gap 0: the wrong 204 survey equals the correct survey, so it is identity projection only.",
    "biased truncated-mask control: neither a number nor a refusal proves correlated bias is detected.",
    "station_blocked reason strings are recorded, not asserted.",
    "only listed VETO_TOKENS count as a veto; an unlisted name reads as no veto.",
    "red_floor reason is matched by prefix only; a 10 cm step sits near the residual boundary.",
    "no real capture, device, or customer image was used or available.",
]


def floor_y(gap):
    """Floor row at the standing line, analysis-space pixels."""
    return HORIZON_Y + FLOOR_RISE_PX * TAPE_CM / (TAPE_CM - gap)


def residual_cm(gap):
    """Floor residual the tape-plane check sees for an uncorrected step."""
    return (floor_y(gap) - FLOOR_Y_TAPE) / PX_CM_TAPE


def survey_args(gap):
    """Operator distances that correctly describe a gap cm forward step."""
    return ["--survey-cm", "74", "204", f"{round(TAPE_CM - gap)}"]


def vetoed(lines):
    """True if any emitted event or reason is exactly a listed veto token."""
    return any(
        line.get(key) in VETO_TOKENS for line in lines for key in ("event", "reason")
    )


def first_red(lines):
    """First red_* event, as its reason if it carries one, else its name."""
    for line in lines:
        event = line.get("event")
        if isinstance(event, str) and event.startswith("red_"):
            return line.get("reason") or event
    return None


class OffsetMatrixTest(unittest.TestCase):
    """Forward-offset matrix: unsurveyed, correctly surveyed, wrongly surveyed."""

    def _replay_fixture(self, *args, **kwargs):
        """Matrix rows are diagnostic by default; the product default stays hidden."""
        kwargs.setdefault("diagnostics", True)
        return run_module.RunTest._replay_fixture(self, *args, **kwargs)

    def _record(self, case, lines, gap, survey, evidence_class, **fields):
        """Enforce matrix-wide invariants and store one evidence row."""
        summary = lines[-1]
        self.assertIs(summary.get("depth_verified"), False)
        self.assertIs(summary.get("sizing_enabled"), False)
        apparent = summary.get("apparent_height_cm")
        standing = summary.get("standing_line_apparent_cm")
        self.assertFalse(apparent is not None and standing is not None)
        self.assertIsNone(summary.get("usable_height_cm"))
        self.assertTrue(summary.get("manual_height_required"))
        height = apparent if apparent is not None else standing
        row = {
            "case": case,
            "evidence_class": evidence_class,
            "credited": True,
            "gap": gap,
            "survey": survey,
            "first_event": lines[0].get("event"),
            "events": len(lines),
            "measurement_mode": summary.get("measurement_mode"),
            "depth_source": summary.get("depth_source"),
            "depth_verified": summary.get("depth_verified"),
            "height_cm": height,
            "usable_height_cm": summary.get("usable_height_cm"),
            "action": "manual_height_entry_required",
            "signed_error_cm": None
            if height is None
            else round(height - NOMINAL_CM, 3),
            "abstained": height is None,
            "p50_processing_ms": summary.get("p50_processing_ms"),
            "p95_processing_ms": summary.get("p95_processing_ms"),
            "proves_depth": False,
        }
        if height is None:
            row["reason"] = summary.get("reason") or first_red(lines)
        row.update(fields)
        EVIDENCE.append(row)
        return row

    def test_a_unsurveyed_offsets_measure_only_at_zero_gap(self):
        """Without operator distances, any forward step must refuse, not adjust."""
        for gap in GAPS:
            with self.subTest(gap=gap):
                lines = self._replay_fixture(gap, [], 0 if gap == 0 else 1)
                summary = lines[-1]
                self.assertEqual(summary["measurement_mode"], "unsurveyed_apparent")
                self.assertEqual(summary["depth_source"], "none")
                self.assertIsNone(summary["standing_line_apparent_cm"])
                if gap == 0:
                    self.assertEqual(lines[-2]["event"], "capture_side")
                    self.assertAlmostEqual(
                        summary["apparent_height_cm"], NOMINAL_CM, delta=0.5
                    )
                else:
                    self.assertTrue(lines[0]["event"].startswith("red_floor"))
                    self.assertIsNone(summary["apparent_height_cm"])
                self._record(
                    f"unsurveyed_gap_{gap}",
                    lines,
                    gap,
                    None,
                    "regression_assertion",
                    expected_residual_cm=round(residual_cm(gap), 3),
                )

    def test_b_correct_survey_recovers_the_standing_line(self):
        """Correct distances re-express the tape scale; the result stays unverified."""
        for gap in GAPS:
            with self.subTest(gap=gap):
                options = survey_args(gap)
                lines = self._replay_fixture(gap, options, 0)
                summary = lines[-1]
                self.assertEqual(lines[-2]["event"], "capture_side")
                self.assertEqual(summary["measurement_mode"], "surveyed_standing_line")
                self.assertEqual(summary["depth_source"], "operator_distances")
                self.assertIsNone(summary["apparent_height_cm"])
                self.assertAlmostEqual(
                    summary["standing_line_apparent_cm"], NOMINAL_CM, delta=0.5
                )
                self._record(
                    f"surveyed_correct_gap_{gap}",
                    lines,
                    gap,
                    options[1:],
                    "regression_assertion",
                    projected_floor_y=round(floor_y(gap), 3),
                )

    def test_c_wrong_204_survey_refuses_beyond_zero_gap(self):
        """Distances that deny the step must not rescue the floor check."""
        for gap in (5, 10):
            with self.subTest(gap=gap):
                lines = self._replay_fixture(gap, WRONG_SURVEY, 1)
                summary = lines[-1]
                self.assertTrue(lines[0]["event"].startswith("red_floor"))
                self.assertIsNone(summary["apparent_height_cm"])
                self.assertIsNone(summary["standing_line_apparent_cm"])
                self.assertEqual(summary["measurement_mode"], "surveyed_standing_line")
                self._record(
                    f"surveyed_wrong_204_gap_{gap}",
                    lines,
                    gap,
                    WRONG_SURVEY[1:],
                    "regression_assertion",
                    expected_residual_cm=round(residual_cm(gap), 3),
                )
        self.assertEqual(survey_args(0), WRONG_SURVEY)  # recorded abstention

    def test_d_truncated_mask_alone_is_caught_by_foot_contact(self):
        """Control for the biased case: truncation on its own still contradicts."""
        lines = self._replay_fixture(5, [], 1, truncate=True)
        self.assertEqual(lines[0]["event"], "red_foot_contact")
        self.assertIsNone(lines[-1]["apparent_height_cm"])
        self.assertIsNone(lines[-1]["standing_line_apparent_cm"])
        self._record(
            "control_truncated_mask_gap_5",
            lines,
            5,
            None,
            "control",
            mask_truncated_to=380,
            toe_bias_px=0,
        )

    def test_e_correlated_bias_controls_and_floor_extension_guards(self):
        """Mask truncation plus a -3 px toe lift makes both cues wrong together.

        Case 1 is the retained control: the replay has reported ~172.5 cm here,
        a fooled number that is recorded and never credited or called verified.
        Cases 2 and 3 add the patterned station: with pixel_bottom 384 the drawn
        foot is still 4 px below the truncated mask; this run observed both a
        listed veto token and a null height, so both are now required. With
        pixel_bottom 380 that extension is invisible, so no rejection is
        mandatory and the evidence is reported only.
        """
        bias = {"truncate": True, "toe_bias_px": -3}
        lines = self._replay_fixture(5, [], None, **bias)
        self.assertEqual(lines[-1]["measurement_mode"], "unsurveyed_apparent")
        self.assertEqual(lines[-1]["depth_source"], "none")
        self.assertIsNone(lines[-1]["standing_line_apparent_cm"])
        self._record(
            "biased_truncated_mask_gap_5",
            lines,
            5,
            None,
            "control",
            credited=False,
            mask_truncated_to=380,
            toe_bias_px=-3,
            note="recorded fooled height; not depth evidence and not proof of detection",
        )
        for bottom, name in (
            (384, "guard_floor_extension_visible"),
            (380, "guard_colour_matched"),
        ):
            with self.subTest(pixel_bottom=bottom):
                lines = self._replay_fixture(
                    5,
                    list(STATION),
                    None,
                    pixel_bottom=bottom,
                    pattern=True,
                    empty_frames=2,
                    **bias,
                )
                self.assertEqual(lines[0]["event"], "station_check_passed")
                row = self._record(
                    f"{name}_gap_5",
                    lines,
                    5,
                    None,
                    "guard",
                    credited=False,
                    station_window=[180, 540],
                    pixel_bottom=bottom,
                    mask_truncated_to=380,
                    toe_bias_px=-3,
                    physical_extension_px=bottom + 1 - 381,
                    vetoed=vetoed(lines),
                )
                if bottom == 384:
                    self.assertTrue(
                        row["vetoed"],
                        msg="no listed red_floor veto token for a visible "
                        "4 px foot extension below the mask",
                    )
                    self.assertTrue(
                        row["abstained"],
                        msg="a height was still reported for a visible "
                        "4 px foot extension below the mask",
                    )

    def test_f_station_aligned_patterned_floor_passes_and_still_gates(self):
        """An aligned patterned station clears first, then the person checks run."""
        for gap in GAPS:
            with self.subTest(gap=gap):
                survey = [] if gap == 0 else survey_args(gap)
                bottom = round(floor_y(gap))
                lines = self._replay_fixture(
                    gap,
                    list(STATION) + survey,
                    0,
                    pixel_bottom=bottom,
                    pattern=True,
                    empty_frames=2,
                )
                summary = lines[-1]
                self.assertEqual(lines[0], {"ms": 100, "event": "station_check_passed"})
                self.assertIn("capture_side", [line.get("event") for line in lines])
                self.assertTrue(summary["patterned_floor"])
                key = "apparent_height_cm" if gap == 0 else "standing_line_apparent_cm"
                self.assertAlmostEqual(summary[key], NOMINAL_CM, delta=0.5)
                self._record(
                    f"station_aligned_gap_{gap}",
                    lines,
                    gap,
                    survey[1:] or None,
                    "regression_assertion",
                    station_window=[180, 540],
                    pixel_bottom=bottom,
                    projected_floor_y=round(floor_y(gap), 3),
                )

    def test_g_station_mismatch_blocks_before_any_person_frame(self):
        """A patterned station with no texture must block, whatever the gap."""
        for gap in (0, 5):
            with self.subTest(gap=gap):
                survey = [] if gap == 0 else survey_args(gap)
                lines = self._replay_fixture(
                    gap,
                    list(STATION) + survey,
                    1,
                    pixel_bottom=round(floor_y(gap)),
                    pattern=False,
                    empty_frames=2,
                )
                self.assertEqual(len(lines), 1)
                self.assertEqual(lines[0]["event"], "station_blocked")
                self.assertEqual(lines[0]["frames_analyzed"], 0)
                self.assertIsNone(lines[0]["apparent_height_cm"])
                self._record(
                    f"station_mismatch_gap_{gap}",
                    lines,
                    gap,
                    survey[1:] or None,
                    "control",
                    station_window=[180, 540],
                    pattern_present=False,
                )


def _summarise(result):
    """Build the evidence object; credited assertions stay separate from guards."""
    credited = [row for row in EVIDENCE if row["credited"]]
    errors = [
        abs(r["signed_error_cm"]) for r in credited if r["signed_error_cm"] is not None
    ]
    p50 = [
        r["p50_processing_ms"] for r in EVIDENCE if r["p50_processing_ms"] is not None
    ]
    p95 = [
        r["p95_processing_ms"] for r in EVIDENCE if r["p95_processing_ms"] is not None
    ]
    return {
        "suite": "measurement.test_offset_matrix",
        "scope": "G3 experimental replay regression, Windows local",
        "inputs": {
            "real_capture": False,
            "customer_images": False,
            "frames": "synthetic MJPG written per case, real marker decoding",
            "pose": "mocked (projected_sample)",
        },
        "nominal_standing_height_cm": NOMINAL_CM,
        "gaps_cm": list(GAPS),
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "cases": EVIDENCE,
        "runtime_ms": {
            "source": "replay summary line, observed this run",
            "cases_reporting": len(p50),
            "p50_max": max(p50, default=None),
            "p95_max": max(p95, default=None),
        },
        "invariants": {
            "any_depth_verified_true": any(
                r["depth_verified"] is True for r in EVIDENCE
            ),
            "sizing_enabled": False,
            "abstained_cases": [r["case"] for r in EVIDENCE if r["abstained"]],
            "credited_cases": [r["case"] for r in credited],
            "uncredited_cases": [r["case"] for r in EVIDENCE if not r["credited"]],
            "max_abs_signed_error_cm_credited": max(errors, default=None),
        },
        "abstentions": ABSTENTIONS,
        "limits": [
            "A passing case shows the replay reported or refused as specified, nothing more.",
            "depth_verified is False by construction; no body occupied any plane here.",
            "Runtime percentiles are this host's replay cost, not device capture latency.",
        ],
    }


def main():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(OffsetMatrixTest)
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2).run(suite)
    print(json.dumps(_summarise(result), indent=2))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
