package ai.fashionvision.depthprobe;

import static org.junit.Assert.*;

import java.nio.ByteBuffer;
import java.util.Random;
import org.junit.Test;

public class DepthTimingTest {
    private static final String NO_GRID =
            " exactGrid=0,0,0,0,0,0,0,0,0,0 delayedGrid=0,0,0,0,0,0,0,0,0,0";
    @Test public void unpairedCausesDoNotCountAsEmptyCentres() {
        DepthRun r = new DepthRun();
        var d = new DepthPatch.Plane(ByteBuffer.allocate(50), 5, 5, 10, 2, 2);
        var c = new DepthPatch.Plane(ByteBuffer.allocate(25), 5, 5, 5, 1, 1);
        var wide = new DepthPatch.Plane(ByteBuffer.allocate(30), 6, 5, 6, 1, 1);
        r.frame(10, true, () -> DepthRun.Pixel.rejected(9, DepthRun.Pair.CROP));
        r.frame(20, true, () -> DepthPatch.read(19, 20, d, wide));
        r.frame(30, true, () -> DepthPatch.read(29, 0, d, c));
        r.frame(40, true, () -> DepthPatch.read(39, 38, d, c));
        r.frame(50, true, () -> DepthPatch.read(49, 51, d, c));
        r.frame(60, true, () -> DepthPatch.read(49, 61, d, c));
        r.frame(70, true, () -> DepthPatch.read(70, 70, d, c));
        r.frame(80, true, () -> new DepthRun.Pixel(80, 0, 220));
        r.frame(90, true, () -> new DepthRun.Pixel(90, 1234, 0));
        r.frame(100, true, () -> DepthRun.Pixel.missingConfidence(100));
        assertTrue(r.report().endsWith(" exactReasons=0,0,0,0,0,1,1,1 delayedReasons=1,1,1,1,1,0,0,0 ahead=0" + NO_GRID));
        assertEquals("0,0,0,0,0,0,5", r.delayed.summary());
        assertEquals("3,0,0,0,0,1,0", r.aligned.summary());
        assertThrows(IllegalStateException.class, r::mean);
    }

    @Test public void onlyEarlierTrackedFramesCanExplainADelayedUpdate() {
        DepthRun r = new DepthRun();
        r.frame(10, false, () -> null);
        r.frame(20, true, () -> new DepthRun.Pixel(10, 1888, 11));
        r.frame(30, true, () -> new DepthRun.Pixel(20, 1888, 11));
        r.frame(40, true, () -> new DepthRun.Pixel(20, 1888, 11));
        r.frame(50, true, () -> new DepthRun.Pixel(35, 1888, 11));
        r.frame(60, true, () -> new DepthRun.Pixel(60, 1999, 11));
        assertTrue(r.report().contains(" prior=1 "));
        assertEquals(1999, r.mean());
        assertEquals(1, r.samples);
        assertEquals(3, r.lateCount());
    }

    @Test public void historyIsBoundedAndDoesNotLeakIntoAnotherRun() {
        DepthRun r = new DepthRun();
        for (int i = 1; i <= 130; i++) r.frame(i, true, () -> null);
        r.frame(131, true, () -> new DepthRun.Pixel(1, 1024, 140));
        assertTrue(r.report().contains(" prior=0 "));
        r.frame(132, true, () -> new DepthRun.Pixel(12, 1024, 140));
        assertTrue(r.report().contains(" prior=1 "));
        DepthRun second = new DepthRun();
        second.frame(132, true, () -> new DepthRun.Pixel(12, 1024, 140));
        assertTrue(second.report().contains(" prior=0 "));
    }

    @Test public void frameWindowAndCompleteReportMatchExternalExample() {
        DepthRun r = new DepthRun();
        r.frame(1, false, () -> null);
        r.frame(2, true, () -> null);
        r.frame(3, true, () -> new DepthRun.Pixel(2, 2000, 200, 1, 1));
        String first = r.report();
        r.frame(4, true, () -> new DepthRun.Pixel(2, 2000, 200));
        r.frame(5, true, () -> new DepthRun.Pixel(5, 0, 0, 10, 1));
        r.frame(6, true, () -> new DepthRun.Pixel(6, 2000, 255, 25, 25));
        assertEquals("frames=3 waiting=1 missing=1 late=1 repeated=0 invalid=0 fresh=0 prior=1 "
                + "lag=1,0,0,0,0,0 exact=0,0,0,0,0,0,0 delayed=1,1,0,1,1,0,0"
                + " exactReasons=0,0,0,0,0,0,0,0 delayedReasons=0,0,0,0,0,0,0,0 ahead=0" + NO_GRID, first);
        assertEquals("frames=6 waiting=1 missing=1 late=1 repeated=1 invalid=1 fresh=1 prior=1 "
                + "lag=1,0,0,0,0,0 exact=2,1,1,35,26,0,0 delayed=1,1,0,1,1,0,0"
                + " exactReasons=0,0,0,0,0,1,0,0 delayedReasons=0,0,0,0,0,0,0,0 ahead=0" + NO_GRID, r.report());
    }

    private static final long MS = 1_000_000L;

    @Test public void replayShapeCannotPromoteLateOrNeighbourOnlySamples() {
        // Reproduce the documented counts, with invented timings and pixel values.
        DepthRun r = new DepthRun();
        for (int i = 1; i <= 433; i++) {
            long t = i * 35 * MS;
            if (i <= 29) r.frame(t, false, () -> { throw new AssertionError(); });
            else if (i <= 31) r.frame(t, true, () -> new DepthRun.Pixel(t, 0, 0, 24, 3));
            else r.frame(t, true, () -> new DepthRun.Pixel(t - 21 * MS, 1799, 255, 25, 20));
        }
        assertEquals("frames=433 waiting=29 missing=0 late=402 repeated=0 invalid=2 fresh=0", r.counts());
        assertEquals("0,0,402,0,0,0", r.lagBins());
        assertEquals("2,0,2,48,6,0,0", r.aligned.summary());
        assertEquals("402,402,0,10050,8040,0,0", r.delayed.summary());
        assertThrows(IllegalStateException.class, r::mean);
        assertFalse(r.report().contains("1799"));
    }

    @Test public void lagEdgesAreNanosecondsAndUpdatesMustAdvance() {
        long[] offsets = {1, MS-1, MS, 16*MS-1, 16*MS, 33*MS-1, 33*MS,
                67*MS-1, 67*MS, 100*MS-1, 100*MS, 200*MS};
        DepthRun r = new DepthRun();
        long now = 0;
        for (long lag : offsets) {
            now += 300 * MS;
            long depth = now - lag;
            r.frame(now, true, () -> new DepthRun.Pixel(depth, 2010, 22));
            r.frame(now + 1, true, () -> new DepthRun.Pixel(depth, 2000, 255));
        }
        assertEquals("2,2,2,2,2,2", r.lagBins());
        assertEquals("12,12,0,12,0,0,0", r.delayed.summary());
        assertEquals(0, r.samples);
    }

    @Test public void missingOrUnpairedConfidencePreservesTimingAndCannotScore() {
        DepthRun r = new DepthRun();
        r.frame(10, true, () -> DepthRun.Pixel.missingConfidence(10));
        r.frame(11, true, () -> new DepthRun.Pixel(10, 2000, 255));
        r.frame(20, true, () -> DepthRun.Pixel.rejected(19, DepthRun.Pair.CROP));
        r.frame(30, true, () -> new DepthRun.Pixel(30, 1700, 255));
        assertEquals("1,1,0,1,1,1,0", r.aligned.summary());
        assertEquals("0,0,0,0,0,0,1", r.delayed.summary());
        assertEquals(1, r.samples);
        assertEquals(1700, r.mean());
        assertEquals("1,0,0,0,0,0", r.lagBins());
    }

    @Test public void randomizedPaddedPlanesAgreeWithIndependentArrayOracle() {
        Random gen = new Random(261);
        for (int trial = 0; trial < 200; trial++) {
            int w = 5 + gen.nextInt(12), h = 5 + gen.nextInt(12);
            int dp = 2 + gen.nextInt(3), cp = 1 + gen.nextInt(3);
            int dr = w * dp + gen.nextInt(11), cr = w * cp + gen.nextInt(11);
            ByteBuffer d = ByteBuffer.allocateDirect(3 + dr * h);
            ByteBuffer c = ByteBuffer.allocate(7 + cr * h);
            d.position(3);
            c.position(7);
            int mm = 0, confidence = 0, good = 0, strong = 0;
            for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
                int depth = gen.nextBoolean() ? gen.nextInt(65536) : 0;
                int score = gen.nextInt(4) == 0 ? 0 : gen.nextInt(256);
                int index = 3 + dr * y + dp * x;
                d.put(index, (byte) depth).put(index + 1, (byte)(depth >>> 8));
                c.put(7 + cr * y + cp * x, (byte) score);
                if (x == w/2 && y == h/2) { mm = depth; confidence = score; }
                if (Math.abs(x-w/2) <= 2 && Math.abs(y-h/2) <= 2 && depth != 0 && score != 0) {
                    good++;
                    if (score >= 128) strong++;
                }
            }
            d.limit(3 + dr*(h-1) + dp*(w-1) + 2);
            c.limit(7 + cr*(h-1) + cp*(w-1) + 1);
            DepthRun.Pixel p = DepthPatch.read(30, 30,
                    new DepthPatch.Plane(d.asReadOnlyBuffer(), w, h, dr, dp, 2),
                    new DepthPatch.Plane(c, w, h, cr, cp, 1));
            assertEquals(new DepthRun.Pixel(30, mm, confidence, good, strong), p);
            assertEquals(3, d.position());
            assertEquals(7, c.position());
        }
    }

    @Test public void mismatchedPlanesCannotContributeCoverage() {
        var d = new DepthPatch.Plane(ByteBuffer.allocate(50), 5, 5, 10, 2, 2);
        var c = new DepthPatch.Plane(ByteBuffer.allocate(25), 5, 5, 5, 1, 1);
        var wide = new DepthPatch.Plane(ByteBuffer.allocate(30), 6, 5, 6, 1, 1);
        assertEquals(DepthRun.Pair.NEWER, DepthPatch.read(1, 2, d, c).pair());
        assertEquals(DepthRun.Pair.SHAPE, DepthPatch.read(1, 1, d, wide).pair());
        assertThrows(IllegalArgumentException.class, () -> DepthPatch.read(1, 1, c, d));
        assertThrows(IllegalArgumentException.class, () ->
                new DepthPatch.Plane(ByteBuffer.allocate(49), 5, 5, 10, 2, 2));
    }
}
