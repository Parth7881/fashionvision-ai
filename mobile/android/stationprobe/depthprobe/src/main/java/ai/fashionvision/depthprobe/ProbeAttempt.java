package ai.fashionvision.depthprobe;

import com.google.ar.core.exceptions.CameraNotAvailableException;
import com.google.ar.core.exceptions.ResourceExhaustedException;
import com.google.ar.core.exceptions.UnavailableException;

/** One worker invocation. Never expose exception messages or sensor values. */
final class ProbeAttempt {
    enum Stage { CHECK, OPEN, CONFIG, RESUME, UPDATE, TRACKING, DEPTH, CONFIDENCE,
        PLANES, VALIDATE, REPORT, PAUSE, CLOSE, PREVIEW, FULL_DEPTH }
    Stage stage = Stage.CHECK;
    String completedReport;
    String controlReport;
    int referenceMm;
    String targetReport;
    final DepthHealth health = new DepthHealth();

    String code(Throwable problem) {
        return stage.name() + "-" + category(problem);
    }

    private static String category(Throwable problem) {
        if (problem instanceof DepthRun.InvalidTime) return "ZERO_TIME";
        if (problem instanceof SecurityException) return "PERMISSION";
        if (problem instanceof CameraNotAvailableException) return "CAMERA";
        if (problem instanceof UnavailableException) return "SERVICE";
        if (problem instanceof ResourceExhaustedException) return "RESOURCES";
        if (problem instanceof IndexOutOfBoundsException) return "BOUNDS";
        if (problem instanceof IllegalArgumentException) return "ARGUMENT";
        if (problem instanceof IllegalStateException) return "STATE";
        if (problem instanceof LinkageError) return "LINK";
        return "OTHER";
    }
}
