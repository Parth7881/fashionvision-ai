package ai.fashionvision.inferenceprobe;

/**
 * Pure validation helpers, free of Android and LiteRT types so they can be
 * unit tested on the JVM. Every method either returns a plain value or throws
 * {@link IllegalArgumentException}; the caller attaches the probe stage.
 */
public final class TensorValidation {

    /** 16.7M floats (64 MiB) upper bound, guards against bogus shapes and OOM. */
    public static final int MAX_ELEMENTS = 1 << 24;

    private static final char[] HEX = "0123456789ABCDEF".toCharArray();

    private TensorValidation() {
    }

    public static int elementCount(int[] shape) {
        if (shape == null || shape.length == 0) {
            throw new IllegalArgumentException("tensor shape is empty or unknown");
        }
        long total = 1L;
        for (int dimension : shape) {
            if (dimension <= 0) {
                throw new IllegalArgumentException("tensor shape has a non-positive dimension: " + dimension);
            }
            total *= dimension;
            if (total > MAX_ELEMENTS) {
                throw new IllegalArgumentException("tensor exceeds the probe element budget");
            }
        }
        return (int) total;
    }

    public static int requireSingleFloat32Input(int inputCount, boolean float32, int[] shape) {
        if (inputCount != 1) {
            throw new IllegalArgumentException("expected exactly 1 input tensor, found " + inputCount);
        }
        if (!float32) {
            throw new IllegalArgumentException("input tensor is not FLOAT32");
        }
        return elementCount(shape);
    }

    public static int requireFloat32Output(int index, boolean float32, int[] shape) {
        if (!float32) {
            throw new IllegalArgumentException("output tensor " + index + " is not FLOAT32");
        }
        return elementCount(shape);
    }

    public static int countNonFinite(float[] values) {
        if (values == null || values.length == 0) {
            throw new IllegalArgumentException("output buffer is empty");
        }
        int nonFinite = 0;
        for (float value : values) {
            if (Float.isNaN(value) || Float.isInfinite(value)) {
                nonFinite++;
            }
        }
        return nonFinite;
    }

    /**
     * NaN pairs compare as unchanged, which is why the NaN sentinel check must
     * run before this comparison. The ordering is pinned by a unit test.
     */
    public static boolean differsBeyond(float[] left, float[] right, float epsilon) {
        if (left == null || right == null || left.length == 0 || left.length != right.length) {
            throw new IllegalArgumentException("output buffers are not comparable");
        }
        for (int i = 0; i < left.length; i++) {
            if (Math.abs(left[i] - right[i]) > epsilon) {
                return true;
            }
        }
        return false;
    }

    public static String toHex(byte[] bytes) {
        if (bytes == null || bytes.length == 0) {
            throw new IllegalArgumentException("digest is empty");
        }
        char[] out = new char[bytes.length * 2];
        for (int i = 0; i < bytes.length; i++) {
            int value = bytes[i] & 0xFF;
            out[i * 2] = HEX[value >>> 4];
            out[i * 2 + 1] = HEX[value & 0x0F];
        }
        return new String(out);
    }

    public static boolean hashMatches(String expected, String actual) {
        return expected != null && actual != null && expected.trim().equalsIgnoreCase(actual.trim());
    }

    /** Flattens and truncates a message so no failure can dump bulk content. */
    public static String bounded(String text, int max) {
        if (max < 4) {
            throw new IllegalArgumentException("bound is too small");
        }
        if (text == null) {
            return "none";
        }
        String single = text.replace('\n', ' ').replace('\r', ' ').trim();
        if (single.isEmpty()) {
            return "none";
        }
        return single.length() <= max ? single : single.substring(0, max - 3) + "...";
    }
}
