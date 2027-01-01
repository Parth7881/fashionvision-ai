package ai.fashionvision.inferenceprobe;

/**
 * Gates one explicit run and paces accepted frames.
 *
 * <p>start() and stop() are called on the main thread only; active() and take() may be called
 * from the analyzer thread. Every method is synchronized on this gate.
 *
 * <p>A run is identified by a token. A new start invalidates the previous token, so a frame
 * already in flight can neither be accepted into the new window nor consume its pacing budget.
 * Tokens are never reused and never zero, so a default long cannot pass active().
 *
 * <p>Time is supplied by the caller as a monotonic elapsed millisecond reading. The gate holds
 * no clock, which keeps it free of platform dependencies and testable with a fake clock.
 */
final class RunGate {

    static final long MIN_GAP_MS = 500L;

    private long nextToken = 1L;
    private long current;
    private boolean accepted;
    private long lastAcceptedMs;

    /** Invalidates any previous token and opens a fresh window. Main thread only. */
    synchronized long start() {
        current = nextToken++;
        accepted = false;
        lastAcceptedMs = 0L;
        return current;
    }

    /** Closes the window. Idempotent. Main thread only. */
    synchronized void stop() {
        current = 0L;
        accepted = false;
        lastAcceptedMs = 0L;
    }

    synchronized boolean active(long token) {
        return token != 0L && token == current;
    }

    /**
     * Accepts the first frame of the current window, then one frame per MIN_GAP_MS measured from
     * the last accepted frame. A rejected or stale frame changes nothing.
     */
    synchronized boolean take(long token, long elapsedMs) {
        if (!active(token)) {
            return false;
        }
        if (accepted && elapsedMs - lastAcceptedMs < MIN_GAP_MS) {
            return false;
        }
        accepted = true;
        lastAcceptedMs = elapsedMs;
        return true;
    }
}
