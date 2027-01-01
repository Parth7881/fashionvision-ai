package ai.fashionvision.depthprobe;

/** Processed-depth diagnostics. Never returns a distance or modifies raw coverage. */
final class FullDepthControl {
    private static final class Window {
        int attempts, missing, invalid, ahead, replay, delayed, exact, delayedHit, exactHit;

        String counts() {
            return attempts + "," + missing + "," + invalid + "," + ahead + "," + replay
                    + "," + delayed + "," + exact + "," + delayedHit + "," + exactHit;
        }
    }

    private final Window first = new Window(), last = new Window();
    private Window pending;
    private int previousBucket = -1;
    private long newest;
    final TargetCheck target;

    FullDepthControl() { this(0); }

    FullDepthControl(int referenceMm) {
        target = referenceMm == 0 ? null : new TargetCheck(referenceMm);
    }

    // First 5 seconds for setup, then 2 seconds for settling. 40 planned slots.
    private boolean checkingTarget() { return target != null && previousBucket >= 35; }

    // Called from the raw reader only for distinct, tracked camera frames.
    boolean due(int elapsedMs) {
        if (pending != null) throw new IllegalStateException();
        if (elapsedMs < 0 || elapsedMs >= 15000 || elapsedMs / 200 <= previousBucket) return false;
        previousBucket = elapsedMs / 200;
        pending = elapsedMs < 5000 ? first : last;
        pending.attempts++;
        if (checkingTarget()) target.attempted();
        return true;
    }

    private Window take() {
        if (pending == null) throw new IllegalStateException();
        Window w = pending;
        pending = null;
        return w;
    }

    void missing() { take().missing++; }

    void accept(long camera, long timestamp, DepthPatch.Plane plane) {
        Window w = take();
        if (timestamp <= 0 || camera <= 0) {
            w.invalid++;
            return;
        }
        if (timestamp <= newest) {
            w.replay++;
            return;
        }
        newest = timestamp;
        if (timestamp > camera) {
            w.ahead++;
            return;
        }
        if (plane == null || plane.bytes() != 2) {
            w.invalid++;
            return;
        }
        int centre = plane.value(plane.width() / 2, plane.height() / 2);
        boolean hit = centre > 0;
        if (hit && checkingTarget()) target.positiveCentre(camera - timestamp, centre);
        if (timestamp == camera) {
            w.exact++;
            if (hit) w.exactHit++;
        } else {
            w.delayed++;
            if (hit) w.delayedHit++;
        }
    }

    int hits() { return first.exactHit + last.exactHit + first.delayedHit + last.delayedHit; }
    int attempts() { return first.attempts + last.attempts; }

    String report() {
        if (pending != null) throw new IllegalStateException();
        return "auto first=" + first.counts() + " last=" + last.counts();
    }
}
