package ai.fashionvision.inferenceprobe;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;

import org.tensorflow.lite.DataType;
import org.tensorflow.lite.Interpreter;
import org.tensorflow.lite.Tensor;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;

/**
 * Local checks on the CPU LiteRT runtime. Stage 1 loads each pinned raw
 * flatbuffer one at a time and runs deterministic synthetic constant forward
 * passes with no postprocessing and no decoding. Stage 2 re-verifies both
 * assets, opens them together and runs the linked detector plus landmarks
 * check on one pinned local fixture, comparing XY only against an independent
 * reference. Outline and wall replays follow. No camera, no network,
 * no files written, no sizing claim, no tensor values reported.
 */
final class ProbeRunner {

    static final int WARMUP_PASSES = 1;
    static final int TIMED_PASSES = 10;
    static final float INPUT_A = 0.0f;
    static final float INPUT_B = 0.5f;
    static final float CHANGE_EPSILON = 1.0e-6f;

    /** Hashes are re-checked at runtime; the build pins the same values. */
    private static final List<ModelAsset> MODELS = Arrays.asList(
            new ModelAsset(
                    "detector",
                    "models/pose_detector.tflite",
                    "46837EB883E6EC75B52C5F5FF6A9B78BD35E66C13F95E8C3566C582D146CB1D9"),
            new ModelAsset(
                    "landmarks",
                    "models/pose_landmarks_detector.tflite",
                    "AD6CFD3C903EB31A4EE788B809E45ECF9FA69923B69B9F3F2D9AE616FF433E58"));

    /** Local-only fixture: int32 big-endian w/h, RGB bytes, 66 float64 reference XY. */
    private static final String FIXTURE_ASSET = "pose.bin";

    /** Debug-only synthetic wall input; the build pins the same digest. */
    private static final String WALLS_ASSET = "walls.bin";
    static final String WALLS_SHA256 =
            "75baa46754fbd45b5c96bb764d7e981ecb4019abf656e9082bb840684d6e3646";

    private ProbeRunner() {
    }

    static ProbeReport run(Context context) throws ProbeException {
        ProbeReport report = ProbeReport.success();
        report.line("G3 debug probe: bundled LiteRT raw flatbuffers, CPU only, zero permissions."
                + " Stage 1 runs each model alone on synthetic constant input. Stage 2 links detector and"
                + " landmarks on one pinned local fixture and compares XY only against an independent"
                + " reference. No camera, no network, no sizing, no measurement claim.");

        int requested = guard("permissions", new Callable<Integer>() {
            @Override
            public Integer call() throws Exception {
                return requestedPermissionCount(context);
            }
        });
        if (requested != 0) {
            throw new ProbeException("permissions",
                    "apk requests " + requested + " permission(s); the probe requires 0");
        }
        report.put("fv_requested_permissions", requested);
        report.line("permissions: 0 requested (asserted at runtime)");

        int checked = 0;
        for (ModelAsset model : MODELS) {
            probeOne(context, model, report);
            checked++;
        }

        report.put("fv_models_checked", checked);
        report.put("fv_warmup_passes_per_model", WARMUP_PASSES);
        report.put("fv_timed_passes_per_model", TIMED_PASSES);
        report.line("models checked: " + checked + " (one interpreter open at a time)");

        // Stage 2. Every stage 1 interpreter is closed by now; this stage opens
        // its own pair. Nothing is reported until the linked check returns.
        final byte[] fixture = guard("fixture", new Callable<byte[]>() {
            @Override
            public byte[] call() throws Exception {
                return readAsset(context, FIXTURE_ASSET);
            }
        });
        final byte[] detector = verifiedModelBytes(context, "detector");
        final byte[] landmarks = verifiedModelBytes(context, "landmarks");

        Map<String, String> linked = guard("linked", new Callable<Map<String, String>>() {
            @Override
            public Map<String, String> call() throws Exception {
                return LinkedRunner.check(fixture, detector, landmarks);
            }
        });
        if (linked == null || linked.isEmpty()) {
            throw new ProbeException("linked", "linked check reported no fields");
        }
        for (Map.Entry<String, String> field : linked.entrySet()) {
            String key = TensorValidation.bounded(field.getKey(), ProbeReport.MAX_STAGE);
            report.put(key.startsWith("fv_link_") ? key : "fv_link_" + key,
                    TensorValidation.bounded(field.getValue(), ProbeReport.MAX_DETAIL));
        }
        report.put("fv_link_fields", linked.size());
        report.line("linked detector+landmarks: pinned local fixture only, XY compared against an"
                + " independent reference; " + linked.size() + " aggregate field(s). Not a measurement.");

        // Both interpreters are closed after the outline replay. The subsequent
        // wall replay opens the detector alone. Aggregate metrics only.
        guard("outline", () -> {
            byte[] data = readAsset(context, "outlines.bin");
            String hash = TensorValidation.toHex(MessageDigest.getInstance("SHA-256").digest(data));
            if (!TensorValidation.hashMatches(OutlineReplay.SHA256, hash)) {
                throw new IllegalStateException("outline fixture mismatch");
            }
            try (Interpreter det = LinkedRunner.open(detector);
                 Interpreter lmk = LinkedRunner.open(landmarks)) {
                OutlineReplay.run(data, report,
                        new LinkedRunner.Bound(det, LinkedRunner.DETECTOR_INPUT,
                                LinkedRunner.DETECTOR_OUTPUTS, LinkedRunner.DETECTOR_RETURNED),
                        new LinkedRunner.Bound(lmk, LinkedRunner.LANDMARK_INPUT,
                                LinkedRunner.LANDMARK_OUTPUTS, 4));
            }
            return true;
        });
        final byte[] walls = guard("walls", new Callable<byte[]>() {
            @Override
            public byte[] call() throws Exception {
                return readAsset(context, WALLS_ASSET);
            }
        });
        Map<String, String> wall = guard("wall", new Callable<Map<String, String>>() {
            @Override
            public Map<String, String> call() throws Exception {
                try (Interpreter interpreter = LinkedRunner.open(detector)) {
                    return WallReplay.run(walls, WALLS_SHA256, fixture,
                            new LinkedRunner.Bound(interpreter, LinkedRunner.DETECTOR_INPUT,
                                    LinkedRunner.DETECTOR_OUTPUTS, LinkedRunner.DETECTOR_RETURNED));
                }
            }
        });
        if (wall == null || wall.isEmpty()) {
            throw new ProbeException("wall", "wall replay reported no fields");
        }
        for (Map.Entry<String, String> field : wall.entrySet()) {
            report.put(TensorValidation.bounded(field.getKey(), ProbeReport.MAX_STAGE),
                    TensorValidation.bounded(field.getValue(), ProbeReport.MAX_DETAIL));
        }
        if (!"pass".equals(wall.get("fv_wall_status"))) {
            // Wall fields stay in the report; only the overall verdict flips.
            report.put("fv_probe_status", "fail");
            report.put("fv_failure_stage", "wall");
            report.put("fv_failure_detail", "wall replay mismatch against the Windows reference");
            report.line("wall replay: MISMATCH. Android CPU scores differ from the Windows reference.");
        } else {
            report.line("wall replay: synthetic wall observations matched the Windows reference"
                    + " within the fixed tolerance. Parity only; not an accuracy claim.");
        }
        return report;
    }

    /** Re-reads and re-hashes a pinned asset so stage 2 never inherits stage 1 trust. */
    private static byte[] verifiedModelBytes(final Context context, final String label) throws ProbeException {
        return guard("link_asset:" + label, new Callable<byte[]>() {
            @Override
            public byte[] call() throws Exception {
                for (ModelAsset model : MODELS) {
                    if (!model.label().equals(label)) {
                        continue;
                    }
                    byte[] bytes = readAsset(context, model.assetPath());
                    String hash = TensorValidation.toHex(
                            MessageDigest.getInstance("SHA-256").digest(bytes));
                    if (!TensorValidation.hashMatches(model.sha256(), hash)) {
                        throw new IllegalStateException("pinned SHA-256 mismatch for the bundled asset");
                    }
                    return bytes;
                }
                throw new IllegalStateException("unknown pinned model label");
            }
        });
    }

    private static void probeOne(Context context, ModelAsset model, ProbeReport report) throws ProbeException {
        final String label = model.label();

        final byte[] flatbuffer = guard("asset:" + label, new Callable<byte[]>() {
            @Override
            public byte[] call() throws Exception {
                return readAsset(context, model.assetPath());
            }
        });

        String actualHash = guard("hash:" + label, new Callable<String>() {
            @Override
            public String call() throws Exception {
                return TensorValidation.toHex(MessageDigest.getInstance("SHA-256").digest(flatbuffer));
            }
        });
        if (!TensorValidation.hashMatches(model.sha256(), actualHash)) {
            throw new ProbeException("hash:" + label, "pinned SHA-256 mismatch for the bundled asset");
        }

        final ByteBuffer modelBuffer = ByteBuffer.allocateDirect(flatbuffer.length).order(ByteOrder.nativeOrder());
        modelBuffer.put(flatbuffer);
        modelBuffer.rewind();

        final Interpreter interpreter = guard("load:" + label, new Callable<Interpreter>() {
            @Override
            public Interpreter call() throws Exception {
                Interpreter.Options options = new Interpreter.Options();
                options.setNumThreads(1);
                return new Interpreter(modelBuffer, options);
            }
        });

        try {
            final int inputElements = guard("input_tensor:" + label, new Callable<Integer>() {
                @Override
                public Integer call() throws Exception {
                    Tensor input = interpreter.getInputTensor(0);
                    int elements = TensorValidation.requireSingleFloat32Input(
                            interpreter.getInputTensorCount(),
                            input.dataType() == DataType.FLOAT32,
                            input.shape());
                    if (input.numBytes() != elements * 4) {
                        throw new IllegalArgumentException("input byte size disagrees with its FLOAT32 shape");
                    }
                    return elements;
                }
            });

            final int[] outputElements = guard("output_tensors:" + label, new Callable<int[]>() {
                @Override
                public int[] call() throws Exception {
                    int count = interpreter.getOutputTensorCount();
                    if (count < 1) {
                        throw new IllegalArgumentException("model exposes no output tensors");
                    }
                    int[] sizes = new int[count];
                    for (int i = 0; i < count; i++) {
                        Tensor output = interpreter.getOutputTensor(i);
                        sizes[i] = TensorValidation.requireFloat32Output(
                                i, output.dataType() == DataType.FLOAT32, output.shape());
                        if (output.numBytes() != sizes[i] * 4) {
                            throw new IllegalArgumentException(
                                    "output " + i + " byte size disagrees with its FLOAT32 shape");
                        }
                    }
                    return sizes;
                }
            });

            // Sentinel pass: every output buffer is prefilled with NaN, so an
            // untouched buffer or a non-finite graph cannot look healthy.
            final float[][] outputsA = guard("sentinel_run:" + label, new Callable<float[][]>() {
                @Override
                public float[][] call() throws Exception {
                    return invokeOnce(interpreter, inputElements, INPUT_A, outputElements);
                }
            });
            for (int i = 0; i < outputsA.length; i++) {
                int nonFinite = TensorValidation.countNonFinite(outputsA[i]);
                if (nonFinite != 0) {
                    throw new ProbeException("sentinel_run:" + label,
                            "output " + i + " still holds " + nonFinite + " non-finite element(s) after invoke");
                }
            }

            // Sensitivity pass: a different constant input must change outputs,
            // otherwise the graph ignores its input or returns a fixed bias.
            final float[][] outputsB = guard("sensitivity_run:" + label, new Callable<float[][]>() {
                @Override
                public float[][] call() throws Exception {
                    return invokeOnce(interpreter, inputElements, INPUT_B, outputElements);
                }
            });
            boolean changed = false;
            for (int i = 0; i < outputsB.length; i++) {
                int nonFinite = TensorValidation.countNonFinite(outputsB[i]);
                if (nonFinite != 0) {
                    throw new ProbeException("sensitivity_run:" + label,
                            "output " + i + " non-finite under the second constant input");
                }
                if (TensorValidation.differsBeyond(outputsA[i], outputsB[i], CHANGE_EPSILON)) {
                    changed = true;
                }
            }
            if (!changed) {
                throw new ProbeException("sensitivity_run:" + label,
                        "outputs identical for two different constant inputs");
            }

            long[] samples = guard("latency:" + label, new Callable<long[]>() {
                @Override
                public long[] call() throws Exception {
                    ByteBuffer input = constantInput(inputElements, INPUT_A);
                    Map<Integer, Object> outputs = sentinelOutputs(outputElements);
                    Object[] inputs = new Object[] {input};
                    for (int w = 0; w < WARMUP_PASSES; w++) {
                        rewind(input, outputs);
                        interpreter.runForMultipleInputsOutputs(inputs, outputs);
                    }
                    long[] nanos = new long[TIMED_PASSES];
                    for (int t = 0; t < TIMED_PASSES; t++) {
                        rewind(input, outputs);
                        long started = System.nanoTime();
                        interpreter.runForMultipleInputsOutputs(inputs, outputs);
                        nanos[t] = System.nanoTime() - started;
                    }
                    return nanos;
                }
            });
            LatencyStats stats = LatencyStats.fromNanos(samples);

            int totalOutputElements = 0;
            for (int size : outputElements) {
                totalOutputElements += size;
            }

            report.put("fv_" + label + "_input_elements", inputElements);
            report.put("fv_" + label + "_output_tensors", outputElements.length);
            report.put("fv_" + label + "_output_elements", totalOutputElements);
            report.put("fv_" + label + "_outputs_finite", true);
            report.put("fv_" + label + "_outputs_changed", true);
            report.put("fv_" + label + "_timed_passes", stats.count());
            report.put("fv_" + label + "_latency_ms_min", stats.minMs());
            report.put("fv_" + label + "_latency_ms_p50", stats.medianMs());
            report.put("fv_" + label + "_latency_ms_max", stats.maxMs());
            report.put("fv_" + label + "_latency_ms_mean", stats.meanMs());
            report.line(label + ": inputElements=" + inputElements
                    + " outputTensors=" + outputElements.length
                    + " outputElements=" + totalOutputElements
                    + " " + stats.summary());
        } finally {
            interpreter.close();
        }
    }

    private static float[][] invokeOnce(Interpreter interpreter, int inputElements, float value, int[] outputElements) {
        ByteBuffer input = constantInput(inputElements, value);
        Map<Integer, Object> outputs = sentinelOutputs(outputElements);
        rewind(input, outputs);
        interpreter.runForMultipleInputsOutputs(new Object[] {input}, outputs);

        float[][] read = new float[outputElements.length][];
        for (int i = 0; i < outputElements.length; i++) {
            ByteBuffer buffer = (ByteBuffer) outputs.get(i);
            buffer.rewind();
            float[] values = new float[outputElements[i]];
            buffer.asFloatBuffer().get(values);
            read[i] = values;
        }
        return read;
    }

    private static ByteBuffer constantInput(int elements, float value) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(elements * 4).order(ByteOrder.nativeOrder());
        FloatBuffer floats = buffer.asFloatBuffer();
        for (int i = 0; i < elements; i++) {
            floats.put(value);
        }
        buffer.rewind();
        return buffer;
    }

    private static Map<Integer, Object> sentinelOutputs(int[] outputElements) {
        Map<Integer, Object> outputs = new LinkedHashMap<>();
        for (int i = 0; i < outputElements.length; i++) {
            ByteBuffer buffer = ByteBuffer.allocateDirect(outputElements[i] * 4).order(ByteOrder.nativeOrder());
            FloatBuffer floats = buffer.asFloatBuffer();
            for (int j = 0; j < outputElements[i]; j++) {
                floats.put(Float.NaN);
            }
            buffer.rewind();
            outputs.put(i, buffer);
        }
        return outputs;
    }

    private static void rewind(ByteBuffer input, Map<Integer, Object> outputs) {
        input.rewind();
        for (Object output : outputs.values()) {
            ((ByteBuffer) output).rewind();
        }
    }

    private static byte[] readAsset(Context context, String path) throws Exception {
        InputStream stream = context.getAssets().open(path);
        try {
            ByteArrayOutputStream collected = new ByteArrayOutputStream(1 << 16);
            byte[] chunk = new byte[1 << 16];
            int read;
            while ((read = stream.read(chunk)) != -1) {
                collected.write(chunk, 0, read);
            }
            byte[] bytes = collected.toByteArray();
            if (bytes.length == 0) {
                throw new IllegalStateException("bundled asset is empty");
            }
            return bytes;
        } finally {
            stream.close();
        }
    }

    @SuppressWarnings("deprecation")
    private static int requestedPermissionCount(Context context) throws Exception {
        PackageInfo info = context.getPackageManager()
                .getPackageInfo(context.getPackageName(), PackageManager.GET_PERMISSIONS);
        String[] requested = info.requestedPermissions;
        return requested == null ? 0 : requested.length;
    }

    private static <T> T guard(String stage, Callable<T> body) throws ProbeException {
        try {
            return body.call();
        } catch (ProbeException alreadyStaged) {
            throw alreadyStaged;
        } catch (Throwable failure) {
            throw new ProbeException(stage, describe(failure), failure);
        }
    }

    private static String describe(Throwable failure) {
        String message = failure.getMessage();
        String text = failure.getClass().getSimpleName() + (message == null ? "" : ": " + message);
        return TensorValidation.bounded(text, ProbeReport.MAX_DETAIL);
    }
}
