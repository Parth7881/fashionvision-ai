package ai.fashionvision.inferenceprobe;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.fail;

import org.junit.Test;

/**
 * Pure unit tests for the LinkedRunner output-slot rule and for the fixture
 * digest gate in PoseCheck.run. No Android APIs, no interpreter, no models.
 */
public class LinkedRunnerTest {

    /** Observed runtime element counts, in interpreter output order. */
    private static final int[] DETECTOR_ACTUAL = {27048, 2254};
    private static final int[] LANDMARK_ACTUAL = {195, 1, 65536, 159744, 117};

    /** Byte length of the local pose.bin fixture (header + RGB + 66 doubles). */
    private static final int FIXTURE_BYTES = 2001536;

    @Test
    public void detectorBindsTwoSlotsInObservedOrder() {
        assertArrayEquals(new int[] {27048, 2254}, LinkedRunner.DETECTOR_OUTPUTS);
        assertEquals(2, LinkedRunner.DETECTOR_RETURNED);
        assertEquals(LinkedRunner.DETECTOR_OUTPUTS.length, LinkedRunner.DETECTOR_RETURNED);
        // [boxes, scores]; both returned, identity mapping for this runtime order.
        assertArrayEquals(new int[] {0, 1},
                LinkedRunner.mapOutputSlots(DETECTOR_ACTUAL.clone(),
                        LinkedRunner.DETECTOR_OUTPUTS.clone()));
    }

    @Test
    public void landmarkLogicalOrderIsLandmarksPresenceHeatmap() {
        int[] expected = LinkedRunner.LANDMARK_OUTPUTS;
        assertEquals(5, expected.length);
        assertEquals(195, expected[0]);     // 39 x 5 landmarks
        assertEquals(1, expected[1]);       // presence scalar
        assertEquals(159744, expected[2]);  // 64 x 64 x 39 heatmap
        assertEquals(3, LinkedRunner.LANDMARK_RETURNED);
    }

    @Test
    public void landmarkSlotsFollowSizeNotRuntimePosition() {
        // Segmentation (65536) precedes the heatmap (159744) at runtime, so the
        // heatmap slot must bind tensor 3 and segmentation tensor 2.
        assertArrayEquals(new int[] {0, 1, 3, 2, 4},
                LinkedRunner.mapOutputSlots(LANDMARK_ACTUAL.clone(),
                        LinkedRunner.LANDMARK_OUTPUTS.clone()));
    }

    @Test
    public void threeTensorLandmarkBindingFailsClosed() {
        assertRejected("missing segmentation and world must fail closed",
                new int[] {195, 1, 159744}, LinkedRunner.LANDMARK_OUTPUTS.clone());
    }

    @Test
    public void duplicateSizesAreAmbiguous() {
        assertRejected("duplicate runtime sizes must fail closed",
                new int[] {195, 1, 65536, 65536, 117},
                LinkedRunner.LANDMARK_OUTPUTS.clone());
        assertRejected("duplicate expected sizes must fail closed",
                new int[] {27048, 27048}, new int[] {27048, 27048});
    }

    @Test
    public void extraRuntimeTensorFailsClosed() {
        assertRejected("an extra runtime tensor must fail closed",
                new int[] {195, 1, 65536, 159744, 117, 42},
                LinkedRunner.LANDMARK_OUTPUTS.clone());
    }

    @Test
    public void nonPositiveSizesFailClosed() {
        assertRejected("unusable runtime tensor must fail closed",
                new int[] {27048, -1}, LinkedRunner.DETECTOR_OUTPUTS.clone());
        assertRejected("non-positive expected size must fail closed",
                DETECTOR_ACTUAL.clone(), new int[] {27048, 0});
    }

    @Test
    public void missingLayoutArgumentsAreRejected() {
        try {
            LinkedRunner.mapOutputSlots(null, LinkedRunner.DETECTOR_OUTPUTS.clone());
            fail("null runtime sizes must be rejected");
        } catch (IllegalArgumentException expected) {
            // expected
        }
        try {
            LinkedRunner.mapOutputSlots(DETECTOR_ACTUAL.clone(), new int[0]);
            fail("empty expected sizes must be rejected");
        } catch (IllegalArgumentException expected) {
            // expected
        }
    }

    @Test
    public void alteredFixtureIsRejectedBeforeAnyNetCall() {
        byte[] altered = new byte[FIXTURE_BYTES]; // right length, wrong digest
        RecordingNet detector = new RecordingNet();
        RecordingNet landmarks = new RecordingNet();
        try {
            PoseCheck.run(altered, detector, landmarks);
            fail("altered fixture must be rejected");
        } catch (IllegalStateException expected) {
            // digest checked before decode
        }
        assertFalse(detector.called);
        assertFalse(landmarks.called);
    }

    private static void assertRejected(String why, int[] actual, int[] expected) {
        try {
            LinkedRunner.mapOutputSlots(actual, expected);
            fail(why);
        } catch (IllegalStateException expectedFailure) {
            // aggregate counts only
        }
    }

    /** Fails loudly if inference is reached; records that it was reached. */
    private static final class RecordingNet implements PosePipeline.Net {
        boolean called;

        @Override
        public float[][] infer(float[] input) {
            called = true;
            throw new AssertionError("net invoked before fixture validation");
        }
    }
}
