package ai.fashionvision.inferenceprobe;

import java.nio.ByteBuffer;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * G3 offline replay of pinned synthetic wall frames through the real pose detector.
 *
 * <p>Compares actual Android CPU peak detector scores against the Windows reference on
 * byte-identical inputs. Detector stage only: the probe aborts before any box decoding,
 * so no landmark, coordinate, tensor or scale value is ever produced or reported.
 */
public final class WallReplay {

    static final int W = 480;
    static final int H = 640;
    static final int CASES = 10;
    static final int CASE_BYTES = W * H * 3;
    static final int WALL_BYTES = CASES * CASE_BYTES;
    static final int FIXTURE_BYTES = 2001536;
    static final int FIXTURE_TRAILER = 528;
    static final int[] ANGLES = {0, 90, 180, 270};
    static final double THRESHOLD = 0.5;
    static final double TOLERANCE = 0.05;
    static final int MAX_KEY = 64;
    static final int MAX_VALUE = 200;
    static final int MAX_ID = 32;

    static final String[] IDS = {"s1255on", "s1255off", "s1123on", "s1123off", "s1026on",
        "s1026off", "s1446on", "s1446off", "s1252on", "s1252off"};
    static final double[] EXPECTED = {0.368812, 0.036734, 0.329958, 0.045044, 0.318348,
        0.017285, 0.281344, 0.040800, 0.272342, 0.053212};
    static final double POSE_EXPECTED = 0.984302;
    static final double BLACK_EXPECTED = 0.025916;

    private WallReplay() {
        throw new AssertionError("no instances");
    }

    /** Carries the peak out of the detector before PosePipeline decodes anything. */
    private static final class Peak extends RuntimeException {
        private static final long serialVersionUID = 1L;
        final double score;

        Peak(double score) {
            super(null, null, false, false);
            this.score = score;
        }
    }

    /** One replayed frame and its pinned Windows expectation. */
    static final class Case {
        final String id;
        final byte[] rgb;
        final int w;
        final int h;
        final double expected;

        Case(String id, byte[] rgb, int w, int h, double expected) {
            this.id = id;
            this.rgb = rgb;
            this.w = w;
            this.h = h;
            this.expected = expected;
        }
    }

    /** Validates the real detector output, takes the peak and aborts the pipeline. */
    static final class Probe implements PosePipeline.Net {
        private final PosePipeline.Net delegate;
        int calls;

        Probe(PosePipeline.Net delegate) {
            if (delegate == null) {
                throw new IllegalArgumentException("detector must be non-null");
            }
            this.delegate = delegate;
        }

        @Override
        public float[][] infer(float[] input) {
            if (++calls > 1) {
                throw new IllegalStateException("detector invoked more than once per observation");
            }
            float[][] raw = delegate.infer(input);
            if (raw == null || raw.length != 2) {
                throw new IllegalStateException("malformed detector output");
            }
            throw new Peak(peakSigmoid(raw[0], raw[1]));
        }
    }

    /**
     * Replays the pinned walls and controls through the supplied detector.
     *
     * @param walls          9216000 bytes, 10 packed upright RGB 480x640 frames, no header
     * @param expectedSha256 caller-pinned lowercase sha256 of {@code walls}
     * @param fixture        2001536 byte pose.bin, verified against PoseCheck.FIXTURE_SHA256
     * @param detector       real pose detector network
     * @return fv_wall_* report split per case so no key or value can reach the caps
     * @throws IllegalArgumentException for malformed inputs or digest pins
     * @throws IllegalStateException    for malformed or non-finite detector output
     */
    static Map<String, String> run(byte[] walls, String expectedSha256, byte[] fixture,
            PosePipeline.Net detector) {
        if (walls == null || fixture == null) {
            throw new IllegalArgumentException("inputs must be non-null");
        }
        if (walls.length != WALL_BYTES) {
            throw new IllegalArgumentException("walls has an unexpected length");
        }
        if (fixture.length != FIXTURE_BYTES) {
            throw new IllegalArgumentException("fixture has an unexpected length");
        }
        String wallsDigest = verify(walls, expectedSha256, "walls");
        String fixtureDigest = verify(fixture, PoseCheck.FIXTURE_SHA256, "fixture");

        List<Case> cases = new ArrayList<>();
        for (int i = 0; i < CASES; i++) {
            cases.add(new Case(IDS[i],
                    Arrays.copyOfRange(walls, i * CASE_BYTES, (i + 1) * CASE_BYTES),
                    W, H, EXPECTED[i]));
        }
        ByteBuffer head = ByteBuffer.wrap(fixture);
        int pw = head.getInt();
        int ph = head.getInt();
        if (pw <= 0 || ph <= 0
                || (long) pw * ph * 3 != FIXTURE_BYTES - 8 - FIXTURE_TRAILER) {
            throw new IllegalArgumentException("fixture header is malformed");
        }
        cases.add(new Case("posectl", Arrays.copyOfRange(fixture, 8, 8 + pw * ph * 3),
                pw, ph, POSE_EXPECTED));
        cases.add(new Case("blackctl", new byte[CASE_BYTES], W, H, BLACK_EXPECTED));
        return replay(wallsDigest, fixtureDigest, cases, detector);
    }

    static Map<String, String> replay(String wallsDigest, String fixtureDigest,
            List<Case> cases, PosePipeline.Net detector) {
        if (detector == null) {
            throw new IllegalArgumentException("detector must be non-null");
        }
        if (cases == null || cases.isEmpty()) {
            throw new IllegalArgumentException("cases must be non-empty");
        }
        PosePipeline.Net lmk = in -> {
            throw new IllegalStateException("landmark network must not run");
        };
        Map<String, String> perCase = new LinkedHashMap<>();
        Set<String> seen = new HashSet<>();
        int index = 0;
        int pass = 0;
        int fail = 0;
        int mismatch = 0;
        int calls = 0;
        double worst = 0.0;
        String worstAt = "none";
        long total = 0L;
        long slowest = 0L;

        for (Case c : cases) {
            checkId(c.id);
            if (!seen.add(c.id)) {
                throw new IllegalArgumentException("case ids must be unique");
            }
            String slot = String.format(Locale.ROOT, "%02d", ++index);
            StringBuilder peaks = new StringBuilder();
            StringBuilder failures = new StringBuilder();
            for (int i = 0; i < ANGLES.length; i++) {
                int angle = ANGLES[i];
                boolean swap = angle == 90 || angle == 270;
                // Input creation and byte checks are outside the detector timer.
                byte[] input = CropReplay.pack(c.rgb, c.w, c.h, angle);
                Probe probe = new Probe(detector);
                long t0 = System.nanoTime();
                double peak = observe(input, swap ? c.h : c.w, swap ? c.w : c.h, angle, probe, lmk);
                long dt = System.nanoTime() - t0;
                total += dt;
                slowest = Math.max(slowest, dt);
                calls += probe.calls;

                double delta = Math.abs(peak - c.expected);
                boolean sameSide = detected(peak) == detected(c.expected);
                if (!sameSide) {
                    mismatch++;
                }
                if (sameSide && delta <= TOLERANCE) {
                    pass++;
                } else {
                    fail++;
                    if (failures.length() > 0) {
                        failures.append(';');
                    }
                    failures.append(angle);
                }
                if (delta > worst) {
                    worst = delta;
                    worstAt = c.id + "@" + angle;
                }
                if (i > 0) {
                    peaks.append('|');
                }
                peaks.append(fmt(peak));
            }
            perCase.put("fv_wall_id_" + slot, c.id);
            perCase.put("fv_wall_expected_" + slot, fmt(c.expected));
            perCase.put("fv_wall_peaks_" + slot, peaks.toString());
            perCase.put("fv_wall_failures_" + slot,
                    failures.length() == 0 ? "none" : failures.toString());
        }
        int observations = pass + fail;
        if (calls != observations) {
            throw new IllegalStateException("detector call count does not match observations");
        }

        Map<String, String> r = new LinkedHashMap<>();
        r.put("fv_wall_status", fail == 0 ? "pass" : "fail");
        r.put("fv_wall_walls_sha256", wallsDigest);
        r.put("fv_wall_fixture_sha256", fixtureDigest);
        r.put("fv_wall_cases", Integer.toString(cases.size()));
        r.put("fv_wall_observations", Integer.toString(observations));
        r.put("fv_wall_crop_checks", Integer.toString(observations));
        r.put("fv_wall_detector_calls", Integer.toString(calls));
        r.put("fv_wall_orientations", "0|90|180|270");
        r.put("fv_wall_pass_count", Integer.toString(pass));
        r.put("fv_wall_fail_count", Integer.toString(fail));
        r.put("fv_wall_threshold_mismatch", Integer.toString(mismatch));
        r.put("fv_wall_delta_max", fmt(worst));
        r.put("fv_wall_delta_max_at", worstAt);
        r.put("fv_wall_latency_total_ms", ms(total));
        r.put("fv_wall_latency_mean_ms", ms(total / observations));
        r.put("fv_wall_latency_max_ms", ms(slowest));
        r.put("fv_wall_per_case_keys", "fv_wall_{id,expected,peaks,failures}_NN");
        r.putAll(perCase);
        for (Map.Entry<String, String> e : r.entrySet()) {
            if (e.getKey().length() > MAX_KEY || e.getValue().length() > MAX_VALUE) {
                throw new IllegalStateException("report field exceeds the ProbeRunner cap");
            }
        }
        return Collections.unmodifiableMap(r);
    }

    private static double observe(byte[] rgb, int w, int h, int angle, Probe probe,
            PosePipeline.Net lmk) {
        try {
            PosePipeline.detect(rgb, w, h, angle, probe, lmk);
        } catch (Peak p) {
            return p.score;
        }
        throw new IllegalStateException("detector probe did not run");
    }

    /** Inclusive MediaPipe detector gate, distinct from pose presence. */
    static boolean detected(double peak) {
        return peak >= THRESHOLD;
    }

    /** Bounds a case id so every derived key and value stays well under the report caps. */
    static void checkId(String id) {
        if (id == null || id.isEmpty() || id.length() > MAX_ID) {
            throw new IllegalArgumentException("case id has an unexpected length");
        }
        for (int i = 0; i < id.length(); i++) {
            char c = id.charAt(i);
            if ((c < 'a' || c > 'z') && (c < '0' || c > '9')) {
                throw new IllegalArgumentException("case id has unexpected characters");
            }
        }
    }

    static double peakSigmoid(float[] boxes, float[] scores) {
        checkTensor(boxes, PosePipeline.NUM_BOXES * PosePipeline.NUM_COORDS);
        checkTensor(scores, PosePipeline.NUM_BOXES);
        double peak = 0.0;
        for (float s : scores) {
            double v = Math.max(-100.0, Math.min(100.0, s));
            double p = 1.0 / (1.0 + Math.exp(-v));
            if (p > peak) {
                peak = p;
            }
        }
        return peak;
    }

    private static void checkTensor(float[] tensor, int size) {
        if (tensor == null || tensor.length != size) {
            throw new IllegalStateException("malformed detector output");
        }
        for (float v : tensor) {
            if (!Float.isFinite(v)) {
                throw new IllegalStateException("non-finite detector output");
            }
        }
    }

    static String verify(byte[] data, String pin, String what) {
        if (pin == null || pin.length() != 64) {
            throw new IllegalArgumentException(what + " digest pin is malformed");
        }
        for (int i = 0; i < 64; i++) {
            char c = pin.charAt(i);
            if ((c < '0' || c > '9') && (c < 'a' || c > 'f')) {
                throw new IllegalArgumentException(what + " digest pin is malformed");
            }
        }
        String actual = sha256(data);
        if (!actual.equals(pin)) {
            throw new IllegalArgumentException(what + " digest does not match the pinned value");
        }
        return actual;
    }

    static String sha256(byte[] data) {
        byte[] digest;
        try {
            digest = MessageDigest.getInstance("SHA-256").digest(data);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("sha-256 is unavailable");
        }
        StringBuilder sb = new StringBuilder(64);
        for (byte b : digest) {
            sb.append(Character.forDigit((b >> 4) & 0xF, 16));
            sb.append(Character.forDigit(b & 0xF, 16));
        }
        return sb.toString();
    }

    private static String fmt(double v) {
        return String.format(Locale.ROOT, "%.6f", v);
    }

    private static String ms(long nanos) {
        return String.format(Locale.ROOT, "%.3f", nanos / 1.0e6);
    }
}
