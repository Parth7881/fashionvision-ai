package ai.fashionvision.depthprobe;

import java.nio.ByteBuffer;
import org.junit.Test;
import static org.junit.Assert.*;

public class TargetCheckTest {
    private static void feed(FullDepthControl c, int ms, long lag, int mm) {
        assertTrue(c.due(ms));
        long camera = (ms + 1000L) * 1_000_000L;
        // 3 by 3 with row padding. A wrong offset would see zero.
        ByteBuffer image = ByteBuffer.allocate(22);
        image.put(10, (byte)mm);
        image.put(11, (byte)(mm >> 8));
        c.accept(camera, camera - lag, new DepthPatch.Plane(image, 3, 3, 8, 2, 2));
    }

    @Test public void boundedWindowWithSeparateDelayedEvidence() {
        FullDepthControl c = new FullDepthControl(1500);
        feed(c, 6999, 0, 1500);
        feed(c, 7000, 0, 1480);
        feed(c, 7200, 100_000_000L, 1521);
        feed(c, 7400, 100_000_001L, 1500);
        feed(c, 7600, 0, 1520);
        feed(c, 14999, 1, 1449);
        assertFalse(c.due(15000));
        assertEquals("mm=1500 attempts=5 old=1 exact=2,2,0,40,20 delayed=2,0,-30,72,51",
                c.target.report());
        assertEquals(4, c.target.used());
        assertEquals(2, c.target.within());
        assertEquals(6, c.hits());
    }

    @Test public void noBackfillOrReplayedSuccess() {
        FullDepthControl c = new FullDepthControl(2000);
        feed(c, 7000, -200_000_000L, 2000);
        feed(c, 7200, 0, 2000);
        feed(c, 7400, 0, 0);
        assertTrue(c.due(7600));
        c.missing();
        assertTrue(c.due(7800));
        c.accept(9000000000L, 9000000000L, null);
        assertFalse(c.due(7850));
        assertEquals("mm=2000 attempts=5 old=0 exact=0,0,0,0,0 delayed=0,0,0,0,0",
                c.target.report());
    }

    @Test public void fixedDenominatorAndExtremeErrors() {
        FullDepthControl c = new FullDepthControl(2000);
        for (int i = 0; i < 40; i++) feed(c, 7000 + i * 200, 0, 65535);
        assertEquals("mm=2000 attempts=40 old=0 exact=40,0,2541400,2541400,63535 delayed=0,0,0,0,0",
                c.target.report());
        assertEquals(0, c.target.within());
    }

    @Test public void referenceIsExplicitAndIndependentOfSignal() {
        FullDepthControl c = new FullDepthControl();
        feed(c, 7000, 0, 1500);
        assertNull(c.target);
        assertThrows(IllegalArgumentException.class, () -> new FullDepthControl(1499));
        assertEquals(1, c.hits());
    }
}
