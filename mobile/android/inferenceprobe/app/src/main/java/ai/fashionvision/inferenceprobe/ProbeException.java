package ai.fashionvision.inferenceprobe;

/** A bounded failure carrying the probe stage that produced it. */
final class ProbeException extends Exception {

    private static final long serialVersionUID = 1L;

    private final String stage;

    ProbeException(String stage, String message) {
        super(message);
        this.stage = stage;
    }

    ProbeException(String stage, String message, Throwable cause) {
        super(message, cause);
        this.stage = stage;
    }

    String stage() {
        return stage;
    }
}
