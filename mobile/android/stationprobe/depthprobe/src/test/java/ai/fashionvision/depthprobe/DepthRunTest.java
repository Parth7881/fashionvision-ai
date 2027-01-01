package ai.fashionvision.depthprobe;

import static org.junit.Assert.*;

import java.nio.ByteBuffer;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.Test;

public class DepthRunTest {
    @Test public void diagnosticSeparatesLateUpdatesAndRepeatsWithoutDisclosingDistance() {
        DepthRun r = new DepthRun();
        r.frame(1, false, () -> null);
        r.frame(2, true, () -> null);
        r.frame(3, true, () -> new DepthRun.Pixel(2, 0, 0));
        r.frame(4, true, () -> new DepthRun.Pixel(2, 0, 0));
        r.frame(5, true, () -> new DepthRun.Pixel(4, 0, 0));
        r.frame(6, true, () -> new DepthRun.Pixel(6, 0, 0));
        r.frame(7, true, () -> new DepthRun.Pixel(7, 1437, 235));
        assertEquals("frames=7 waiting=1 missing=1 late=2 repeated=1 invalid=1 fresh=1",
                r.counts());
    }

    @Test public void backwardsDepthCannotAdvanceTheUpdateCount() {
        DepthRun r = new DepthRun();
        for (int i = 0; i < 3; i++) {
            long stamp = i == 1 ? 4 : 5;
            r.frame(5 + i, true, () -> new DepthRun.Pixel(stamp, 1240, 20));
        }
        assertEquals("frames=3 waiting=0 missing=0 late=0 repeated=2 invalid=0 fresh=1",
                r.counts());
    }

    @Test public void repeatedDepthIsNotFreshEvenOnANewFrame() {
        DepthRun r = new DepthRun();
        for (int i = 1; i <= 31; i++) {
            int frame = i;
            r.frame(i, true, () -> new DepthRun.Pixel(frame == 31 ? 31 : 1,
                    frame == 31 ? 2050 : 2000, 255));
        }
        assertEquals(2, r.samples);
        assertEquals(29, r.stale);
        assertEquals(2025, r.mean());
        assertEquals(2000, r.min);
        assertEquals(2050, r.max);
    }

    @Test public void noDataHasNoDistanceAndCannotBecomeFreshLater() {
        DepthRun r = new DepthRun();
        r.frame(1, true, () -> null);
        r.frame(2, true, () -> new DepthRun.Pixel(2, 0, 200));
        r.frame(3, true, () -> new DepthRun.Pixel(2, 1980, 255));
        r.frame(4, true, () -> new DepthRun.Pixel(4, 1980, 0));
        assertEquals(0, r.samples);
        assertEquals(2, r.invalid);
        assertEquals(1, r.unavailable);
        assertEquals(1, r.stale);
        assertThrows(IllegalStateException.class, r::mean);
    }

    @Test public void trackingLossEndsWindowAndDuplicateFramesDoNotRead() {
        DepthRun r = new DepthRun();
        AtomicInteger reads = new AtomicInteger();
        DepthRun.Read read = () -> { reads.incrementAndGet(); return new DepthRun.Pixel(8, 1200, 5); };
        r.frame(0, false, read);
        r.frame(3, false, read);
        r.frame(8, true, read);
        r.frame(8, true, read);
        r.frame(7, true, read);
        assertEquals(1, reads.get());
        assertEquals(1, r.samples);
        assertEquals(2, r.frames);
        assertThrows(DepthRun.LostTracking.class, () -> r.frame(9, false, read));
        assertThrows(DepthRun.LostTracking.class, () -> r.frame(10, true, read));
        assertEquals(1, reads.get());
    }

    @Test public void aheadDepthCannotStopTheWindowOrScoreOnReplay() {
        DepthRun r = new DepthRun();
        r.frame(10, true, () -> new DepthRun.Pixel(11, 2200, 251));
        assertEquals(1, r.ahead);
        assertThrows(IllegalStateException.class, r::mean);
        r.frame(11, true, () -> new DepthRun.Pixel(11, 2200, 251));
        assertEquals(1, r.stale);
        assertEquals(0, r.samples);
        r.frame(12, true, () -> new DepthRun.Pixel(12, 900, 240));
        assertEquals(1, r.samples);
        assertEquals(900, r.mean());
        assertEquals(0, r.lateCount());
        assertEquals("1,1,0,1,1,0,0", r.aligned.summary());
        assertTrue(r.report().contains(" ahead=1 exactGrid="));
    }

    @Test public void rejectedFutureStampCannotMaskInvalidPixelOrLeakAcrossRuns() {
        DepthRun r = new DepthRun();
        r.frame(1, true, () -> DepthRun.Pixel.missingConfidence(Long.MAX_VALUE));
        r.frame(2, true, () -> new DepthRun.Pixel(2, 1600, 200));
        assertEquals(1, r.ahead);
        assertEquals(1, r.stale);
        assertEquals(0, r.samples);
        DepthRun next = new DepthRun();
        next.frame(2, true, () -> new DepthRun.Pixel(2, 1600, 200));
        assertEquals(1, next.samples);
    }

    @Test public void invalidTimestampsAndPixelsAreRejected() {
        for (DepthRun.Pixel p : new DepthRun.Pixel[]{
                new DepthRun.Pixel(11, 2200, 256), new DepthRun.Pixel(0, 2200, 255),
                new DepthRun.Pixel(10, 65536, 1), new DepthRun.Pixel(10, 2000, 256)}) {
            assertThrows(IllegalArgumentException.class, () -> new DepthRun().frame(10, true, () -> p));
        }
    }

    @Test public void centreUsesUnsignedLittleEndianAndBothStrides() {
        ByteBuffer raw = ByteBuffer.allocate(45);
        raw.position(3);
        raw.put(3 + 14 + 4, (byte)0x23).put(3 + 14 + 5, (byte)0x81);
        assertEquals(33059, DepthRun.centre(raw, 3, 3, 14, 4, 2));
        assertEquals(3, raw.position());
        ByteBuffer confidence = ByteBuffer.allocate(21);
        confidence.put(9, (byte)0xFE);
        assertEquals(254, DepthRun.centre(confidence, 3, 3, 7, 2, 1));
    }

    @Test public void rejectShortOverlappingAndOverflowedPlanes() {
        ByteBuffer b = ByteBuffer.allocate(10);
        assertThrows(IllegalArgumentException.class, () -> DepthRun.centre(b, 3, 3, 6, 2, 2));
        assertThrows(IllegalArgumentException.class, () -> DepthRun.centre(b, 3, 1, 5, 2, 2));
        assertThrows(IllegalArgumentException.class, () -> DepthRun.centre(b, 1, 2, 1, 1, 2));
        assertThrows(IllegalArgumentException.class, () ->
                DepthRun.centre(b, Integer.MAX_VALUE, 3, 3, 2, 2));
    }
}
