package ai.fashionvision.inferenceprobe;

import java.nio.ByteBuffer;
import java.util.Arrays;

/** Camera-free test adapter. Only called with synthetic or pinned public pixels. */
final class CropReplay {
    private CropReplay() {}

    // Put the upright chart into a larger, padded sensor plane. Write by source coordinate,
    // independently of PosePipeline.rotate, which reads by destination coordinate.
    static byte[] pack(byte[] upright, int width, int height, int clockwise) {
        if (width < 1 || height < 1 || width > 1024 || height > 1024
                || upright == null || upright.length != width * height * 3
                || clockwise < 0 || clockwise >= 360 || clockwise % 90 != 0) {
            throw new IllegalArgumentException("Invalid replay dimensions or rotation");
        }
        boolean swap = clockwise == 90 || clockwise == 270;
        int w = swap ? height : width;
        int h = swap ? width : height;
        int left = 3, top = 5, origin = 7;
        int fullW = left + w + 4, fullH = top + h + 2;
        int row = fullW * 4 + 16;
        byte[] rgba = new byte[origin + row * fullH];
        Arrays.fill(rgba, (byte) 0xa5);
        int src = 0;
        for (int y = 0; y < height; y++) {
            for (int x = 0; x < width; x++) {
                int col = swap ? y : x;
                int line = swap ? x : y;
                if (clockwise == 180 || clockwise == 270) col = w - 1 - col;
                if (clockwise == 90 || clockwise == 180) line = h - 1 - line;
                int dst = origin + (top + line) * row + (left + col) * 4;
                rgba[dst] = upright[src++];
                rgba[dst + 1] = upright[src++];
                rgba[dst + 2] = upright[src++];
                rgba[dst + 3] = (byte) (x ^ y);
            }
        }
        ByteBuffer plane = ByteBuffer.wrap(rgba).asReadOnlyBuffer();
        plane.position(origin);
        byte[] packed = FrameRgb.pack(plane, fullW, fullH, row, 4,
                left, top, left + w, top + h, clockwise);
        // Correct a separate copy for verification. The detector must receive sensor order.
        if (plane.position() != origin || plane.limit() != rgba.length
                || !Arrays.equals(upright, PosePipeline.rotate(packed, w, h, clockwise))) {
            throw new IllegalStateException("Cropped RGBA replay differs from upright RGB");
        }
        return packed;
    }
}
