package ai.fashionvision.depthprobe;

import static org.junit.Assert.*;
import java.nio.ByteBuffer;
import org.junit.Test;

public final class PreviewPixelsTest {
    static DepthPatch.Plane plane(int width, int height, int row, int stride, int... values) {
        ByteBuffer b = ByteBuffer.allocateDirect(3 + (height-1)*row + (width-1)*stride + 1);
        b.position(3);
        for (int i = 0; i < values.length; i++)
            b.put(3 + i/width*row + i%width*stride, (byte)values[i]);
        return new DepthPatch.Plane(b.asReadOnlyBuffer(), width, height, row, stride, 1);
    }

    @Test public void displayRotationAndCropUseTransformedAxes() {
        var y = plane(4, 2, 6, 1, 16, 235, 235, 16, 235, 16, 16, 235);
        var uv = plane(2, 1, 4, 2, 128, 128);
        int[] out = new int[4];
        PreviewPixels.fill(out, 2, 2, new float[]{1,0, 3,0, 1,2}, y, uv, uv);
        assertArrayEquals(new int[]{-1,-1,0xff000000,0xff000000}, out);
        PreviewPixels.fill(out, 2, 2, new float[]{1,2, 1,0, 3,2}, y, uv, uv);
        assertArrayEquals(new int[]{0xff000000,-1,0xff000000,-1}, out);
        PreviewPixels.fill(out, 2, 2, new float[]{3,2, 1,2, 3,0}, y, uv, uv);
        assertArrayEquals(new int[]{0xff000000,0xff000000,-1,-1}, out);
        PreviewPixels.fill(out, 2, 2, new float[]{3,0, 3,2, 1,0}, y, uv, uv);
        assertArrayEquals(new int[]{-1,0xff000000,-1,0xff000000}, out);
        assertEquals(3, y.data().position());
    }

    @Test public void planarAndStridedChromaAreNotSwapped() {
        var y = plane(4,2,5,1, 82,82,41,41, 82,82,41,41);
        var u = plane(2,1,3,2, 90,240);
        var v = plane(2,1,2,1, 240,110);
        int[] out = new int[2];
        PreviewPixels.fill(out,2,1,new float[]{0,0, 4,0, 0,2},y,u,v);
        assertEquals(0xffff0100, out[0]);
        assertEquals(0xff0000ff, out[1]);
    }

    @Test public void staleOrInvalidFramesCannotReplaceTheView() {
        assertFalse(PreviewPixels.current(1000, 1800, 7, 6));
        assertFalse(PreviewPixels.current(1000, 1001, 7, 7));
        assertTrue(PreviewPixels.current(1000, 1001, 8, 7));
        var y = plane(2,2,2,1, 0,0,0,0);
        var uv = plane(1,1,1,1, 128);
        for (float[] invalid : new float[][]{{0,0,0,0,0,0}, {0,0,2,0,Float.NaN,2},
                {0,0,4,0,0,2}}) {
            assertThrows(IllegalArgumentException.class, () ->
                    PreviewPixels.fill(new int[4],2,2,invalid,y,uv,uv));
        }
    }
}
