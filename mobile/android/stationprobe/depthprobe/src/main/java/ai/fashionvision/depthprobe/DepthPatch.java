package ai.fashionvision.depthprobe;

import java.nio.ByteBuffer;

/** Bounded read from two borrowed image planes. No buffer escapes the image scope. */
final class DepthPatch {
    private static final int RADIUS = 2;
    static final int SIDE = 2 * RADIUS + 1;
    static final int AREA = SIDE * SIDE;

    record Plane(ByteBuffer data, int width, int height, int row, int pixel, int bytes) {
        Plane {
            if (width < 1 || height < 1 || (bytes != 1 && bytes != 2) || pixel < bytes)
                throw new IllegalArgumentException();
            long line = (long)(width - 1) * pixel + bytes;
            if (line > row || (long)(height - 1) * row + line > data.remaining())
                throw new IllegalArgumentException();
        }

        int value(int x, int y) {
            if (x < 0 || y < 0 || x >= width || y >= height) throw new IllegalArgumentException();
            int index = data.position() + y * row + x * pixel;
            int low = data.get(index) & 255;
            return bytes == 1 ? low : low | ((data.get(index + 1) & 255) << 8);
        }
    }

    static DepthRun.Pixel read(long depthTime, long confidenceTime, Plane depth, Plane confidence) {
        if (depth.bytes != 2 || confidence.bytes != 1) throw new IllegalArgumentException();
        if (depth.width != confidence.width
                || depth.height != confidence.height || depth.width < SIDE || depth.height < SIDE)
            return DepthRun.Pixel.rejected(depthTime, DepthRun.Pair.SHAPE);
        if (confidenceTime <= 0)
            return DepthRun.Pixel.rejected(depthTime, DepthRun.Pair.NO_TIME);
        if (confidenceTime != depthTime)
            return DepthRun.Pixel.rejected(depthTime, confidenceTime < depthTime
                    ? DepthRun.Pair.OLDER : DepthRun.Pair.NEWER);

        int cx = depth.width / 2, cy = depth.height / 2;
        int valid = 0, upperHalf = 0;
        for (int y = cy - RADIUS; y <= cy + RADIUS; y++) {
            for (int x = cx - RADIUS; x <= cx + RADIUS; x++) {
                int score = confidence.value(x, y);
                if (score == 0 || depth.value(x, y) == 0) continue;
                valid++;
                // Descriptive split of the byte range. Never a fit threshold.
                if (score >= 128) upperHalf++;
            }
        }
        return new DepthRun.Pixel(depthTime, depth.value(cx, cy), confidence.value(cx, cy),
                valid, upperHalf);
    }
}
