package ai.fashionvision.inferenceprobe;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import java.nio.ByteBuffer;
import java.util.Arrays;
import org.junit.Test;

/** Pure JUnit tests for the RGBA to RGB packer. No Android types are referenced. */
public class FrameRgbTest {

    private static final byte ALPHA = (byte) 0xEE;
    private static final byte PIXEL_PAD = (byte) 0xBB;
    private static final byte ROW_PAD = (byte) 0xAA;

    // Asymmetric per channel values. For the small frames used here the three ranges are
    // disjoint and far below 0xAA, so a swapped channel, a transposed axis or a leaked alpha or
    // padding byte is detected.
    private static byte red(int x, int y) {
        return (byte) (0x11 + x * 2 + y);
    }

    private static byte green(int x, int y) {
        return (byte) (0x31 + x + y * 2);
    }

    private static byte blue(int x, int y) {
        return (byte) (0x61 + x * 3 + y);
    }

    private static int need(int w, int h, int rowStride, int pixelStride) {
        return (h - 1) * rowStride + (w - 1) * pixelStride + 3;
    }

    private static void poke(byte[] a, int i, byte v) {
        if (i >= 0 && i < a.length) {
            a[i] = v;
        }
    }

    private static byte[] frameBytes(int w, int h, int rowStride, int pixelStride, int capacity) {
        byte[] a = new byte[capacity];
        Arrays.fill(a, ROW_PAD);
        for (int y = 0; y < h; y++) {
            for (int x = 0; x < w; x++) {
                int p = y * rowStride + x * pixelStride;
                poke(a, p, red(x, y));
                poke(a, p + 1, green(x, y));
                poke(a, p + 2, blue(x, y));
                poke(a, p + 3, ALPHA);
                for (int k = 4; k < pixelStride; k++) {
                    poke(a, p + k, PIXEL_PAD);
                }
            }
        }
        return a;
    }

    /** Exact fit plane: no trailing row padding and no final alpha byte. */
    private static ByteBuffer frame(int w, int h, int rowStride, int pixelStride) {
        return ByteBuffer.wrap(
                frameBytes(w, h, rowStride, pixelStride, need(w, h, rowStride, pixelStride)));
    }

    private static byte[] expect(int left, int top, int right, int bottom) {
        byte[] e = new byte[(right - left) * (bottom - top) * 3];
        int o = 0;
        for (int y = top; y < bottom; y++) {
            for (int x = left; x < right; x++) {
                e[o] = red(x, y);
                e[o + 1] = green(x, y);
                e[o + 2] = blue(x, y);
                o += 3;
            }
        }
        return e;
    }

    private static void assertChannelRanges(byte[] out) {
        for (int i = 0; i < out.length; i += 3) {
            int r = out[i] & 0xFF;
            int g = out[i + 1] & 0xFF;
            int b = out[i + 2] & 0xFF;
            assertTrue("red at " + i + " was " + r, r >= 0x11 && r <= 0x26);
            assertTrue("green at " + i + " was " + g, g >= 0x31 && g <= 0x46);
            assertTrue("blue at " + i + " was " + b, b >= 0x61 && b <= 0x7D);
        }
    }

    private static void rejects(String why, ByteBuffer src, int w, int h, int rowStride,
            int pixelStride, int left, int top, int right, int bottom, int clockwise) {
        int position = src.position();
        int limit = src.limit();
        try {
            FrameRgb.pack(src, w, h, rowStride, pixelStride, left, top, right, bottom, clockwise);
            fail("expected rejection: " + why);
        } catch (IllegalArgumentException expected) {
            assertEquals(why, position, src.position());
            assertEquals(why, limit, src.limit());
        }
    }

    @Test
    public void packsTightFrameAsRgbOnly() {
        int w = 4, h = 3, ps = 4, rs = w * ps;
        byte[] out = FrameRgb.pack(frame(w, h, rs, ps), w, h, rs, ps, 0, 0, w, h, 0);
        assertEquals(w * h * 3, out.length);
        assertArrayEquals(expect(0, 0, w, h), out);
        assertChannelRanges(out);
    }

    @Test
    public void dropsAlphaRowPaddingAndWidePixelStride() {
        int w = 4, h = 3, ps = 7, rs = w * ps + 11;
        byte[] out = FrameRgb.pack(frame(w, h, rs, ps), w, h, rs, ps, 0, 0, w, h, 0);
        assertArrayEquals(expect(0, 0, w, h), out);
        assertChannelRanges(out);
        byte[] tight = FrameRgb.pack(frame(w, h, w * 4, 4), w, h, w * 4, 4, 0, 0, w, h, 0);
        assertArrayEquals(tight, out);
    }

    @Test
    public void cropsAtOffsets() {
        int w = 6, h = 5, ps = 5, rs = w * ps + 3;
        ByteBuffer src = frame(w, h, rs, ps);
        byte[] out = FrameRgb.pack(src, w, h, rs, ps, 2, 1, 5, 4, 0);
        assertEquals(3 * 3 * 3, out.length);
        assertArrayEquals(expect(2, 1, 5, 4), out);
        assertChannelRanges(out);
    }

    @Test
    public void cropsSinglePixelAtEachCorner() {
        int w = 6, h = 5, ps = 6, rs = w * ps + 2;
        ByteBuffer src = frame(w, h, rs, ps);
        assertArrayEquals(expect(0, 0, 1, 1), FrameRgb.pack(src, w, h, rs, ps, 0, 0, 1, 1, 0));
        assertArrayEquals(expect(w - 1, 0, w, 1),
                FrameRgb.pack(src, w, h, rs, ps, w - 1, 0, w, 1, 0));
        assertArrayEquals(expect(0, h - 1, 1, h),
                FrameRgb.pack(src, w, h, rs, ps, 0, h - 1, 1, h, 0));
        assertArrayEquals(expect(w - 1, h - 1, w, h),
                FrameRgb.pack(src, w, h, rs, ps, w - 1, h - 1, w, h, 0));
    }

    @Test
    public void nonZeroPositionIsTheOrigin() {
        int w = 4, h = 3, ps = 4, rs = w * ps + 2;
        byte[] body = frameBytes(w, h, rs, ps, need(w, h, rs, ps));
        byte[] backing = new byte[7 + body.length + 5];
        Arrays.fill(backing, ROW_PAD);
        System.arraycopy(body, 0, backing, 7, body.length);
        ByteBuffer src = ByteBuffer.wrap(backing);
        src.position(7);
        byte[] out = FrameRgb.pack(src, w, h, rs, ps, 1, 1, w, h, 0);
        assertArrayEquals(expect(1, 1, w, h), out);
        assertChannelRanges(out);
        assertEquals(7, src.position());
        assertEquals(backing.length, src.limit());
    }

    @Test
    public void acceptsDirectAndReadOnlyBuffersAndLeavesThemUnchanged() {
        int w = 5, h = 4, ps = 6, rs = w * ps + 9;
        byte[] body = frameBytes(w, h, rs, ps, need(w, h, rs, ps));
        ByteBuffer direct = ByteBuffer.allocateDirect(body.length);
        direct.put(body);
        direct.clear();
        ByteBuffer readOnly = direct.asReadOnlyBuffer();
        byte[] expected = expect(0, 0, w, h);

        assertArrayEquals(expected, FrameRgb.pack(direct, w, h, rs, ps, 0, 0, w, h, 90));
        assertArrayEquals(expected, FrameRgb.pack(readOnly, w, h, rs, ps, 0, 0, w, h, 90));

        assertTrue(readOnly.isReadOnly());
        assertEquals(0, direct.position());
        assertEquals(body.length, direct.limit());
        assertEquals(0, readOnly.position());
        assertEquals(body.length, readOnly.limit());
        byte[] after = new byte[body.length];
        direct.duplicate().get(after);
        assertArrayEquals(body, after);
    }

    @Test
    public void rotationIsValidatedButNeverApplied() {
        int w = 4, h = 3, ps = 4, rs = w * ps;
        byte[] expected = expect(0, 0, w, h);
        for (int clockwise : new int[] {0, 90, 180, 270}) {
            byte[] out = FrameRgb.pack(frame(w, h, rs, ps), w, h, rs, ps, 0, 0, w, h, clockwise);
            assertArrayEquals("clockwise " + clockwise, expected, out);
        }
    }

    @Test
    public void rejectsInvalidRotation() {
        int w = 2, h = 2, ps = 4, rs = w * ps;
        for (int clockwise : new int[] {-270, -90, -1, 1, 45, 89, 91, 181, 360, 450,
                Integer.MIN_VALUE, Integer.MAX_VALUE}) {
            rejects("clockwise " + clockwise, frame(w, h, rs, ps), w, h, rs, ps, 0, 0, w, h,
                    clockwise);
        }
    }

    @Test
    public void rejectsNonPositiveFrames() {
        ByteBuffer src = ByteBuffer.allocate(4096);
        rejects("zero width", src, 0, 2, 8, 4, 0, 0, 1, 1, 0);
        rejects("zero height", src, 2, 0, 8, 4, 0, 0, 1, 1, 0);
        rejects("negative width", src, -2, 2, 8, 4, 0, 0, 1, 1, 0);
        rejects("negative height", src, 2, -2, 8, 4, 0, 0, 1, 1, 0);
    }

    @Test
    public void acceptsMaximumSideAndRejectsBeyondIt() {
        int w = 4096, h = 1, ps = 4, rs = w * ps;
        ByteBuffer src = frame(w, h, rs, ps);
        assertEquals(4096 * 3, FrameRgb.pack(src, w, h, rs, ps, 0, 0, w, h, 270).length);
        rejects("width 4097", ByteBuffer.allocate(64), 4097, 1, 4097 * 4, 4, 0, 0, 1, 1, 0);
        rejects("height 4097", ByteBuffer.allocate(64), 1, 4097, 4, 4, 0, 0, 1, 1, 0);
    }

    @Test
    public void acceptsThreeMillionPixelsAndRejectsMore() {
        int w = 2000, h = 1500, ps = 4, rs = w * ps;
        ByteBuffer big = ByteBuffer.allocate(need(w, h, rs, ps));
        assertEquals(3, FrameRgb.pack(big, w, h, rs, ps, 0, 0, 1, 1, 0).length);
        rejects("one row past the pixel cap", ByteBuffer.allocate(64), w, h + 1, rs, ps, 0, 0, 1,
                1, 0);
    }

    @Test
    public void rejectsInvalidRgbaStrides() {
        int w = 4, h = 3;
        ByteBuffer src = ByteBuffer.allocate(4096);
        for (int ps : new int[] {Integer.MIN_VALUE, -4, 0, 1, 2, 3}) {
            rejects("pixelStride " + ps, src, w, h, 64, ps, 0, 0, w, h, 0);
        }
        rejects("rowStride below the packed row", src, w, h, w * 4 - 1, 4, 0, 0, w, h, 0);
        rejects("negative rowStride", src, w, h, -16, 4, 0, 0, w, h, 0);
        int rs = w * 4;
        assertArrayEquals("rowStride equal to the packed row is valid", expect(0, 0, w, h),
                FrameRgb.pack(frame(w, h, rs, 4), w, h, rs, 4, 0, 0, w, h, 0));
    }

    @Test
    public void rejectsEmptyAndOutOfBoundsCrops() {
        int w = 5, h = 4, ps = 4, rs = w * ps + 2;
        ByteBuffer src = frame(w, h, rs, ps);
        rejects("negative left", src, w, h, rs, ps, -1, 0, w, h, 0);
        rejects("negative top", src, w, h, rs, ps, 0, -1, w, h, 0);
        rejects("right past width", src, w, h, rs, ps, 0, 0, w + 1, h, 0);
        rejects("bottom past height", src, w, h, rs, ps, 0, 0, w, h + 1, 0);
        rejects("empty columns", src, w, h, rs, ps, 2, 0, 2, h, 0);
        rejects("empty rows", src, w, h, rs, ps, 0, 3, w, 3, 0);
        rejects("inverted columns", src, w, h, rs, ps, 3, 0, 1, h, 0);
        rejects("inverted rows", src, w, h, rs, ps, 0, 3, w, 1, 0);
        rejects("right at zero", src, w, h, rs, ps, 0, 0, 0, h, 0);
    }

    @Test
    public void rejectsTruncatedBuffersAndAcceptsAnExactFit() {
        int w = 3, h = 4, ps = 4, rs = w * ps + 5;
        int needed = need(w, h, rs, ps);
        byte[] body = frameBytes(w, h, rs, ps, needed);
        assertArrayEquals("last RGB triple present without trailing row padding",
                expect(0, 0, w, h),
                FrameRgb.pack(ByteBuffer.wrap(body), w, h, rs, ps, 0, 0, w, h, 0));
        rejects("one byte short", ByteBuffer.wrap(Arrays.copyOf(body, needed - 1)), w, h, rs, ps,
                0, 0, w, h, 0);
        ByteBuffer shortLimit = ByteBuffer.wrap(Arrays.copyOf(body, needed + 8));
        shortLimit.limit(needed - 1);
        rejects("limit truncates the plane", shortLimit, w, h, rs, ps, 0, 0, w, h, 0);
        ByteBuffer shortRemaining = ByteBuffer.wrap(body);
        shortRemaining.position(1);
        rejects("position truncates the plane", shortRemaining, w, h, rs, ps, 0, 0, w, h, 0);
    }

    @Test
    public void rejectsStridesThatWouldWrapIntArithmetic() {
        ByteBuffer src = ByteBuffer.allocate(64);
        // (height - 1) * rowStride is 2^31 and would turn negative in int math.
        rejects("row stride overflow", src, 2, 3, 1073741824, 4, 0, 0, 2, 3, 0);
        // width * pixelStride is exactly 2^32 and would wrap to zero in int math.
        rejects("row width overflow", src, 4096, 2, Integer.MAX_VALUE, 1048576, 0, 0, 4096, 2, 0);
        rejects("maximum strides", src, 4096, 732, Integer.MAX_VALUE, Integer.MAX_VALUE, 0, 0,
                4096, 732, 0);
    }

    @Test
    public void leavesTheSourceContentIdentical() {
        int w = 5, h = 5, ps = 8, rs = w * ps + 13;
        byte[] body = frameBytes(w, h, rs, ps, need(w, h, rs, ps));
        byte[] untouched = Arrays.copyOf(body, body.length);
        ByteBuffer src = ByteBuffer.wrap(body);
        src.mark();
        FrameRgb.pack(src, w, h, rs, ps, 1, 2, 4, 5, 180);
        FrameRgb.pack(src, w, h, rs, ps, 0, 0, w, h, 0);
        assertArrayEquals(untouched, body);
        assertEquals(0, src.position());
        assertEquals(body.length, src.limit());
        src.reset();
        assertEquals(0, src.position());
    }

    @Test
    public void rejectsNullSource() {
        try {
            FrameRgb.pack(null, 2, 2, 8, 4, 0, 0, 2, 2, 0);
            fail("expected rejection: null source");
        } catch (NullPointerException expected) {
            // fails closed before any read
        }
    }
}
