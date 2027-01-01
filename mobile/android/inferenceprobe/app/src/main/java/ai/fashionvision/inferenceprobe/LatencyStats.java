package ai.fashionvision.inferenceprobe;

import java.util.Arrays;
import java.util.Locale;

/** Pure aggregation of timed forward passes. Reports no individual sample. */
public final class LatencyStats {

    private final int count;
    private final double minMs;
    private final double medianMs;
    private final double maxMs;
    private final double meanMs;

    private LatencyStats(int count, double minMs, double medianMs, double maxMs, double meanMs) {
        this.count = count;
        this.minMs = minMs;
        this.medianMs = medianMs;
        this.maxMs = maxMs;
        this.meanMs = meanMs;
    }

    public static LatencyStats fromNanos(long[] samples) {
        if (samples == null || samples.length == 0) {
            throw new IllegalArgumentException("no latency samples");
        }
        long[] sorted = samples.clone();
        Arrays.sort(sorted);
        if (sorted[0] < 0L) {
            throw new IllegalArgumentException("negative latency sample");
        }
        double total = 0.0;
        for (long sample : sorted) {
            total += toMillis(sample);
        }
        int n = sorted.length;
        double median = (n % 2 == 1)
                ? toMillis(sorted[n / 2])
                : (toMillis(sorted[n / 2 - 1]) + toMillis(sorted[n / 2])) / 2.0;
        return new LatencyStats(n, toMillis(sorted[0]), median, toMillis(sorted[n - 1]), total / n);
    }

    private static double toMillis(long nanos) {
        return nanos / 1000000.0;
    }

    public int count() {
        return count;
    }

    public double minMs() {
        return minMs;
    }

    public double medianMs() {
        return medianMs;
    }

    public double maxMs() {
        return maxMs;
    }

    public double meanMs() {
        return meanMs;
    }

    public String summary() {
        return String.format(Locale.ROOT,
                "n=%d min=%.3fms p50=%.3fms max=%.3fms mean=%.3fms",
                count, minMs, medianMs, maxMs, meanMs);
    }
}
