package ai.fashionvision.inferenceprobe;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.PrintStream;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;

/**
 * G3 host harness for PoseCheck: real inference, no local runtime.
 *
 * <p>Reads the fixed local fixture, hands PoseCheck two Net implementations that
 * forward raw fp32 tensors to the parent process over stdout, and reads the
 * answers back from stdin. stdout carries the binary protocol and nothing else;
 * stderr carries ASCII lines and nothing else. This class launches no
 * subprocess, opens no socket, writes no file and never dumps a tensor: the
 * tensors exist only in memory and in the ephemeral pipes.
 *
 * <p>Diagnostic XY link check only. No sizing, height, depth, pose readiness,
 * capture or persistence is implied by anything here. PoseCheck owns the
 * fixture digest, the reference comparison and the pass/fail decision; this
 * class only transports tensors and reports what PoseCheck returned.
 *
 * <p>Frames are big-endian. Request: tag byte ('D' detector, 'L' landmark),
 * int32 element count, count fp32 values. Response: the same tag byte, int32
 * array count, then per array an int32 element count and that many fp32 values.
 * The final frame is tag 'X' with a zero count. Any tag, count or length that
 * does not match the contract, and any early EOF, aborts with a nonzero exit.
 */
public final class PoseHost {

    private static final Path FIXTURE = Path.of("tmp", "fv215", "pose.bin");

    private static final byte TAG_DETECTOR = (byte) 'D';
    private static final byte TAG_LANDMARK = (byte) 'L';
    private static final byte TAG_DONE = (byte) 'X';

    private static final int DET_INPUT = 224 * 224 * 3;
    private static final int LMK_INPUT = 256 * 256 * 3;
    private static final int[] DET_OUTPUT = {2254 * 12, 2254};
    private static final int[] LMK_OUTPUT = {39 * 5, 1, 64 * 64 * 39};

    /** Four rotated fixture frames plus one blank frame. */
    private static final int DET_CALLS = 5;
    /** Four rotated fixture frames; the blank frame must never reach the ROI. */
    private static final int LMK_CALLS = 4;

    private static final int BUFFER = 1 << 16;
    private static final int MAX_TEXT = 400;

    private PoseHost() {
    }

    public static void main(String[] args) {
        int status = 1;
        try {
            if (args.length != 0) {
                throw new IllegalArgumentException("PoseHost accepts no arguments");
            }
            byte[] fixture = Files.readAllBytes(FIXTURE);
            Link link = new Link(System.in, System.out);
            Map<String, String> report =
                    PoseCheck.run(fixture, link.detector(), link.landmark());
            link.finish();
            emit(report);
            status = 0;
        } catch (Throwable failure) {
            System.err.println("FV-ERR " + describe(failure));
            System.err.flush();
        }
        System.exit(status);
    }

    /** Prints the aggregate map, one sorted ASCII field per line, on stderr. */
    private static void emit(Map<String, String> report) {
        if (report == null || report.isEmpty()) {
            throw new IllegalStateException("PoseCheck returned no aggregate fields");
        }
        PrintStream err = System.err;
        for (Map.Entry<String, String> field : new TreeMap<>(report).entrySet()) {
            err.println("FV-AGG " + ascii(field.getKey()) + "=" + ascii(field.getValue()));
        }
        err.flush();
    }

    /** Single-line, bounded, ASCII-only failure text; no stack trace, no data. */
    private static String describe(Throwable failure) {
        Throwable cause = failure.getCause();
        String tail = cause == null ? "" : " (cause " + cause.getClass().getName() + ")";
        return failure.getClass().getName() + ": " + ascii(String.valueOf(failure.getMessage())) + tail;
    }

    private static String ascii(String value) {
        if (value == null) {
            throw new IllegalStateException("aggregate field is null");
        }
        StringBuilder out = new StringBuilder(Math.min(value.length(), MAX_TEXT));
        for (int i = 0; i < value.length() && out.length() < MAX_TEXT; i++) {
            char c = value.charAt(i);
            out.append(c >= 0x20 && c < 0x7F ? c : '?');
        }
        return out.toString();
    }

    /**
     * The two Net endpoints and the strict framing they share.
     *
     * <p>Protocol and transport faults are reported as UncheckedIOException so
     * they stay distinguishable from the IllegalStateException that
     * PosePipeline raises for ambiguity, weak presence or malformed outputs.
     * Response values are passed through unmodified, including non-finite ones,
     * so the pipeline's own guards remain the thing under test.
     */
    private static final class Link {

        private final DataInputStream in;
        private final DataOutputStream out;
        private int detectorCalls;
        private int landmarkCalls;
        private boolean closed;

        Link(InputStream source, OutputStream sink) {
            this.in = new DataInputStream(new BufferedInputStream(source, BUFFER));
            this.out = new DataOutputStream(new BufferedOutputStream(sink, BUFFER));
        }

        PosePipeline.Net detector() {
            return input -> {
                detectorCalls++;
                if (detectorCalls > DET_CALLS) {
                    throw fault("detector call budget of " + DET_CALLS + " exceeded");
                }
                return call(TAG_DETECTOR, input, DET_INPUT, DET_OUTPUT);
            };
        }

        PosePipeline.Net landmark() {
            return input -> {
                landmarkCalls++;
                if (landmarkCalls > LMK_CALLS) {
                    throw fault("landmark call budget of " + LMK_CALLS + " exceeded");
                }
                return call(TAG_LANDMARK, input, LMK_INPUT, LMK_OUTPUT);
            };
        }

        /** Verifies the exact call counts, then sends the terminating frame. */
        void finish() {
            if (detectorCalls != DET_CALLS || landmarkCalls != LMK_CALLS) {
                throw new IllegalStateException(
                        "expected " + DET_CALLS + " detector and " + LMK_CALLS
                                + " landmark calls, saw " + detectorCalls + " and "
                                + landmarkCalls);
            }
            try {
                out.writeByte(TAG_DONE);
                out.writeInt(0);
                out.flush();
            } catch (IOException failure) {
                closed = true;
                throw new UncheckedIOException(failure);
            }
            closed = true;
        }

        private float[][] call(byte tag, float[] input, int expected, int[] sizes) {
            if (closed) {
                throw fault("link already closed");
            }
            if (input == null || input.length != expected) {
                throw fault("input length " + (input == null ? -1 : input.length)
                        + ", expected " + expected);
            }
            try {
                writeRequest(tag, input);
                byte echo = in.readByte();
                if (echo != tag) {
                    throw new IOException("response tag " + (char) echo
                            + " does not match request tag " + (char) tag);
                }
                int arrays = in.readInt();
                if (arrays != sizes.length) {
                    throw new IOException("response declares " + arrays
                            + " arrays, expected " + sizes.length);
                }
                float[][] result = new float[arrays][];
                for (int i = 0; i < arrays; i++) {
                    int length = in.readInt();
                    if (length != sizes[i]) {
                        throw new IOException("response array " + i + " declares "
                                + length + " floats, expected " + sizes[i]);
                    }
                    byte[] raw = new byte[Math.multiplyExact(length, 4)];
                    in.readFully(raw);
                    float[] values = new float[length];
                    ByteBuffer.wrap(raw).order(ByteOrder.BIG_ENDIAN)
                            .asFloatBuffer().get(values);
                    result[i] = values;
                }
                return result;
            } catch (IOException failure) {
                closed = true;
                throw new UncheckedIOException(failure);
            }
        }

        private void writeRequest(byte tag, float[] input) throws IOException {
            byte[] raw = new byte[Math.multiplyExact(input.length, 4)];
            ByteBuffer.wrap(raw).order(ByteOrder.BIG_ENDIAN).asFloatBuffer().put(input);
            out.writeByte(tag);
            out.writeInt(input.length);
            out.write(raw);
            out.flush();
        }

        private UncheckedIOException fault(String message) {
            closed = true;
            return new UncheckedIOException(new IOException(message));
        }
    }
}
