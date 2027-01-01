package ai.fashionvision.stationprobe;

/** Structural availability only. Never authorizes a camera or a measurement. */
enum LensEvidence {
    CANDIDATE, INCOMPLETE, RESTRICTED, INVALID, LEGACY;

    static LensEvidence classify(float[] k, float[] d, int width, int height,
                                 boolean hasModes, boolean possiblyRestricted) {
        if (k == null || d == null || width <= 0 || height <= 0) {
            return possiblyRestricted ? RESTRICTED : INCOMPLETE;
        }
        if (!finiteFive(k) || !finiteFive(d)
                || k[0] <= 0 || k[1] <= 0 || k[2] <= 0 || k[2] >= width
                || k[3] <= 0 || k[3] >= height) {
            return INVALID;
        }
        if (!hasModes) return possiblyRestricted ? RESTRICTED : INCOMPLETE;
        return CANDIDATE;
    }

    private static boolean finiteFive(float[] values) {
        if (values.length != 5) return false;
        for (float v : values) {
            if (!Float.isFinite(v)) return false;
        }
        return true;
    }
}
