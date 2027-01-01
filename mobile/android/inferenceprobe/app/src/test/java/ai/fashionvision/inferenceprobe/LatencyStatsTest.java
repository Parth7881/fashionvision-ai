package ai.fashionvision.inferenceprobe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public class LatencyStatsTest {

    private static final double DELTA = 1.0e-9;
    private static final long MS = 1000000L;

    @Test
    public void oddSampleCountUsesMiddleValue() {
        LatencyStats stats = LatencyStats.fromNanos(new long[] {3 * MS, 1 * MS, 2 * MS});
        assertEquals(3, stats.count());
        assertEquals(1.0, stats.minMs(), DELTA);
        assertEquals(2.0, stats.medianMs(), DELTA);
        assertEquals(3.0, stats.maxMs(), DELTA);
        assertEquals(2.0, stats.meanMs(), DELTA);
    }

    @Test
    public void evenSampleCountAveragesTheTwoMiddleValues() {
        LatencyStats stats = LatencyStats.fromNanos(new long[] {4 * MS, 1 * MS, 3 * MS, 2 * MS});
        assertEquals(4, stats.count());
        assertEquals(2.5, stats.medianMs(), DELTA);
        assertEquals(2.5, stats.meanMs(), DELTA);
    }

    @Test
    public void inputArrayIsNotMutated() {
        long[] samples = {3 * MS, 1 * MS, 2 * MS};
        LatencyStats.fromNanos(samples);
        assertEquals(3 * MS, samples[0]);
    }

    @Test
    public void summaryReportsOnlyAggregates() {
        String summary = LatencyStats.fromNanos(new long[] {1 * MS, 2 * MS}).summary();
        assertTrue(summary.startsWith("n=2 "));
        assertTrue(summary.contains("p50="));
        assertTrue(summary.contains("mean="));
    }

    @Test(expected = IllegalArgumentException.class)
    public void rejectsEmptySamples() {
        LatencyStats.fromNanos(new long[] {});
    }

    @Test(expected = IllegalArgumentException.class)
    public void rejectsNullSamples() {
        LatencyStats.fromNanos(null);
    }

    @Test(expected = IllegalArgumentException.class)
    public void rejectsNegativeSamples() {
        LatencyStats.fromNanos(new long[] {-1L, 1 * MS});
    }
}
