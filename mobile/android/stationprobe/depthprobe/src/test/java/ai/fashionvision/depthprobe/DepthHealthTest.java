package ai.fashionvision.depthprobe;

import static org.junit.Assert.*;
import java.nio.ByteBuffer;
import org.junit.Test;

public class DepthHealthTest {
    @Test public void thresholdsAndDeviceClockDoNotChangeTheRawDecision() {
        DepthHealth h = new DepthHealth();
        DepthRun raw = new DepthRun();
        long[] leads = {1, 99999, 100000, 999999, 1000000, 15999999, 16000000, 33000000};
        for (int i = 0; i < leads.length; i++) {
            long t = (i + 1) * 100000000L;
            long ahead = t + leads[i];
            h.clock(t, ahead, ahead);
            raw.frame(t, true, () -> new DepthRun.Pixel(ahead, 1500, 255));
        }
        assertEquals(8, raw.ahead);
        assertEquals(0, raw.samples);
        assertEquals("lead=2,2,2,1,1 android=0,8,0,0 raw=0,0 confidence=0,0 full=0,0", h.report());
    }

    @Test public void replayAndInvalidClock() {
        DepthHealth h = new DepthHealth();
        h.clock(10, 10, 10); // Aligned, excluded from the lead distribution.
        h.clock(11, 0, 13);
        h.clock(12, 14, 13);
        h.clock(13, 20, 14);
        h.clock(14, 14, 15);
        assertTrue(h.report().startsWith("lead=3,0,0,0,0 android=1,0,1,1 "));
    }

    @Test public void borrowedPlanesAreIndependentAndBounded() {
        DepthHealth h = new DepthHealth();
        ByteBuffer bytes = ByteBuffer.allocate(17);
        bytes.position(2);
        bytes.put(8, (byte)1); // Row padding, never a pixel.
        var d = new DepthPatch.Plane(bytes, 2, 2, 9, 4, 2);
        h.raw.inspect(0, d);
        bytes.put(16, (byte)3);
        h.raw.inspect(0, d);
        h.raw.inspect(1, d);
        h.full.inspect(1, d);
        h.confidence.inspect(1, new DepthPatch.Plane(ByteBuffer.allocate(4), 2, 2, 2, 1, 1));
        h.raw.inspect(2, new DepthPatch.Plane(ByteBuffer.allocate(640*481*2), 640, 481, 1280, 2, 2));
        assertTrue(h.report().endsWith("raw=2,1 confidence=1,0 full=1,1"));
    }
}
