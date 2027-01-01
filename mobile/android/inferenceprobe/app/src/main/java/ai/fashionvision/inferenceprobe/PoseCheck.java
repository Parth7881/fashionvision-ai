package ai.fashionvision.inferenceprobe;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

/**
 * G3 linked-path XY parity check. Pure Java 17: no Android, no SDK, no camera, no I/O.
 *
 * Compares PosePipeline.detect against a reference that was produced by pinned
 * MediaPipe IMAGE mode on the approved public image, never by the code under test.
 * The forward map below is re-derived here from the UPRIGHT frame size, so a bug in
 * the pipeline mapping cannot cancel against this checker.
 *
 * Scope limit: engineering XY parity on one scene plus one blank frame. It states
 * nothing about pose quality, readiness, orientation suitability, depth, height or
 * any body measurement, and a single scene does not generalise to other subjects,
 * framing, clothing, lighting or devices.
 *
 * Fixture pose.bin (local only, never exported): big-endian int32 width, int32
 * height, width*height*3 packed interleaved uint8 RGB, then 66 big-endian float64
 * upright reference XY in pixels. The SHA-256 is pinned and verified before any
 * decode or pixel allocation.
 *
 * Reports aggregate ASCII fields only. No landmark coordinate is ever returned,
 * logged or embedded in an error message.
 */
public final class PoseCheck {

    /** SHA-256, lowercase hex, of the exact generated pose.bin. Filled after generation. */
    public static final String FIXTURE_SHA256 = "bc2a90ae7dc493198e50b074416cdbc7703ac0cfab0003ebfc74c427654b3f7f";

    private static final int LANDMARKS = 33;
    private static final int HEADER_BYTES = 8;
    private static final int REFERENCE_BYTES = LANDMARKS * 2 * 8;
    private static final int MAX_EDGE = 4096;
    private static final int BLANK_WIDTH = 640;
    private static final int BLANK_HEIGHT = 480;
    private static final int[] CORRECTIONS = {0, 90, 180, 270};

    // Preregistered before any run, as a fraction of the long edge:
    // 5 px mean and 15 px max at the pinned 1000 px original long edge.
    private static final double MEAN_TOLERANCE_FRACTION = 0.005;
    private static final double MAX_TOLERANCE_FRACTION = 0.015;

    private PoseCheck() {
        throw new AssertionError("no instances");
    }

    /**
     * Runs the four physically rotated inputs and the blank negative. Returns the
     * aggregate report on success and throws on any failure; it never returns a
     * partial or failing report.
     */
    public static Map<String, String> run(byte[] fixture, PosePipeline.Net det, PosePipeline.Net lmk) {
        if (fixture == null) {
            throw new IllegalArgumentException("fv_link: fixture is null");
        }
        if (det == null || lmk == null) {
            throw new IllegalArgumentException("fv_link: network is null");
        }
        if (!isLowerHex64(FIXTURE_SHA256)) {
            throw new IllegalStateException("fv_link: fixture digest pin is not configured");
        }
        if (fixture.length < HEADER_BYTES + REFERENCE_BYTES) {
            throw new IllegalArgumentException("fv_link: fixture is too short");
        }
        // Digest gate first: nothing is decoded and no pixel buffer is allocated before it.
        if (!FIXTURE_SHA256.equals(sha256Hex(fixture))) {
            throw new IllegalStateException("fv_link: fixture digest mismatch");
        }

        ByteBuffer buf = ByteBuffer.wrap(fixture).order(ByteOrder.BIG_ENDIAN);
        int w = buf.getInt();
        int h = buf.getInt();
        if (w < 1 || h < 1 || w > MAX_EDGE || h > MAX_EDGE) {
            throw new IllegalArgumentException("fv_link: fixture dimensions are out of range");
        }
        long pixelBytes = (long) w * (long) h * 3L;
        long expectedLength = (long) HEADER_BYTES + pixelBytes + (long) REFERENCE_BYTES;
        if (expectedLength != (long) fixture.length) {
            throw new IllegalArgumentException("fv_link: fixture length does not match its header");
        }

        byte[] rgb = new byte[(int) pixelBytes];
        buf.get(rgb);

        int longEdge = Math.max(w, h);
        double bound = 4.0 * (double) longEdge;
        double[][] reference = new double[LANDMARKS][2];
        for (int i = 0; i < LANDMARKS; i++) {
            for (int k = 0; k < 2; k++) {
                double v = buf.getDouble();
                if (!Double.isFinite(v) || Math.abs(v) > bound) {
                    throw new IllegalArgumentException("fv_link: reference landmark is out of range");
                }
                reference[i][k] = v;
            }
        }

        double meanTolerance = MEAN_TOLERANCE_FRACTION * (double) longEdge;
        double maxTolerance = MAX_TOLERANCE_FRACTION * (double) longEdge;

        Map<String, String> report = new LinkedHashMap<String, String>();
        report.put("fv_link_scope", "linked path XY parity only; no sizing, readiness or depth claim");
        report.put("fv_link_fixture_sha256", FIXTURE_SHA256);
        report.put("fv_link_source_width_px", Integer.toString(w));
        report.put("fv_link_source_height_px", Integer.toString(h));
        report.put("fv_link_long_edge_px", Integer.toString(longEdge));
        report.put("fv_link_landmark_count", Integer.toString(LANDMARKS));
        report.put("fv_link_tolerance_mean_px", px(meanTolerance));
        report.put("fv_link_tolerance_max_px", px(maxTolerance));

        for (int correction : CORRECTIONS) {
            String tag = pad(correction);
            String key = "fv_link_cw" + tag;

            // The input is rotated counter to the correction the pipeline is told to
            // apply, so a correct pipeline must undo exactly this much clockwise turn.
            int physical = (360 - correction) % 360;
            byte[] frame = (physical == 0) ? rgb.clone() : PosePipeline.rotate(rgb, w, h, physical);
            if (frame == null || frame.length != rgb.length) {
                throw new IllegalStateException("fv_link: rotate produced a malformed frame at cw" + tag);
            }
            boolean quarterTurn = (physical == 90 || physical == 270);
            int frameWidth = quarterTurn ? h : w;
            int frameHeight = quarterTurn ? w : h;

            double[][] got;
            long nanos;
            try {
                long start = System.nanoTime();
                got = PosePipeline.detect(frame, frameWidth, frameHeight, correction, det, lmk);
                nanos = System.nanoTime() - start;
            } catch (RuntimeException e) {
                // Type only: an upstream message could carry coordinates.
                throw new IllegalStateException(
                        "fv_link: detect failed at cw" + tag + " (" + e.getClass().getSimpleName() + ")");
            }
            if (got == null) {
                throw new IllegalStateException("fv_link: no detection at cw" + tag);
            }
            checkShape(got, tag);

            double[] d = distances(got, forwardMap(reference, w, h, correction));
            double mean = mean(d);
            double p95 = percentile95(d);
            double max = max(d);
            if (mean > meanTolerance || max > maxTolerance) {
                throw new IllegalStateException("fv_link: parity above tolerance at cw" + tag
                        + " (mean " + px(mean) + " px, max " + px(max) + " px)");
            }
            report.put(key + "_mean_px", px(mean));
            report.put(key + "_p95_px", px(p95));
            report.put(key + "_max_px", px(max));
            report.put(key + "_latency_ms", ms(nanos));
        }

        byte[] blank = new byte[BLANK_WIDTH * BLANK_HEIGHT * 3];
        double[][] blankResult;
        long blankNanos;
        try {
            long start = System.nanoTime();
            blankResult = PosePipeline.detect(blank, BLANK_WIDTH, BLANK_HEIGHT, 0, det, lmk);
            blankNanos = System.nanoTime() - start;
        } catch (RuntimeException e) {
            throw new IllegalStateException(
                    "fv_link: blank frame detect failed (" + e.getClass().getSimpleName() + ")");
        }
        // By the fixed contract, detect returns null only when no raw detector score
        // clears the threshold, so null here is the evidence of no raw positives.
        if (blankResult != null) {
            throw new IllegalStateException("fv_link: blank frame produced a detection");
        }
        report.put("fv_link_black_frame_px", BLANK_WIDTH + "x" + BLANK_HEIGHT);
        report.put("fv_link_black_no_positive", "true");
        report.put("fv_link_black_latency_ms", ms(blankNanos));
        report.put("fv_link_status", "pass");

        assertAscii(report);
        return Collections.unmodifiableMap(report);
    }

    /**
     * Maps upright pixel centres forward into the rotated input space. Parameterised
     * by the UPRIGHT size, so it is independent of the pipeline inverse mapping.
     */
    private static double[][] forwardMap(double[][] upright, int uprightWidth, int uprightHeight, int clockwise) {
        double[][] out = new double[upright.length][2];
        for (int i = 0; i < upright.length; i++) {
            double x = upright[i][0];
            double y = upright[i][1];
            switch (clockwise) {
                case 0:
                    out[i][0] = x;
                    out[i][1] = y;
                    break;
                case 90:
                    out[i][0] = y;
                    out[i][1] = (double) (uprightWidth - 1) - x;
                    break;
                case 180:
                    out[i][0] = (double) (uprightWidth - 1) - x;
                    out[i][1] = (double) (uprightHeight - 1) - y;
                    break;
                case 270:
                    out[i][0] = (double) (uprightHeight - 1) - y;
                    out[i][1] = x;
                    break;
                default:
                    throw new IllegalArgumentException("fv_link: unsupported correction");
            }
        }
        return out;
    }

    private static void checkShape(double[][] points, String tag) {
        if (points.length != LANDMARKS) {
            throw new IllegalStateException("fv_link: landmark count is wrong at cw" + tag);
        }
        for (int i = 0; i < points.length; i++) {
            double[] p = points[i];
            if (p == null || p.length != 2) {
                throw new IllegalStateException("fv_link: landmark row is malformed at cw" + tag);
            }
            if (!Double.isFinite(p[0]) || !Double.isFinite(p[1])) {
                throw new IllegalStateException("fv_link: landmark is not finite at cw" + tag);
            }
        }
    }

    private static double[] distances(double[][] a, double[][] b) {
        double[] d = new double[a.length];
        for (int i = 0; i < a.length; i++) {
            double dx = a[i][0] - b[i][0];
            double dy = a[i][1] - b[i][1];
            d[i] = Math.hypot(dx, dy);
            if (!Double.isFinite(d[i])) {
                throw new IllegalStateException("fv_link: distance is not finite");
            }
        }
        return d;
    }

    private static double mean(double[] d) {
        double sum = 0.0;
        for (int i = 0; i < d.length; i++) {
            sum += d[i];
        }
        return sum / (double) d.length;
    }

    private static double max(double[] d) {
        double best = d[0];
        for (int i = 1; i < d.length; i++) {
            if (d[i] > best) {
                best = d[i];
            }
        }
        return best;
    }

    /** Linear interpolation on the sorted sample, matching the Windows checker. */
    private static double percentile95(double[] d) {
        double[] sorted = d.clone();
        Arrays.sort(sorted);
        double position = 0.95 * (double) (sorted.length - 1);
        int low = (int) Math.floor(position);
        int high = Math.min(low + 1, sorted.length - 1);
        double fraction = position - (double) low;
        return sorted[low] + fraction * (sorted[high] - sorted[low]);
    }

    private static String px(double value) {
        return String.format(Locale.ROOT, "%.4f", value);
    }

    private static String ms(long nanos) {
        return String.format(Locale.ROOT, "%.2f", (double) nanos / 1.0e6);
    }

    private static String pad(int correction) {
        if (correction == 0) {
            return "000";
        }
        if (correction == 90) {
            return "090";
        }
        return Integer.toString(correction);
    }

    private static boolean isLowerHex64(String value) {
        if (value == null || value.length() != 64) {
            return false;
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            boolean ok = (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');
            if (!ok) {
                return false;
            }
        }
        return true;
    }

    private static String sha256Hex(byte[] data) {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("fv_link: SHA-256 is unavailable");
        }
        byte[] out = digest.digest(data);
        StringBuilder sb = new StringBuilder(out.length * 2);
        for (int i = 0; i < out.length; i++) {
            sb.append(Character.forDigit((out[i] >> 4) & 0x0F, 16));
            sb.append(Character.forDigit(out[i] & 0x0F, 16));
        }
        return sb.toString();
    }

    private static void assertAscii(Map<String, String> report) {
        for (Map.Entry<String, String> entry : report.entrySet()) {
            assertAscii(entry.getKey());
            assertAscii(entry.getValue());
        }
    }

    private static void assertAscii(String value) {
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c < 0x20 || c > 0x7E) {
                throw new IllegalStateException("fv_link: report field is not printable ASCII");
            }
        }
    }
}
