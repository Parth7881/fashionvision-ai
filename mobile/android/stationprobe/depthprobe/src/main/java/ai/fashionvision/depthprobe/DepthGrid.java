package ai.fashionvision.depthprobe;

/** Diagnostic counts only. Neither plane nor any position or distance is retained. */
final class DepthGrid {
    private static final int SEARCH_LIMIT = 320 * 240;
    private int scanned, centreHits, outerOnly, both, patches, valid, depthOnly, confidenceOnly;
    private int searches, outside;

    record Sample(int patches, int valid, int depthOnly, int confidenceOnly,
                  boolean searched, boolean outside) {}

    // The centre 5x5 has already been examined by DepthPatch. At least 15 pixels
    // per axis are needed for three disjoint windows centred in equal thirds.
    static Sample inspect(DepthPatch.Plane depth, DepthPatch.Plane confidence,
                          boolean centreHit, boolean allowSearch) {
        int w = depth.width(), h = depth.height();
        if (w < 3 * DepthPatch.SIDE || h < 3 * DepthPatch.SIDE) return null;
        int patches = 0, valid = 0, depthOnly = 0, confidenceOnly = 0;
        for (int j = 0; j < 3; j++) {
            int top = anchor(h, j) - DepthPatch.SIDE / 2;
            for (int i = 0; i < 3; i++) {
                if (i == 1 && j == 1) continue;
                int left = anchor(w, i) - DepthPatch.SIDE / 2;
                int before = valid;
                for (int y = top; y < top + DepthPatch.SIDE; y++) {
                    for (int x = left; x < left + DepthPatch.SIDE; x++) {
                        boolean d = depth.value(x, y) > 0;
                        boolean c = confidence.value(x, y) > 0;
                        if (d && c) valid++;
                        else if (d) depthOnly++;
                        else if (c) confidenceOnly++;
                    }
                }
                if (valid != before) patches++;
            }
        }
        boolean search = allowSearch && !centreHit && valid == 0 && (long)w * h <= SEARCH_LIMIT;
        return new Sample(patches, valid, depthOnly, confidenceOnly, search,
                search && hasAnyPixel(depth, confidence));
    }

    private static int anchor(int size, int index) {
        return (int)((2L * index + 1) * size / 6);
    }

    private static boolean hasAnyPixel(DepthPatch.Plane depth, DepthPatch.Plane confidence) {
        for (int y = 0; y < depth.height(); y++)
            for (int x = 0; x < depth.width(); x++)
                if (confidence.value(x, y) > 0 && depth.value(x, y) > 0) return true;
        return false;
    }

    void add(Sample sample, boolean centreHit) {
        if (sample == null) return;
        scanned++;
        if (centreHit) centreHits++;
        if (sample.valid > 0) {
            if (centreHit) both++;
            else outerOnly++;
        }
        patches += sample.patches;
        valid += sample.valid;
        depthOnly += sample.depthOnly;
        confidenceOnly += sample.confidenceOnly;
        if (sample.searched) searches++;
        if (sample.outside) outside++;
    }

    String summary() {
        return scanned + "," + centreHits + "," + outerOnly + "," + both + "," + patches
                + "," + valid + "," + depthOnly + "," + confidenceOnly + "," + searches + "," + outside;
    }
}
