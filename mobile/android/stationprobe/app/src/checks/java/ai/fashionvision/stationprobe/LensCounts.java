package ai.fashionvision.stationprobe;

/** Counts only. Never retain lens values, identifiers, or stitch partial profiles. */
final class LensCounts {
    private final int[] totals = new int[LensEvidence.values().length];
    int legacy;
    int noIntrinsics;
    int noDistortion;
    int noArea;
    int noModes;
    int depthOutput;
    int numericPair;
    int nonzeroDistortion;
    int nonzeroSkew;

    void add(float[] k, float[] d, int width, int height, boolean modes, boolean granted) {
        if (k == null) noIntrinsics++;
        if (d == null) noDistortion++;
        if (width <= 0 || height <= 0) noArea++;
        if (!modes) noModes++;
        LensEvidence state = LensEvidence.classify(k, d, width, height, modes, !granted);
        totals[state.ordinal()]++;
        if (k != null && d != null && width > 0 && height > 0 && state != LensEvidence.INVALID) {
            numericPair++;
            if (k[4] != 0) nonzeroSkew++;
            for (float term : d) {
                if (term != 0) {
                    nonzeroDistortion++;
                    break;
                }
            }
        }
    }

    int total(LensEvidence state) {
        return state == LensEvidence.LEGACY ? legacy : totals[state.ordinal()];
    }
}
