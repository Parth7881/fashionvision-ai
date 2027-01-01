package ai.fashionvision.depthprobe;

import static org.junit.Assert.*;

import java.nio.ByteBuffer;
import java.util.Random;
import org.junit.Test;

public class DepthGridTest {
    // Different padding, offsets, and pixel strides. No padding after the last pixel.
    static class Fixture {
        final int w, h, dr, cr;
        final ByteBuffer d, c;
        final DepthPatch.Plane depth, confidence;

        Fixture(int w, int h) {
            this.w = w;
            this.h = h;
            dr = w * 3 + 7;
            cr = w * 2 + 5;
            d = ByteBuffer.allocateDirect(4 + (h-1)*dr + (w-1)*3 + 2);
            c = ByteBuffer.allocate(3 + (h-1)*cr + (w-1)*2 + 1);
            d.position(4);
            c.position(3);
            depth = new DepthPatch.Plane(d.asReadOnlyBuffer(), w, h, dr, 3, 2);
            confidence = new DepthPatch.Plane(c.asReadOnlyBuffer(), w, h, cr, 2, 1);
        }

        void set(int x, int y, int mm, int conf) {
            int offset = 4 + y*dr + x*3;
            d.put(offset, (byte)mm);
            d.put(offset+1, (byte)(mm >>> 8));
            c.put(3 + y*cr + x*2, (byte)conf);
        }

        void feed(DepthRun run, long frame, long time, long scoreTime, int second) {
            run.frame(frame, true, () -> run.readPair(time, scoreTime, depth, confidence, second));
        }
    }

    @Test public void exactOuterSignalNeverBecomesDistance() {
        Fixture f = new Fixture(15, 15);
        f.set(0, 0, 512, 1);
        f.set(14, 14, 65535, 255);
        f.set(14, 0, 1, 0);
        f.set(0, 14, 0, 255);
        DepthRun r = new DepthRun();
        f.feed(r, 10, 10, 10, 0);
        assertEquals("1,0,1,0,2,2,1,1,0,0", r.aligned.grid.summary());
        assertEquals(0, r.samples);
        assertEquals(1, r.invalid);
        assertThrows(IllegalStateException.class, r::mean);
        f.set(7, 7, 700, 200);
        f.feed(r, 11, 11, 11, 1);
        assertEquals("2,1,1,1,4,4,2,2,0,0", r.aligned.grid.summary());
        assertEquals(700, r.mean());
        assertEquals(1, r.samples);
    }

    @Test public void gapPixelAndEmptyFrameAreDifferentAndAuditBudgetIsShared() {
        Fixture f = new Fixture(30, 21);
        DepthRun r = new DepthRun();
        f.feed(r, 10, 9, 9, 0);
        f.set(29, 20, 256, 255);
        f.feed(r, 11, 11, 11, 0);
        f.feed(r, 12, 12, 12, 1);
        assertEquals("1,0,0,0,0,0,0,0,1,0", r.delayed.grid.summary());
        assertEquals("2,0,0,0,0,0,0,0,1,1", r.aligned.grid.summary());
        assertEquals(0, r.samples);
        assertEquals(4, f.depth.data().position());
        assertEquals(3, f.confidence.data().position());
    }

    @Test public void onlyEligiblePairsCanSpendTheAuditOrContribute() {
        Fixture f = new Fixture(21, 21);
        DepthRun r = new DepthRun();
        f.feed(r, 10, 11, 11, 0);
        f.feed(r, 11, 11, 11, 0);
        f.feed(r, 12, 12, 11, 0);
        f.feed(r, 13, 13, 13, 0);
        assertEquals("1,0,0,0,0,0,0,0,1,0", r.aligned.grid.summary());
        assertEquals(1, r.ahead);
        assertEquals(1, r.stale);
        assertEquals(0, r.samples);
    }

    @Test public void smallPlaneStillScoresCentreAndLargePlaneSkipsFullSearch() {
        DepthRun r = new DepthRun();
        Fixture f = new Fixture(14, 19);
        f.set(7, 9, 812, 150);
        f.feed(r, 10, 10, 10, 0);
        assertEquals("0,0,0,0,0,0,0,0,0,0", r.aligned.grid.summary());
        assertEquals(812, r.mean());
        new Fixture(321, 240).feed(r, 20, 19, 19, 1);
        assertEquals("1,0,0,0,0,0,0,0,0,0", r.delayed.grid.summary());
    }

    @Test public void randomPlanesAgreeWithIndependentFullRasterOracle() {
        Random random = new Random(273);
        for (int k = 0; k < 150; k++) {
            int w = 15 + random.nextInt(40), h = 15 + random.nextInt(40);
            Fixture f = new Fixture(w, h);
            int mask = 0, valid = 0, depthOnly = 0, scoreOnly = 0;
            boolean any = false, centrePatch = false;
            for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
                int mm = random.nextInt(7) == 0 ? 8192 : 0;
                int conf = random.nextInt(11) == 0 ? 255 : 0;
                f.set(x, y, mm, conf);
                boolean ok = mm > 0 && conf > 0;
                any |= ok;
                int i = 3*x/w, j = 3*y/h;
                int midX = (int)Math.floor((i+0.5)*w/3);
                int midY = (int)Math.floor((j+0.5)*h/3);
                if (Math.abs(x-midX)>2 || Math.abs(y-midY)>2) continue;
                if (i == 1 && j == 1) centrePatch |= ok;
                else if (ok) { mask |= 1 << (i+3*j); valid++; }
                else if (mm > 0) depthOnly++;
                else if (conf > 0) scoreOnly++;
            }
            DepthRun r = new DepthRun();
            f.feed(r, 11, 10, 10, 0);
            String expectation = "1," + (centrePatch?1:0) + "," + (!centrePatch && valid>0?1:0)
                    + "," + (centrePatch && valid>0?1:0) + "," + Integer.bitCount(mask)
                    + "," + valid + "," + depthOnly + "," + scoreOnly + ","
                    + (!centrePatch && valid==0?1:0) + "," + (!centrePatch && valid==0 && any?1:0);
            assertEquals(w + "x" + h, expectation, r.delayed.grid.summary());
            assertEquals(0, r.samples);
        }
    }
}
