package ai.fashionvision.inferenceprobe;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

/**
 * G3 diagnostic worker: exposes the normalized detector input that the real Android
 * preprocessing path produces for one frame.
 *
 * <p>Reads a single frame from stdin using a fixed binary protocol (three big endian int32
 * values: width, height, clockwise correction; then exactly width * height * 3 packed RGB
 * bytes). It rebuilds a padded single plane RGBA_8888 buffer from those bytes, runs the real
 * {@link FrameRgb#pack} over it and requires the result to equal the input RGB exactly, then
 * runs the real {@link PosePipeline#detect} with a capturing detector {@link PosePipeline.Net}
 * that records the normalized 224x224x3 input and immediately aborts with a sentinel. The
 * landmark network is wired to fail if it is ever reached; no model is loaded or run.
 *
 * <p>Writes only the captured float tensor to stdout, big endian, in one bulk write. Any other
 * outcome exits non zero with a message on stderr. Test only source: no Android APIs, no file
 * parameters, no network, no persistence. This exercises the shipped preprocessing code, which
 * is not the same thing as observing the Android runtime.
 */
public final class WallInput {

    private static final int MAX_SIDE = 4096;
    private static final long MAX_PIXELS = 3000000L;
    private static final int PIXEL_STRIDE = 4;
    private static final int ROW_PAD = 16;
    private static final int ORIGIN_PAD = 7;
    private static final byte PAD_BYTE = (byte) 0x7A;
    private static final byte ALPHA = (byte) 0xFF;
    private static final int TENSOR = PosePipeline.DET_SIZE * PosePipeline.DET_SIZE * 3;

    /** Thrown by the capturing detector to abort the pipeline before any decoding. */
    private static final class Sentinel extends RuntimeException {
        Sentinel() {
            super("detector input captured", null, false, false);
        }
    }

    /** Records the normalized detector input once, then aborts. */
    private static final class Capture implements PosePipeline.Net {
        private float[] input;

        @Override
        public float[][] infer(float[] in) {
            if (input != null) {
                throw new IllegalStateException("detector invoked more than once");
            }
            input = in.clone();
            throw new Sentinel();
        }
    }

    /** The landmark stage must never run in this probe. */
    private static final class Forbidden implements PosePipeline.Net {
        private boolean called;

        @Override
        public float[][] infer(float[] in) {
            called = true;
            throw new IllegalStateException("landmark network must not be invoked");
        }
    }

    private WallInput() {
        throw new AssertionError("no instances");
    }

    public static void main(String[] args) {
        try {
            if (args.length != 0) {
                throw new IllegalArgumentException("no arguments accepted; frame arrives on stdin");
            }
            run(System.in, System.out);
        } catch (Throwable failure) {
            System.err.println("wall-input: " + failure.getClass().getName() + ": "
                    + failure.getMessage());
            System.err.flush();
            System.exit(1);
        }
        System.exit(0);
    }

    private static void run(InputStream rawIn, OutputStream rawOut) throws IOException {
        DataInputStream in = new DataInputStream(new BufferedInputStream(rawIn));
        int width = in.readInt();
        int height = in.readInt();
        int clockwise = in.readInt();
        if (width <= 0 || height <= 0 || width > MAX_SIDE || height > MAX_SIDE) {
            throw new IllegalArgumentException("frame size " + width + "x" + height);
        }
        if ((long) width * (long) height > MAX_PIXELS) {
            throw new IllegalArgumentException("frame pixels exceed the bound");
        }
        if (clockwise != 0 && clockwise != 90 && clockwise != 180 && clockwise != 270) {
            throw new IllegalArgumentException("clockwise " + clockwise);
        }

        int expected = Math.multiplyExact(Math.multiplyExact(width, height), 3);
        byte[] rgb = in.readNBytes(expected);
        if (rgb.length != expected) {
            throw new IOException("short frame: " + rgb.length + " of " + expected + " bytes");
        }
        if (in.read() != -1) {
            throw new IOException("trailing bytes after the frame");
        }

        float[] tensor = detectorInput(rgb, width, height, clockwise);

        ByteBuffer encoded = ByteBuffer.allocate(tensor.length * 4).order(ByteOrder.BIG_ENDIAN);
        encoded.asFloatBuffer().put(tensor);
        OutputStream out = new BufferedOutputStream(rawOut, 1 << 16);
        out.write(encoded.array());
        out.flush();
    }

    /**
     * Packs the frame the way CameraX would deliver it, then captures what the pipeline feeds
     * the detector.
     *
     * <p>The synthetic plane carries row padding and a non zero alpha byte per pixel, with a
     * non zero origin, so an equality failure against the input RGB would mean pack is reading
     * padding, alpha or the wrong origin.
     */
    private static float[] detectorInput(byte[] rgb, int width, int height, int clockwise) {
        int rowStride = width * PIXEL_STRIDE + ROW_PAD;
        ByteBuffer plane = ByteBuffer.allocate(ORIGIN_PAD + height * rowStride);
        byte[] backing = plane.array();
        Arrays.fill(backing, PAD_BYTE);
        for (int y = 0; y < height; y++) {
            int src = y * width * 3;
            int dst = ORIGIN_PAD + y * rowStride;
            for (int x = 0; x < width; x++) {
                backing[dst] = rgb[src];
                backing[dst + 1] = rgb[src + 1];
                backing[dst + 2] = rgb[src + 2];
                backing[dst + 3] = ALPHA;
                src += 3;
                dst += PIXEL_STRIDE;
            }
        }
        plane.position(ORIGIN_PAD);

        byte[] packed = FrameRgb.pack(plane, width, height, rowStride, PIXEL_STRIDE,
                0, 0, width, height, clockwise);
        if (!Arrays.equals(packed, rgb)) {
            throw new IllegalStateException("FrameRgb.pack did not reproduce the input RGB");
        }
        if (plane.position() != ORIGIN_PAD || plane.limit() != backing.length) {
            throw new IllegalStateException("FrameRgb.pack disturbed the source buffer");
        }

        Capture detector = new Capture();
        Forbidden landmark = new Forbidden();
        Throwable wrapped = null;
        try {
            PosePipeline.detect(packed, width, height, clockwise, detector, landmark);
            throw new IllegalStateException("capture did not abort the pipeline");
        } catch (Sentinel expected) {
            // The only clean path: the detector input was captured and nothing decoded it.
        } catch (Throwable other) {
            if (!causedBySentinel(other)) {
                throw new IllegalStateException("pipeline failed before capture: "
                        + other.getClass().getName() + ": " + other.getMessage(), other);
            }
            wrapped = other;
        }

        if (landmark.called) {
            throw new IllegalStateException("landmark network was invoked");
        }
        float[] input = detector.input;
        if (input == null) {
            throw new IllegalStateException("detector input was not captured");
        }
        if (input.length != TENSOR) {
            throw new IllegalStateException("detector input length " + input.length
                    + ", expected " + TENSOR);
        }
        for (float value : input) {
            if (!Float.isFinite(value) || value < -1.0f || value > 1.0f) {
                throw new IllegalStateException("detector input outside [-1, 1] or non finite");
            }
        }
        if (wrapped != null) {
            System.err.println("wall-input: sentinel wrapped in " + wrapped.getClass().getName());
        }
        return input;
    }

    /** Walks the cause chain, with a bound so a cyclic chain cannot hang the worker. */
    private static boolean causedBySentinel(Throwable failure) {
        Throwable cursor = failure;
        for (int depth = 0; cursor != null && depth < 16; depth++) {
            if (cursor instanceof Sentinel) {
                return true;
            }
            Throwable next = cursor.getCause();
            if (next == cursor) {
                return false;
            }
            cursor = next;
        }
        return false;
    }
}
