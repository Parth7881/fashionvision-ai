package ai.fashionvision.inferenceprobe;

import org.tensorflow.lite.DataType;
import org.tensorflow.lite.Interpreter;
import org.tensorflow.lite.Tensor;

import java.nio.Buffer;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Stage 2 adapter. Opens both pinned raw flatbuffers at once on the CPU
 * runtime, one thread each, and exposes them as {@link PosePipeline.Net}.
 * It only moves raw row-major float32 in and out; decoding, geometry and the
 * tolerance policy live in the pure PosePipeline / PoseCheck classes.
 * Failures carry no tensor values, shapes or indices.
 */
final class LinkedRunner {

    static final int[] DETECTOR_INPUT = {1, 224, 224, 3};
    static final int[] LANDMARK_INPUT = {1, 256, 256, 3};
    /** Net order for the detector: [boxes, scores]; both are returned. */
    static final int[] DETECTOR_OUTPUTS = {2254 * 12, 2254};
    static final int DETECTOR_RETURNED = 2;
    /**
     * All five raw landmark tensors, each with a unique element count:
     * [landmarks, presence, heatmap, segmentation, world]. Every one is bound,
     * sentinelled and finite-checked. XY uses three and the outline uses four.
     */
    static final int[] LANDMARK_OUTPUTS = {39 * 5, 1, 64 * 64 * 39, 256 * 256, 39 * 3};
    static final int LANDMARK_RETURNED = 3;

    private LinkedRunner() {
    }

    static Map<String, String> check(byte[] fixture, byte[] detectorModel, byte[] landmarkModel) {
        Interpreter detector = open(detectorModel);
        try {
            Interpreter landmarks = open(landmarkModel);
            try {
                return PoseCheck.run(fixture,
                        new Bound(detector, DETECTOR_INPUT, DETECTOR_OUTPUTS, DETECTOR_RETURNED),
                        new Bound(landmarks, LANDMARK_INPUT, LANDMARK_OUTPUTS, LANDMARK_RETURNED));
            } finally {
                landmarks.close();
            }
        } finally {
            detector.close();
        }
    }

    static Interpreter open(byte[] flatbuffer) {
        if (flatbuffer == null || flatbuffer.length == 0) {
            throw new IllegalArgumentException("linked model bytes missing");
        }
        ByteBuffer model = ByteBuffer.allocateDirect(flatbuffer.length).order(ByteOrder.nativeOrder());
        model.put(flatbuffer);
        ((Buffer) model).rewind();
        Interpreter.Options options = new Interpreter.Options();
        options.setNumThreads(1);
        return new Interpreter(model, options);
    }

    /** Returns the float32 element count of a tensor, or -1 if it is unusable. */
    private static int elements(Tensor tensor) {
        if (tensor.dataType() != DataType.FLOAT32) {
            return -1;
        }
        int[] shape = tensor.shape();
        if (shape == null || shape.length == 0) {
            return -1;
        }
        long total = 1L;
        for (int dimension : shape) {
            if (dimension <= 0) {
                return -1;
            }
            total *= dimension;
            if (total > TensorValidation.MAX_ELEMENTS) {
                return -1;
            }
        }
        return tensor.numBytes() == total * 4L ? (int) total : -1;
    }

    /**
     * Pure slot mapping, no runtime types: each expected element count must
     * match exactly one usable output tensor. Missing, extra, invalid (-1 or
     * non-positive) and ambiguous cases are counted and fail closed with
     * aggregate counts only, so the rule is directly unit-testable.
     */
    static int[] mapOutputSlots(int[] actualElements, int[] expectedSizes) {
        if (actualElements == null || expectedSizes == null || expectedSizes.length == 0) {
            throw new IllegalArgumentException("linked output layout");
        }
        int invalid = 0;
        for (int value : actualElements) {
            if (value <= 0) {
                invalid++;
            }
        }
        for (int size : expectedSizes) {
            if (size <= 0) {
                invalid++;
            }
        }
        int extra = actualElements.length > expectedSizes.length
                ? actualElements.length - expectedSizes.length
                : 0;
        int missing = 0;
        int ambiguous = 0;
        int[] slotTensor = new int[expectedSizes.length];
        for (int slot = 0; slot < expectedSizes.length; slot++) {
            for (int other = 0; other < slot; other++) {
                if (expectedSizes[other] == expectedSizes[slot]) {
                    ambiguous++;
                    break;
                }
            }
            int found = -1;
            int matches = 0;
            for (int tensor = 0; tensor < actualElements.length; tensor++) {
                if (actualElements[tensor] > 0 && actualElements[tensor] == expectedSizes[slot]) {
                    matches++;
                    if (found < 0) {
                        found = tensor;
                    }
                }
            }
            if (matches == 0) {
                missing++;
            } else if (matches > 1) {
                ambiguous++;
            }
            slotTensor[slot] = found;
        }
        if (invalid + extra + missing + ambiguous != 0
                || actualElements.length != expectedSizes.length) {
            throw new IllegalStateException("linked output layout:"
                    + " missing=" + missing + " extra=" + extra
                    + " invalid=" + invalid + " ambiguous=" + ambiguous);
        }
        return slotTensor;
    }

    /** One interpreter bound to reusable native-order direct IO buffers. */
    static final class Bound implements PosePipeline.Net {

        private final Interpreter interpreter;
        private final int inputElements;
        private final ByteBuffer input;
        private final FloatBuffer inputView;
        private final Object[] inputs;
        private final Map<Integer, Object> sink = new LinkedHashMap<>();
        private final ByteBuffer[] outputs;
        private final FloatBuffer[] outputViews;
        private final int[] sizes;
        private final int[] slotTensor;
        private final int returned;

        Bound(Interpreter interpreter, int[] inputShape, int[] expected, int returned) {
            this.interpreter = interpreter;
            this.inputElements = validateInput(interpreter, inputShape);
            this.input = direct(inputElements);
            this.inputView = this.input.asFloatBuffer();
            this.inputs = new Object[] {this.input};
            this.sizes = expected.clone();
            if (returned < 1 || returned > this.sizes.length) {
                throw new IllegalStateException("linked output layout");
            }
            this.returned = returned;
            this.slotTensor = mapBySize(interpreter, this.sizes);
            if (returned == 4 && !Arrays.equals(interpreter.getOutputTensor(slotTensor[3]).shape(),
                    new int[] {1, 256, 256, 1})) {
                throw new IllegalStateException("linked mask layout");
            }
            this.outputs = new ByteBuffer[this.sizes.length];
            this.outputViews = new FloatBuffer[this.sizes.length];
            for (int slot = 0; slot < this.sizes.length; slot++) {
                int tensor = this.slotTensor[slot];
                this.outputs[tensor] = direct(this.sizes[slot]);
                this.outputViews[tensor] = this.outputs[tensor].asFloatBuffer();
            }
            for (int tensor = 0; tensor < this.outputs.length; tensor++) {
                this.sink.put(tensor, this.outputs[tensor]);
            }
        }

        @Override
        public float[][] infer(float[] values) {
            if (values == null || values.length != inputElements) {
                throw new IllegalArgumentException("linked input size");
            }
            for (float value : values) {
                if (Float.isNaN(value) || Float.isInfinite(value)) {
                    throw new IllegalArgumentException("linked input values");
                }
            }
            ((Buffer) inputView).clear();
            inputView.put(values);
            ((Buffer) input).rewind();

            // NaN sentinel: an untouched buffer cannot be mistaken for a result.
            for (int tensor = 0; tensor < outputs.length; tensor++) {
                FloatBuffer view = outputViews[tensor];
                ((Buffer) view).clear();
                int count = view.capacity();
                for (int i = 0; i < count; i++) {
                    view.put(Float.NaN);
                }
                ((Buffer) outputs[tensor]).rewind();
            }

            interpreter.runForMultipleInputsOutputs(inputs, sink);

            // Every bound tensor is read and finite-checked, including the
            // landmark segmentation and world tensors; only the first returned
            // slots are handed to PosePipeline.
            float[][] result = new float[returned][];
            for (int slot = 0; slot < sizes.length; slot++) {
                FloatBuffer view = outputViews[slotTensor[slot]];
                ((Buffer) view).clear();
                float[] data = new float[sizes[slot]];
                view.get(data);
                for (float value : data) {
                    if (Float.isNaN(value) || Float.isInfinite(value)) {
                        throw new IllegalStateException("linked output values");
                    }
                }
                if (slot < returned) {
                    result[slot] = data;
                }
            }
            return result;
        }

        private static ByteBuffer direct(int elements) {
            return ByteBuffer.allocateDirect(elements * 4).order(ByteOrder.nativeOrder());
        }

        private static int validateInput(Interpreter interpreter, int[] shape) {
            if (interpreter.getInputTensorCount() != 1) {
                throw new IllegalStateException("linked input layout");
            }
            Tensor tensor = interpreter.getInputTensor(0);
            if (!Arrays.equals(tensor.shape(), shape)) {
                throw new IllegalStateException("linked input layout");
            }
            int count = elements(tensor);
            if (count != TensorValidation.elementCount(shape)) {
                throw new IllegalStateException("linked input layout");
            }
            return count;
        }

        /** Reads the runtime element counts, then defers to the pure mapper. */
        private static int[] mapBySize(Interpreter interpreter, int[] expected) {
            int count = interpreter.getOutputTensorCount();
            int[] actual = new int[count];
            for (int tensor = 0; tensor < count; tensor++) {
                actual[tensor] = elements(interpreter.getOutputTensor(tensor));
            }
            return mapOutputSlots(actual, expected);
        }
    }
}
