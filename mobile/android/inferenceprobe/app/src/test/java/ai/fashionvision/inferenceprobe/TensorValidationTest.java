package ai.fashionvision.inferenceprobe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public class TensorValidationTest {

    @Test
    public void elementCountMultipliesDimensions() {
        assertEquals(224 * 224 * 3, TensorValidation.elementCount(new int[] {1, 224, 224, 3}));
    }

    @Test(expected = IllegalArgumentException.class)
    public void elementCountRejectsDynamicDimension() {
        TensorValidation.elementCount(new int[] {1, -1, 3});
    }

    @Test(expected = IllegalArgumentException.class)
    public void elementCountRejectsZeroDimension() {
        TensorValidation.elementCount(new int[] {1, 0, 3});
    }

    @Test(expected = IllegalArgumentException.class)
    public void elementCountRejectsEmptyShape() {
        TensorValidation.elementCount(new int[] {});
    }

    @Test(expected = IllegalArgumentException.class)
    public void elementCountRejectsOversizedTensor() {
        TensorValidation.elementCount(new int[] {1024, 1024, 64});
    }

    @Test
    public void singleFloat32InputIsAccepted() {
        assertEquals(256 * 256 * 3,
                TensorValidation.requireSingleFloat32Input(1, true, new int[] {1, 256, 256, 3}));
    }

    @Test(expected = IllegalArgumentException.class)
    public void twoInputTensorsAreRejected() {
        TensorValidation.requireSingleFloat32Input(2, true, new int[] {1, 4});
    }

    @Test(expected = IllegalArgumentException.class)
    public void nonFloat32InputIsRejected() {
        TensorValidation.requireSingleFloat32Input(1, false, new int[] {1, 4});
    }

    @Test(expected = IllegalArgumentException.class)
    public void nonFloat32OutputIsRejected() {
        TensorValidation.requireFloat32Output(0, false, new int[] {1, 4});
    }

    @Test
    public void countNonFiniteCountsNanAndInfinity() {
        float[] values = {0.0f, Float.NaN, 1.0f, Float.POSITIVE_INFINITY, Float.NEGATIVE_INFINITY};
        assertEquals(3, TensorValidation.countNonFinite(values));
    }

    @Test
    public void countNonFiniteIsZeroForFiniteOutputs() {
        assertEquals(0, TensorValidation.countNonFinite(new float[] {-1.5f, 0.0f, 2.25f}));
    }

    @Test(expected = IllegalArgumentException.class)
    public void countNonFiniteRejectsEmptyOutput() {
        TensorValidation.countNonFinite(new float[] {});
    }

    @Test
    public void differsBeyondDetectsChangeAboveEpsilon() {
        assertTrue(TensorValidation.differsBeyond(
                new float[] {0.0f, 1.0f}, new float[] {0.0f, 1.01f}, 1.0e-6f));
    }

    @Test
    public void differsBeyondIgnoresChangeBelowEpsilon() {
        assertFalse(TensorValidation.differsBeyond(
                new float[] {0.0f, 1.0f}, new float[] {0.0f, 1.0f + 1.0e-9f}, 1.0e-6f));
    }

    @Test
    public void nanPairsAreNotReportedAsChanged() {
        // Documents why the NaN sentinel check must run before this comparison.
        assertFalse(TensorValidation.differsBeyond(
                new float[] {Float.NaN}, new float[] {Float.NaN}, 1.0e-6f));
    }

    @Test(expected = IllegalArgumentException.class)
    public void differsBeyondRejectsMismatchedLengths() {
        TensorValidation.differsBeyond(new float[] {0.0f}, new float[] {0.0f, 1.0f}, 1.0e-6f);
    }

    @Test
    public void toHexIsUppercaseAndPadded() {
        assertEquals("000FFF", TensorValidation.toHex(new byte[] {0x00, 0x0F, (byte) 0xFF}));
    }

    @Test
    public void hashMatchesIgnoresCaseAndSurroundingSpace() {
        assertTrue(TensorValidation.hashMatches("ABcd", "  abCD "));
        assertFalse(TensorValidation.hashMatches("ABcd", "ABce"));
        assertFalse(TensorValidation.hashMatches(null, "ABcd"));
    }

    @Test
    public void boundedTruncatesAndFlattens() {
        assertEquals("a b", TensorValidation.bounded("a\nb", 32));
        assertEquals("none", TensorValidation.bounded(null, 32));
        String long20 = "abcdefghijklmnopqrst";
        String truncated = TensorValidation.bounded(long20, 10);
        assertEquals(10, truncated.length());
        assertTrue(truncated.endsWith("..."));
    }
}
