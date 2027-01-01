package ai.fashionvision.depthprobe;

import static org.junit.Assert.*;
import java.nio.ByteBuffer;
import org.junit.Test;

public class FullDepthControlTest {
    private static DepthPatch.Plane plane(int centre, int corner) {
        // 6 x 6, four bytes per pixel, 3 padding bytes per row, nonzero offset.
        ByteBuffer b = ByteBuffer.allocate(165);
        b.position(3);
        b.put(3, (byte)corner);
        b.put(3 + 3 * 27 + 3 * 4 + 1, (byte)centre);
        return new DepthPatch.Plane(b, 6, 6, 27, 4, 2);
    }

    @Test public void bucketBudgetAndSplit() {
        FullDepthControl c = new FullDepthControl();
        assertTrue(c.due(0));
        c.missing();
        assertFalse(c.due(199));
        assertTrue(c.due(200));
        c.accept(20, 20, plane(1, 0));
        assertTrue(c.due(4999));
        c.accept(30, 29, plane(1, 0));
        assertTrue(c.due(5000));
        c.accept(40, 40, plane(0, 1));
        assertFalse(c.due(5000));
        assertFalse(c.due(15000));
        assertEquals("auto first=3,1,0,0,0,1,1,1,1 last=1,0,0,0,0,0,1,0,0", c.report());
    }

    @Test public void aheadReplayMissingAndBadCropCannotBecomeHits() {
        FullDepthControl c = new FullDepthControl();
        assertTrue(c.due(0));
        c.accept(11, 12, plane(1, 0));
        assertTrue(c.due(200));
        c.accept(12, 12, plane(1, 0));
        assertTrue(c.due(400));
        c.accept(14, 0, plane(1, 0));
        assertTrue(c.due(600));
        c.accept(15, 15, null);
        assertTrue(c.due(800));
        c.accept(16, 15, plane(1, 0));
        assertEquals("auto first=5,0,2,1,2,0,0,0,0 last=0,0,0,0,0,0,0,0,0", c.report());
        assertEquals(0, c.hits());
    }

    @Test public void processedOnlyCannotPromoteAnEmptyRawPixel() {
        FullDepthControl c = new FullDepthControl();
        DepthRun raw = new DepthRun();
        raw.frame(10, true, () -> {
            assertTrue(c.due(0));
            c.accept(10, 10, plane(1, 0));
            return new DepthRun.Pixel(10, 0, 0);
        });
        assertEquals(0, raw.samples);
        assertEquals(1, raw.invalid);
        assertEquals(1, c.hits());
        assertEquals(1, c.attempts());
    }

    @Test public void atMost75ReadsAndReplayAcrossBoundaryIsSuppressed() {
        FullDepthControl c = new FullDepthControl();
        for (int ms = 0; ms < 15000; ms++)
            if (c.due(ms)) c.accept(ms + 1, 1, plane(1, 1));
        assertEquals(75, c.attempts());
        assertEquals(1, c.hits());
        assertEquals("auto first=25,0,0,0,24,0,1,0,1 last=50,0,0,0,50,0,0,0,0", c.report());
    }
}
