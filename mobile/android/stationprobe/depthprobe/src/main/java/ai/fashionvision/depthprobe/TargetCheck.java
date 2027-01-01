package ai.fashionvision.depthprobe;

/** Fixed target diagnostics. The reference cannot influence pixel selection. */
final class TargetCheck {
    private static final long MAX_LAG_NS = 100_000_000L;
    private final int reference;
    private final Errors exact = new Errors(), delayed = new Errors();
    private int attempts, old;

    private static final class Errors {
        int count, within, signed, absolute, worst;

        void add(int error) {
            int magnitude = Math.abs(error);
            count++;
            if (magnitude <= 20) within++;
            signed += error;
            absolute += magnitude;
            worst = Math.max(worst, magnitude);
        }

        String report() {
            return count + "," + within + "," + signed + "," + absolute + "," + worst;
        }
    }

    TargetCheck(int reference) {
        if (reference != 1500 && reference != 2000) throw new IllegalArgumentException();
        this.reference = reference;
    }

    // FullDepthControl owns the one-attempt-per-bucket invariant.
    void attempted() { attempts++; }

    void positiveCentre(long lag, int mm) {
        if (lag < 0 || mm < 1 || mm > 65535 || used() + old >= attempts)
            throw new IllegalStateException();
        if (lag > MAX_LAG_NS) old++;
        else (lag == 0 ? exact : delayed).add(mm - reference);
    }

    int used() { return exact.count + delayed.count; }
    int within() { return exact.within + delayed.within; }
    int referenceCm() { return reference / 10; }

    String report() {
        return "mm=" + reference + " attempts=" + attempts + " old=" + old
                + " exact=" + exact.report() + " delayed=" + delayed.report();
    }
}
