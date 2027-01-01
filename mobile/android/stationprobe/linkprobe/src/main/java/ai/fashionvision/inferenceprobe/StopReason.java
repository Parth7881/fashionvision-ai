package ai.fashionvision.inferenceprobe;

/**
 * Fixed, safe stop reasons for the debug empty-wall probe.
 *
 * <p>Plain JVM code: no Android types, no metrics, coordinates, frame data or
 * raw exception type, message or cause ever reaches a display string.
 * Classification is by exception type only; messages are never parsed.
 */
enum StopReason {

    UNKNOWN("FV-G3-00", "The empty-scene check stopped for a reason the probe does not recognise."),
    SESSION_CLOSED("FV-G3-01", "The check session was already closed, so the frame was not examined."),
    FRAME_FORMAT("FV-G3-02", "A camera frame did not arrive in the shape this check can read."),
    INFERENCE_FAILED("FV-G3-03", "The detector did not finish on a camera frame."),
    DETECTION_GUARD("FV-G3-04", "Possible detection. The probe blocked landmark analysis."),
    DETECTION_RESULT("FV-G3-05", "The empty scene returned a detection result."),
    FRAME_RELEASE("FV-G3-06", "A camera frame could not be released, so the session was closed.");

    private final String code;
    private final String detail;

    StopReason(String code, String detail) {
        this.code = code;
        this.detail = detail;
    }

    String code() {
        return code;
    }

    /** Fixed heading; the words, not colour, carry the meaning. */
    String title() {
        return "Stopped";
    }

    /** Fixed display string: what happened, one action, no automatic retry. */
    String message() {
        return detail + " Press Start to run again. (" + code + ")";
    }

    /**
     * Type-only classification with a safe generic fallback. Only the two final types
     * below are trusted: no cause walk and no method call on a foreign throwable, so a
     * broken or hostile exception cannot throw from here and block the stop being shown.
     * Messages are never inspected.
     */
    static StopReason of(Throwable t) {
        if (t instanceof Stop) {
            return ((Stop) t).reason;
        }
        if (t instanceof BadFrame) {
            return ((BadFrame) t).reason;
        }
        return UNKNOWN;
    }

    /** Stop that leaves the session unusable; keeps the prior IllegalStateException contract. */
    static final class Stop extends IllegalStateException {
        private static final long serialVersionUID = 1L;
        private final StopReason reason;

        Stop(StopReason reason) {
            super(reason == null ? UNKNOWN.code() : reason.code());
            this.reason = reason == null ? UNKNOWN : reason;
        }
    }

    /** Caller-contract violation; keeps the prior IllegalArgumentException contract. */
    static final class BadFrame extends IllegalArgumentException {
        private static final long serialVersionUID = 1L;
        private final StopReason reason;

        BadFrame(StopReason reason) {
            super(reason == null ? UNKNOWN.code() : reason.code());
            this.reason = reason == null ? UNKNOWN : reason;
        }
    }
}
