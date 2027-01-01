package ai.fashionvision.inferenceprobe;

import java.nio.ByteBuffer;

/**
 * Packs a cropped region of a single plane RGBA_8888 frame into tightly packed RGB bytes.
 *
 * <p>Layout follows the documented ImageAnalysis OUTPUT_IMAGE_FORMAT_RGBA_8888 contract: one
 * plane, bytes R, G, B, A at increasing addresses. Alpha, inter pixel padding and row padding
 * are dropped.
 *
 * <p>No rotation is performed here. The clockwise correction is only validated, so an invalid
 * value fails closed before any pixel is read; the caller passes it onwards.
 *
 * <p>The source buffer is never modified: position, limit and mark are untouched and only
 * absolute reads are used. src.position() is the origin of pixel (0,0). Direct and read only
 * buffers are supported.
 */
final class FrameRgb {

    private static final int MAX_SIDE = 4096;
    private static final long MAX_PIXELS = 3000000L;
    private static final int MIN_PIXEL_STRIDE = 4;

    private FrameRgb() {
    }

    /**
     * @param src         RGBA_8888 plane, origin at src.position()
     * @param width       full frame width in pixels
     * @param height      full frame height in pixels
     * @param rowStride   bytes between the starts of two rows
     * @param pixelStride bytes between the starts of two pixels, at least 4
     * @param left        crop left, inclusive
     * @param top         crop top, inclusive
     * @param right       crop right, exclusive
     * @param bottom      crop bottom, exclusive
     * @param clockwise   0, 90, 180 or 270; validated only, never applied
     * @return (right - left) * (bottom - top) * 3 bytes, row major, R then G then B
     * @throws NullPointerException     if src is null
     * @throws IllegalArgumentException if any argument is outside the contract
     */
    static byte[] pack(ByteBuffer src, int width, int height, int rowStride, int pixelStride,
            int left, int top, int right, int bottom, int clockwise) {
        if (src == null) {
            throw new NullPointerException("src");
        }
        if (clockwise != 0 && clockwise != 90 && clockwise != 180 && clockwise != 270) {
            throw new IllegalArgumentException("clockwise");
        }
        if (width <= 0 || height <= 0 || width > MAX_SIDE || height > MAX_SIDE) {
            throw new IllegalArgumentException("frame size");
        }
        if ((long) width * (long) height > MAX_PIXELS) {
            throw new IllegalArgumentException("frame pixels");
        }
        if (pixelStride < MIN_PIXEL_STRIDE) {
            throw new IllegalArgumentException("pixelStride");
        }
        if (rowStride < (long) width * (long) pixelStride) {
            throw new IllegalArgumentException("rowStride");
        }
        if (left < 0 || top < 0 || right > width || bottom > height
                || left >= right || top >= bottom) {
            throw new IllegalArgumentException("crop");
        }
        // The last RGB triple of the full frame must be readable. Trailing row padding and the
        // final alpha byte are not required. The check is long math, so nothing can wrap.
        long needed = (long) (height - 1) * (long) rowStride
                + (long) (width - 1) * (long) pixelStride + 3L;
        if (needed > src.remaining()) {
            throw new IllegalArgumentException("truncated");
        }

        // Every index below is bounded by origin + needed <= limit, so int arithmetic is safe.
        final int origin = src.position();
        final int cropWidth = right - left;
        final int cropHeight = bottom - top;
        final byte[] out = new byte[cropWidth * cropHeight * 3];
        int o = 0;
        for (int y = top; y < bottom; y++) {
            int p = origin + y * rowStride + left * pixelStride;
            for (int x = 0; x < cropWidth; x++) {
                out[o] = src.get(p);
                out[o + 1] = src.get(p + 1);
                out[o + 2] = src.get(p + 2);
                o += 3;
                p += pixelStride;
            }
        }
        return out;
    }
}
