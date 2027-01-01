package ai.fashionvision.inferenceprobe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.junit.Test;

/** Pure JVM cover for the replay scoring, pins and guards. No model or fixture files. */
public class WallReplayTest {

    private static final float[] BOXES =
            new float[PosePipeline.NUM_BOXES * PosePipeline.NUM_COORDS];

    private static float[] scoresWithPeak(float logit) {
        float[] s = new float[PosePipeline.NUM_BOXES];
        Arrays.fill(s, -30f);
        s[7] = logit;
        return s;
    }

    private static PosePipeline.Net constant(double peak) {
        float logit = (float) Math.log(peak / (1.0 - peak));
        return input -> new float[][] {BOXES.clone(), scoresWithPeak(logit)};
    }

    private static List<WallReplay.Case> twoCases(double expected) {
        return List.of(new WallReplay.Case("a", new byte[4 * 8 * 3], 4, 8, expected),
                new WallReplay.Case("b", new byte[4 * 8 * 3], 4, 8, expected));
    }

    private static void expect(Class<? extends RuntimeException> type, Runnable r) {
        try {
            r.run();
        } catch (RuntimeException e) {
            assertTrue(e.getClass().getName(), type.isInstance(e));
            return;
        }
        fail("expected " + type.getSimpleName());
    }

    @Test
    public void peakSigmoidIsHalfAtZeroLogit() {
        assertEquals(0.5, WallReplay.peakSigmoid(BOXES, scoresWithPeak(0f)), 1e-12);
    }

    @Test
    public void peakSigmoidClampsExtremeLogits() {
        double p = WallReplay.peakSigmoid(BOXES, scoresWithPeak(1e30f));
        assertTrue(Double.isFinite(p));
        assertEquals(1.0, p, 1e-12);
        assertEquals(0.0, WallReplay.peakSigmoid(BOXES, scoresWithPeak(-1e30f)), 1e-12);
    }

    @Test
    public void nonFiniteDetectorOutputRejected() {
        expect(IllegalStateException.class,
                () -> WallReplay.peakSigmoid(BOXES, scoresWithPeak(Float.NaN)));
        expect(IllegalStateException.class,
                () -> WallReplay.peakSigmoid(BOXES, scoresWithPeak(Float.POSITIVE_INFINITY)));
    }

    @Test
    public void wrongTensorLengthRejected() {
        expect(IllegalStateException.class,
                () -> WallReplay.peakSigmoid(new float[3], scoresWithPeak(0f)));
        expect(IllegalStateException.class, () -> WallReplay.peakSigmoid(BOXES, new float[2]));
        expect(IllegalStateException.class, () -> WallReplay.peakSigmoid(BOXES, null));
    }

    @Test
    public void thresholdIsInclusive() {
        assertTrue(WallReplay.detected(0.5));
        assertTrue(WallReplay.detected(0.500001));
        assertFalse(WallReplay.detected(0.499999));
    }

    @Test
    public void digestPinsAreValidated() {
        byte[] data = new byte[] {1, 2, 3};
        String good = WallReplay.sha256(data);
        assertEquals(64, good.length());
        assertEquals(good, WallReplay.verify(data, good, "x"));
        expect(IllegalArgumentException.class,
                () -> WallReplay.verify(data, good.toUpperCase(Locale.ROOT), "x"));
        expect(IllegalArgumentException.class, () -> WallReplay.verify(data, "ab", "x"));
        expect(IllegalArgumentException.class, () -> WallReplay.verify(data, null, "x"));
        expect(IllegalArgumentException.class, () -> WallReplay.verify(new byte[] {9}, good, "x"));
    }

    @Test
    public void sha256MatchesKnownVector() {
        assertEquals("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                WallReplay.sha256(new byte[0]));
    }

    @Test
    public void malformedInputsRejected() {
        PosePipeline.Net net = constant(0.3);
        expect(IllegalArgumentException.class,
                () -> WallReplay.run(null, null, null, net));
        expect(IllegalArgumentException.class,
                () -> WallReplay.run(new byte[10], null, new byte[WallReplay.FIXTURE_BYTES], net));
        expect(IllegalArgumentException.class,
                () -> WallReplay.run(new byte[WallReplay.WALL_BYTES], null, new byte[10], net));
    }

    @Test
    public void replayAgreesAcrossOrientationsAndCountsCalls() {
        Map<String, String> r = WallReplay.replay("w", "f", twoCases(0.3), constant(0.3));
        assertEquals("pass", r.get("fv_wall_status"));
        assertEquals("2", r.get("fv_wall_cases"));
        assertEquals("8", r.get("fv_wall_observations"));
        assertEquals("8", r.get("fv_wall_detector_calls"));
        assertEquals("8", r.get("fv_wall_pass_count"));
        assertEquals("0", r.get("fv_wall_threshold_mismatch"));
        assertEquals("0|90|180|270", r.get("fv_wall_orientations"));
        assertEquals("a", r.get("fv_wall_id_01"));
        assertEquals("b", r.get("fv_wall_id_02"));
        for (String slot : new String[] {"01", "02"}) {
            assertEquals("none", r.get("fv_wall_failures_" + slot));
            String[] v = r.get("fv_wall_peaks_" + slot).split("\\|");
            assertEquals(4, v.length);
            assertEquals(v[0], v[1]);
            assertEquals(v[0], v[2]);
            assertEquals(v[0], v[3]);
        }
    }

    @Test
    public void replayFailsOnDeltaAndPreservesFields() {
        Map<String, String> r = WallReplay.replay("w", "f", twoCases(0.1), constant(0.9));
        assertEquals("fail", r.get("fv_wall_status"));
        assertEquals("8", r.get("fv_wall_fail_count"));
        assertEquals("0", r.get("fv_wall_pass_count"));
        assertEquals("8", r.get("fv_wall_threshold_mismatch"));
        assertTrue(Double.parseDouble(r.get("fv_wall_delta_max")) > WallReplay.TOLERANCE);
        assertTrue(r.get("fv_wall_delta_max_at").startsWith("a@"));
        assertNotNull(r.get("fv_wall_latency_mean_ms"));
        assertNotNull(r.get("fv_wall_latency_max_ms"));
        assertEquals("0;90;180;270", r.get("fv_wall_failures_01"));
        assertEquals("0;90;180;270", r.get("fv_wall_failures_02"));
    }

    @Test
    public void probeTakesPeakOnceAndRejectsReuse() {
        WallReplay.Probe p = new WallReplay.Probe(constant(0.3));
        expect(RuntimeException.class, () -> p.infer(new float[1]));
        assertEquals(1, p.calls);
        expect(IllegalStateException.class, () -> p.infer(new float[1]));
        expect(IllegalArgumentException.class, () -> new WallReplay.Probe(null));
    }

    @Test
    public void probeRejectsWrongOutputCount() {
        WallReplay.Probe p = new WallReplay.Probe(input -> new float[][] {BOXES.clone()});
        expect(IllegalStateException.class, () -> p.infer(new float[1]));
    }

    @Test
    public void twelveFailingCasesKeepCompletePeaksWithinProbeRunnerCaps() {
        List<WallReplay.Case> cases = new ArrayList<>();
        for (int i = 0; i < 12; i++) {
            cases.add(new WallReplay.Case("wall" + i + "shadowonsyntheticcase",
                    new byte[4 * 8 * 3], 4, 8, 0.012345));
        }
        Map<String, String> r = WallReplay.replay("w", "f", cases, constant(0.987654));
        assertEquals("fail", r.get("fv_wall_status"));
        assertEquals("12", r.get("fv_wall_cases"));
        assertEquals("48", r.get("fv_wall_observations"));
        assertEquals("48", r.get("fv_wall_detector_calls"));
        assertEquals("48", r.get("fv_wall_fail_count"));
        assertEquals("48", r.get("fv_wall_threshold_mismatch"));
        assertEquals("0", r.get("fv_wall_pass_count"));
        assertNull(r.get("fv_wall_peaks"));
        assertNull(r.get("fv_wall_expected"));
        assertNull(r.get("fv_wall_failures"));
        int values = 0;
        for (int i = 1; i <= 12; i++) {
            String slot = String.format(Locale.ROOT, "%02d", i);
            assertEquals(cases.get(i - 1).id, r.get("fv_wall_id_" + slot));
            assertEquals("0.012345", r.get("fv_wall_expected_" + slot));
            assertEquals("0;90;180;270", r.get("fv_wall_failures_" + slot));
            String[] v = r.get("fv_wall_peaks_" + slot).split("\\|");
            assertEquals(4, v.length);
            for (String s : v) {
                assertEquals(8, s.length());
                assertEquals(0.987654, Double.parseDouble(s), 1e-5);
                values++;
            }
        }
        assertEquals(48, values);
        for (Map.Entry<String, String> e : r.entrySet()) {
            assertTrue(e.getKey(), e.getKey().length() <= WallReplay.MAX_KEY);
            assertTrue(e.getKey(), e.getValue().length() <= WallReplay.MAX_VALUE);
        }
    }

    @Test
    public void caseIdsAreBoundedAndUnique() {
        PosePipeline.Net net = constant(0.3);
        byte[] rgb = new byte[4 * 8 * 3];
        StringBuilder longId = new StringBuilder();
        while (longId.length() <= WallReplay.MAX_ID) {
            longId.append('a');
        }
        expect(IllegalArgumentException.class, () -> WallReplay.replay("w", "f",
                List.of(new WallReplay.Case(longId.toString(), rgb, 4, 8, 0.3)), net));
        expect(IllegalArgumentException.class, () -> WallReplay.replay("w", "f",
                List.of(new WallReplay.Case("", rgb, 4, 8, 0.3)), net));
        expect(IllegalArgumentException.class, () -> WallReplay.replay("w", "f",
                List.of(new WallReplay.Case("Wall@1", rgb, 4, 8, 0.3)), net));
        expect(IllegalArgumentException.class, () -> WallReplay.replay("w", "f",
                List.of(new WallReplay.Case("dup", rgb, 4, 8, 0.3),
                        new WallReplay.Case("dup", rgb, 4, 8, 0.3)), net));
    }
}
