package ai.fashionvision.depthprobe;

import static org.junit.Assert.*;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import org.junit.Test;

public final class SectionSurfaceTest {
    private static final float[] SITES = {.25f,.5f,.75f,.5f};
    private final SectionSurface filter = new SectionSurface();
    private static DepthPatch.Plane plane(int bytes) {
        int row = 32 * (bytes+1) + 7;
        ByteBuffer b = ByteBuffer.allocate(16*row+5).order(ByteOrder.LITTLE_ENDIAN);
        b.position(5);
        for (int y=0; y<16; y++) for (int x=0; x<32; x++) {
            int index=5+row*y+x*(bytes+1);
            if (bytes==2) b.putShort(index,(short)((x<16?1683:1718)+(y-8)%3));
            else b.put(index,(byte)226);
        }
        return new DepthPatch.Plane(b,32,16,row,bytes+1,bytes);
    }
    private final DepthPatch.Plane z=plane(2), c=plane(1);
    private static int pos(DepthPatch.Plane p,int x,int y) {
        return p.data().position()+p.row()*y+p.pixel()*x;
    }
    private SectionSurface.Reading take(long ns) {
        return filter.take(ns,ns,ns,z,c,SITES);
    }
    @Test public void twoSitesAndPaddedBuffers() {
        assertEquals(new SectionSurface.Reading(42,1683,1718),take(42));
        assertEquals(5,z.data().position());
        assertEquals(5,c.data().position());
        assertNull(take(42));
        assertNull(take(41));
        filter.close();
        assertNull(take(43));
    }
    @Test public void missingOrDelayedAndReplayed() {
        assertNull(filter.take(1,1,1,null,c,SITES));
        assertNull(filter.take(3,2,2,z,c,SITES));
        assertNull(filter.take(4,4,3,z,c,SITES));
        assertNull(filter.take(5,6,6,z,c,SITES));
        assertNull(take(6));
        assertNotNull(take(7));
    }
    @Test public void rejectBadLocationAndRegister() {
        assertNull(filter.take(1,1,1,z,c,new float[]{Float.NaN,.5f,.7f,.5f}));
        assertNull(filter.take(2,2,2,z,c,new float[]{.5f,.5f,.52f,.5f}));
        assertNull(filter.take(3,3,3,z,c,new float[]{0,.5f,.7f,.5f}));
        assertNull(filter.take(4,4,4,z,new DepthPatch.Plane(c.data(),30,16,c.row(),2,1),SITES));
        assertNull(filter.take(5,5,5,c,z,SITES));
    }
    @Test public void noPartialResult() {
        c.data().put(pos(c,24,8),(byte)191);
        assertNull(take(1));
        c.data().put(pos(c,24,8),(byte)255);
        z.data().putShort(pos(z,8,8),(short)0);
        assertNull(take(2));
        z.data().putShort(pos(z,8,8),(short)1683);
        z.data().putShort(pos(z,9,8),(short)2000);
        assertNull(take(3));
    }
    @Test public void sparseRegionAndZeroPlane() {
        for (int y=6; y<8; y++) for (int x=6; x<=10; x++) c.data().put(pos(c,x,y),(byte)0);
        assertNull(take(1));
        java.util.Arrays.fill(z.data().array(),(byte)0);
        assertNull(take(2));
    }
}
