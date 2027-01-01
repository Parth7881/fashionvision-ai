package ai.fashionvision.inferenceprobe;

import android.content.res.AssetManager;

import org.tensorflow.lite.Interpreter;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.Buffer;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Map;

/**
 * Bounded empty-scene session for the G3 link probe. It opens the two pinned
 * CPU interpreters once, proves the new RGBA packing path on the approved
 * public fixture, and then answers exactly one question per frame: did the
 * rear camera see nothing?
 *
 * Order is fixed and fails closed. Every asset is SHA-256 verified before it
 * is used. The fixture digest is checked here before any decode and again
 * inside PoseCheck.run after the padded RGBA round trip, so a lossy or
 * mis-strided packer cannot pass. Only after the full positive self-check
 * (four corrections plus the black-frame rejection) does open() return, so
 * the caller may open the camera only on a proven path.
 *
 * In empty-wall mode live frames reach the detector only. The landmark Net handed to
 * PosePipeline.detect is a guard that records a trip flag and throws, and the
 * flag is re-checked after the call, so a positive cannot produce landmarks
 * even if the throw were swallowed upstream. By the fixed detect contract
 * only null means no raw positive; anything else, any guard trip and any
 * error close the session.
 *
 * A separate explicit board mode permits inference on a registered synthetic display
 * and returns diagnostic spans in pixels. In empty-wall mode
 * no pixels, coordinates, identifiers or upstream exception text leave this
 * class: messages are fixed neutral printable ASCII. Frames are never stored
 * and the fixture buffers are wiped as soon as the self-check is done.
 *
 * Scope limit: an engineering empty-scene negative on one device and one
 * fixture. It states nothing about pose quality, readiness, framing, depth,
 * height or any body measurement, and it does not generalise.
 *
 * Threading: open(), checkEmpty() and close() are serialized and must run off
 * the main thread. The bound interpreter IO buffers are reused and are not
 * thread safe.
 */
final class EmptySession implements AutoCloseable {

    /** Fixed generated asset paths; nothing else is ever read. */
    private static final String DETECTOR_ASSET = "models/pose_detector.tflite";
    private static final String LANDMARK_ASSET = "models/pose_landmarks_detector.tflite";
    /**
     * CONFIRM BEFORE BUILD: this must be the same generated pose.bin asset path
     * ProbeRunner already uses. The supplied ProbeRunner extract was truncated
     * immediately above its fixture constant, so the path below is an
     * assumption, not evidence. The digest gate makes a wrong path fail closed
     * rather than run on the wrong bytes.
     */
    private static final String FIXTURE_ASSET = "pose.bin";

    /** Same pins as ProbeRunner; compared case-insensitively. */
    private static final String DETECTOR_SHA256 =
            "46837EB883E6EC75B52C5F5FF6A9B78BD35E66C13F95E8C3566C582D146CB1D9";
    private static final String LANDMARK_SHA256 =
            "AD6CFD3C903EB31A4EE788B809E45ECF9FA69923B69B9F3F2D9AE616FF433E58";

    private static final int HEADER_BYTES = 8;
    private static final int REFERENCE_BYTES = 33 * 2 * 8;
    private static final int FIXTURE_BYTES = 2001536;
    private static final int FIXTURE_WIDTH = 1000;
    private static final int FIXTURE_HEIGHT = 667;
    private static final int MAX_MODEL_BYTES = 32 * 1024 * 1024;
    private static final int MAX_EDGE = 4096;
    private static final int MAX_PIXELS = 3000000;
    private static final int RGBA_PIXEL_STRIDE = 4;
    /** Non-zero row padding plus a tail guard, so a stride or extent bug shows. */
    private static final int ROW_PAD_BYTES = 64;
    private static final int TAIL_GUARD_BYTES = 64;
    private static final byte PAD_FILL = (byte) 0xA5;

    private Interpreter detector;
    private Interpreter landmark;
    private PosePipeline.Net detectorNet;
    private DisplayBoard board;
    private FieldTrial field;
    private boolean closed;

    private EmptySession() {
    }

    /**
     * Verifies both models and the fixture, opens both CPU interpreters and
     * runs the full positive PoseCheck over a fixture that has been round
     * tripped through the exact new RGBA packer. Returns a session that holds
     * both interpreters open; throws and leaves nothing open on any failure.
     */
    static EmptySession open(AssetManager assets) throws Exception {
        return open(assets,false);
    }

    static EmptySession open(AssetManager assets,boolean boardOnly) throws Exception {
        return open(assets, boardOnly, false, false);
    }

    static EmptySession open(AssetManager assets,boolean boardOnly,boolean rigid,boolean body) throws Exception {
        return open(assets,boardOnly,rigid,body,false);
    }

    static EmptySession open(AssetManager assets,boolean boardOnly,boolean rigid,boolean body,boolean outline) throws Exception {
        if(outline && !body) throw new IllegalArgumentException("mode");
        if ((boardOnly && (rigid || body)) || (rigid && body)
                || (body && !ai.fashionvision.linkprobe.BuildConfig.SUPERVISED_TRIAL))
            throw new IllegalArgumentException("mode");
        if (assets == null) {
            throw new IllegalArgumentException("fv_empty: asset manager is missing");
        }
        EmptySession session = new EmptySession();
        byte[] detectorModel = null;
        byte[] landmarkModel = null;
        byte[] fixture = null;
        byte[] roundTrip = null;
        boolean ready = false;
        try {
            detectorModel = readAsset(assets, DETECTOR_ASSET, MAX_MODEL_BYTES);
            requireDigest(detectorModel, DETECTOR_SHA256, "detector model");
            landmarkModel = readAsset(assets, LANDMARK_ASSET, MAX_MODEL_BYTES);
            requireDigest(landmarkModel, LANDMARK_SHA256, "landmark model");

            fixture = readAsset(assets, FIXTURE_ASSET, FIXTURE_BYTES);
            // Digest gate before any decode or pixel allocation.
            requireDigest(fixture, PoseCheck.FIXTURE_SHA256, "fixture");
            requireFixtureShape(fixture);

            // Padded synthetic RGBA built from the public RGB region, repacked
            // by FrameRgb, written back over the pixel region only.
            roundTrip = roundTripThroughPacker(fixture);

            session.detector = LinkedRunner.open(detectorModel);
            session.landmark = LinkedRunner.open(landmarkModel);
            LinkedRunner.Bound det = new LinkedRunner.Bound(
                    session.detector,
                    LinkedRunner.DETECTOR_INPUT,
                    LinkedRunner.DETECTOR_OUTPUTS,
                    LinkedRunner.DETECTOR_RETURNED);
            LinkedRunner.Bound lmk = new LinkedRunner.Bound(
                    session.landmark,
                    LinkedRunner.LANDMARK_INPUT,
                    LinkedRunner.LANDMARK_OUTPUTS,
                    LinkedRunner.LANDMARK_RETURNED);

            // Re-verifies the digest of the round tripped bytes, runs all four
            // corrections and requires the black frame to stay negative.
            Map<String, String> report = PoseCheck.run(roundTrip, det, lmk);
            requireSelfCheck(report);

            session.detectorNet = det;
            if (boardOnly) {
                if (!org.opencv.android.OpenCVLoader.initLocal()) throw new IllegalStateException("opencv");
                // The empty-scene fixture only requests landmarks. Outline projection
                // additionally requires the fourth output (256 x 256 mask logits).
                session.board = new DisplayBoard(det,new LinkedRunner.Bound(
                        session.landmark, LinkedRunner.LANDMARK_INPUT,
                        LinkedRunner.LANDMARK_OUTPUTS,4));
            }
            if (rigid || body) {
                session.field = new FieldTrial(rigid,det,rigid ? null : new LinkedRunner.Bound(
                        session.landmark, LinkedRunner.LANDMARK_INPUT, LinkedRunner.LANDMARK_OUTPUTS,4));
                if(outline) session.field.outlineOnly();
            }
            ready = true;
            return session;
        } catch (Exception e) {
            throw neutral(e);
        } finally {
            if (!ready) {
                session.close();
            }
            wipe(detectorModel);
            wipe(landmarkModel);
            wipe(fixture);
            wipe(roundTrip);
        }
    }

    /**
     * One empty-scene frame. Returns normally only when the detector reported
     * no raw positive. Any positive, any guard trip and any error throw and
     * close the session, so the caller can only tear down.
     */
    synchronized void checkEmpty(byte[] rgb, int w, int h, int clockwise) {
        if (board!=null || field!=null) throw new IllegalStateException("mode");
        boolean accepted = false;
        try {
            if (closed || detectorNet == null) {
                throw new StopReason.Stop(StopReason.SESSION_CLOSED);
            }
            if (rgb == null) {
                throw new StopReason.BadFrame(StopReason.FRAME_FORMAT);
            }
            if (w < 1 || h < 1 || w > MAX_EDGE || h > MAX_EDGE) {
                throw new StopReason.BadFrame(StopReason.FRAME_FORMAT);
            }
            long pixels = (long) w * (long) h;
            if (pixels > (long) MAX_PIXELS) {
                throw new StopReason.BadFrame(StopReason.FRAME_FORMAT);
            }
            if ((long) rgb.length != pixels * 3L) {
                throw new StopReason.BadFrame(StopReason.FRAME_FORMAT);
            }
            if (clockwise != 0 && clockwise != 90 && clockwise != 180 && clockwise != 270) {
                throw new StopReason.BadFrame(StopReason.FRAME_FORMAT);
            }

            LandmarkGuard guard = new LandmarkGuard();
            double[][] result;
            try {
                result = PosePipeline.detect(rgb, w, h, clockwise, detectorNet, guard);
            } catch (GuardTripped e) {
                throw new StopReason.Stop(StopReason.DETECTION_GUARD);
            } catch (StopReason.Stop e) {
                throw e;
            } catch (RuntimeException e) {
                // Classified by type only; no upstream message, cause or type name is kept.
                throw new StopReason.Stop(StopReason.INFERENCE_FAILED);
            }
            // Checked even if the throw above were swallowed upstream.
            if (guard.tripped()) {
                throw new StopReason.Stop(StopReason.DETECTION_GUARD);
            }
            if (result != null) {
                throw new StopReason.Stop(StopReason.DETECTION_RESULT);
            }
            accepted = true;
        } finally {
            if (!accepted) {
                close();
            }
        }
    }

    /** Idempotent; safe from any state and never throws. */
    @Override
    public synchronized void close() {
        closed = true;
        if (board!=null) board.close();
        board=null;
        if (field!=null) field.close();
        field=null;
        detectorNet = null;
        Interpreter live = landmark;
        landmark = null;
        Interpreter det = detector;
        detector = null;
        if (live != null) {
            try {
                live.close();
            } catch (RuntimeException ignored) {
                // Teardown stays silent: no raw exception text is retained.
            }
        }
        if (det != null) {
            try {
                det.close();
            } catch (RuntimeException ignored) {
                // As above.
            }
        }
    }

    synchronized FieldTrial field() {
        if (closed || field==null) throw new IllegalStateException("mode");
        return field;
    }

    synchronized DisplayBoard display() {
        if (closed || board==null) throw new IllegalStateException("mode");
        return board;
    }

    /**
     * Builds a padded synthetic RGBA frame from the fixture pixel region, runs
     * it through FrameRgb.pack and writes the packed RGB back over the pixel
     * region only. Header and reference bytes are untouched, so PoseCheck.run
     * re-verifying the pinned digest is a byte-exact test of the packer.
     */
    private static byte[] roundTripThroughPacker(byte[] fixture) {
        final int w = FIXTURE_WIDTH;
        final int h = FIXTURE_HEIGHT;
        final int rowStride = w * RGBA_PIXEL_STRIDE + ROW_PAD_BYTES;
        final int extent = rowStride * h;
        final int pixelBytes = w * h * 3;

        byte[] padded = new byte[extent + TAIL_GUARD_BYTES];
        Arrays.fill(padded, PAD_FILL);
        int from = HEADER_BYTES;
        for (int y = 0; y < h; y++) {
            int rowBase = y * rowStride;
            for (int x = 0; x < w; x++) {
                int at = rowBase + x * RGBA_PIXEL_STRIDE;
                padded[at] = fixture[from];
                padded[at + 1] = fixture[from + 1];
                padded[at + 2] = fixture[from + 2];
                padded[at + 3] = (byte) 0xFF;
                from += 3;
            }
        }

        ByteBuffer src = ByteBuffer.allocateDirect(padded.length).order(ByteOrder.nativeOrder());
        src.put(padded);
        ((Buffer) src).clear();
        ((Buffer) src).limit(extent);
        int position = src.position();
        int limit = src.limit();

        // No rotation here: the round trip must reproduce the upright fixture.
        byte[] packed = FrameRgb.pack(src, w, h, rowStride, RGBA_PIXEL_STRIDE, 0, 0, w, h, 0);

        if (src.position() != position || src.limit() != limit) {
            throw new IllegalStateException("fv_empty: packer moved the source buffer");
        }
        ((Buffer) src).limit(src.capacity());
        for (int i = extent; i < src.capacity(); i++) {
            if (src.get(i) != PAD_FILL) {
                throw new IllegalStateException("fv_empty: packer wrote past the frame extent");
            }
        }
        if (packed == null || packed.length != pixelBytes) {
            throw new IllegalStateException("fv_empty: packed frame size is wrong");
        }

        byte[] roundTrip = fixture.clone();
        System.arraycopy(packed, 0, roundTrip, HEADER_BYTES, pixelBytes);
        wipe(packed);
        wipe(padded);
        return roundTrip;
    }

    private static void requireFixtureShape(byte[] fixture) {
        if (fixture.length != FIXTURE_BYTES) {
            throw new IllegalStateException("fv_empty: fixture size is not the pinned size");
        }
        ByteBuffer head = ByteBuffer.wrap(fixture, 0, HEADER_BYTES).order(ByteOrder.BIG_ENDIAN);
        int w = head.getInt();
        int h = head.getInt();
        if (w != FIXTURE_WIDTH || h != FIXTURE_HEIGHT) {
            throw new IllegalStateException("fv_empty: fixture header is not the pinned size");
        }
        if (w > MAX_EDGE || h > MAX_EDGE || (long) w * (long) h > (long) MAX_PIXELS) {
            throw new IllegalStateException("fv_empty: fixture is above the packer bounds");
        }
        long expected = (long) HEADER_BYTES + (long) w * (long) h * 3L + (long) REFERENCE_BYTES;
        if (expected != (long) FIXTURE_BYTES) {
            throw new IllegalStateException("fv_empty: fixture layout does not match its header");
        }
    }

    private static void requireSelfCheck(Map<String, String> report) {
        if (report == null
                || !"pass".equals(report.get("fv_link_status"))
                || !"true".equals(report.get("fv_link_black_no_positive"))
                || !PoseCheck.FIXTURE_SHA256.equals(report.get("fv_link_fixture_sha256"))) {
            throw new IllegalStateException("fv_empty: self-check did not pass");
        }
    }

    private static byte[] readAsset(AssetManager assets, String path, int maxBytes) throws IOException {
        InputStream in = assets.open(path, AssetManager.ACCESS_STREAMING);
        try {
            ByteArrayOutputStream out = new ByteArrayOutputStream(Math.min(maxBytes, 1 << 20));
            byte[] chunk = new byte[8192];
            long total = 0L;
            int read;
            while ((read = in.read(chunk)) != -1) {
                if (read == 0) {
                    continue;
                }
                total += read;
                if (total > (long) maxBytes) {
                    throw new IOException("fv_empty: asset is larger than its pinned bound");
                }
                out.write(chunk, 0, read);
            }
            wipe(chunk);
            if (total == 0L) {
                throw new IOException("fv_empty: asset is empty");
            }
            return out.toByteArray();
        } finally {
            in.close();
        }
    }

    private static void requireDigest(byte[] data, String pinned, String what) {
        if (pinned == null || pinned.length() != 64) {
            throw new IllegalStateException("fv_empty: a digest pin is not configured");
        }
        if (!pinned.equalsIgnoreCase(sha256Hex(data))) {
            throw new IllegalStateException("fv_empty: " + what + " digest mismatch");
        }
    }

    private static String sha256Hex(byte[] data) {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("fv_empty: SHA-256 is unavailable");
        }
        byte[] out = digest.digest(data);
        StringBuilder sb = new StringBuilder(out.length * 2);
        for (int i = 0; i < out.length; i++) {
            sb.append(Character.forDigit((out[i] >> 4) & 0x0F, 16));
            sb.append(Character.forDigit(out[i] & 0x0F, 16));
        }
        return sb.toString();
    }

    /**
     * Keeps the known-safe fv_empty / fv_link text and drops everything else to
     * a type name, so no upstream message, path or value can escape. The cause
     * is deliberately not attached.
     */
    private static RuntimeException neutral(Exception e) {
        String message = e.getMessage();
        if (message != null && (message.startsWith("fv_empty:") || message.startsWith("fv_link:"))) {
            return new IllegalStateException(message);
        }
        return new IllegalStateException(
                "fv_empty: session open failed (" + e.getClass().getSimpleName() + ")");
    }

    private static void wipe(byte[] data) {
        if (data != null) {
            Arrays.fill(data, (byte) 0);
        }
    }

    /**
     * Stands in for the landmark network on live frames. It computes nothing:
     * it records the attempt and throws an Error, which is far less likely to
     * be swallowed by an upstream catch of RuntimeException.
     */
    private static final class LandmarkGuard implements PosePipeline.Net {

        private volatile boolean tripped;

        @Override
        public float[][] infer(float[] values) {
            tripped = true;
            throw new GuardTripped();
        }

        boolean tripped() {
            return tripped;
        }
    }

    /** No stack trace and no suppression: nothing to retain or print. */
    private static final class GuardTripped extends Error {

        private static final long serialVersionUID = 1L;

        GuardTripped() {
            super("fv_empty: landmark stage is blocked on live frames", null, false, false);
        }
    }
}
