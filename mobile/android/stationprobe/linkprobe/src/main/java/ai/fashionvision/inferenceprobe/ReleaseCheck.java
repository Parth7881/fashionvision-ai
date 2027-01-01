package ai.fashionvision.inferenceprobe;

/** One observer per binding. Main thread only. Measure callback latency, not sensor latency. */
final class ReleaseCheck {
    private boolean open, finished;
    private String cause;
    private long start;

    void opened() {
        if (cause == null) open = true;
    }

    void stop(String reason, long now) {
        if (cause != null) return;
        cause = reason;
        start = now;
    }

    String closed(long now) {
        if (!open || finished) return null;
        finished = true;
        if (cause == null || now < start) return null;
        return cause + " to CLOSED: " + (now-start) + " ms";
    }
}
