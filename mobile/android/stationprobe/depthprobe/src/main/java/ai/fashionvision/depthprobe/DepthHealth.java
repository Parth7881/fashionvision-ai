package ai.fashionvision.depthprobe;

/** Transport diagnostics only. No images are paired here, no value can enter DepthRun. */
final class DepthHealth {
    static final class Channel {
        private int bucket = -1, inspected, nonzero;

        // Includes reprojected and rejected frames. This says only whether this
        // stream transported any nonzero pixel, independently of the others.
        void inspect(int second, DepthPatch.Plane plane) {
            if (second <= bucket || second >= 15 || (long)plane.width() * plane.height() > 640 * 480)
                return;
            bucket = second;
            inspected++;
            for (int y = 0; y < plane.height(); y++) {
                for (int x = 0; x < plane.width(); x++) {
                    if (plane.value(x, y) != 0) {
                        nonzero++;
                        return;
                    }
                }
            }
        }

        String summary() { return inspected + "," + nonzero; }
    }

    final Channel raw = new Channel(), confidence = new Channel(), full = new Channel();
    private long highest;
    private int tiny, subMs, under16, under33, larger;
    private int unavailable, same, earlier, later;

    void clock(long frame, long android, long depth) {
        if (depth <= highest) return;
        highest = depth;
        if (depth <= frame || frame <= 0) return;
        long lead = depth - frame;
        if (lead < 100_000L) tiny++;
        else if (lead < 1_000_000L) subMs++;
        else if (lead < 16_000_000L) under16++;
        else if (lead < 33_000_000L) under33++;
        else larger++;
        if (android <= 0) unavailable++;
        else if (depth == android) same++;
        else if (depth < android) earlier++;
        else later++;
    }

    String report() {
        return "lead=" + tiny + "," + subMs + "," + under16 + "," + under33 + "," + larger
                + " android=" + unavailable + "," + same + "," + earlier + "," + later
                + " raw=" + raw.summary() + " confidence=" + confidence.summary()
                + " full=" + full.summary();
    }
}
