package ai.fashionvision.depthprobe;

import java.util.Arrays;

/** One tracked ARCore stream, one attempt. Never returns a centre or hidden surface. */
final class SectionSurface implements AutoCloseable {
    record Reading(long sensorNs, int chestMm, int waistMm) {}
    private long previousFrame;
    private long previousDepth;
    private boolean closed;

    // Synthetic acceptance filters, not metric uncertainty bounds.
    private static final int MIN_SCORE = 192;
    private static final int MIN_SUPPORT = 18;
    private static final int MAX_SPREAD_MM = 8;

    private static int sample(DepthPatch.Plane z, DepthPatch.Plane confidence, int x, int y) {
        if (x < 2 || y < 2 || x >= z.width()-2 || y >= z.height()-2) return 0;
        int[] mm = new int[25];
        int n = 0;
        for (int j = y-2; j <= y+2; j++) {
            for (int i = x-2; i <= x+2; i++) {
                int value = z.value(i,j);
                if (confidence.value(i,j) < MIN_SCORE || value==0) {
                    if (i == x && j == y) return 0;
                    continue;
                }
                if (value < 1000 || value > 3500) return 0;
                mm[n++] = value;
            }
        }
        if (n < MIN_SUPPORT) return 0;
        Arrays.sort(mm,0,n);
        if (mm[n-1]-mm[0] > MAX_SPREAD_MM) return 0;
        return (mm[(n-1)/2]+mm[n/2]+1)/2;
    }

    // UV pairs come from the matching CPU image, transformed to depth texture space.
    // A timestamp is spent even if that frame fails, including future depth updates.
    Reading take(long frameNs, long depthNs, long scoreNs, DepthPatch.Plane depth,
                 DepthPatch.Plane confidence, float[] uv) {
        if (closed || frameNs <= previousFrame) return null;
        previousFrame = frameNs;
        if (depthNs <= previousDepth) return null;
        previousDepth = depthNs;
        if (depthNs != frameNs || depthNs != scoreNs || uv == null || uv.length != 4
                || depth == null || confidence == null || depth.bytes() != 2 || confidence.bytes() != 1
                || depth.width() != confidence.width() || depth.height() != confidence.height()) return null;
        for (float v : uv) if (!(v >= 0 && v < 1)) return null;
        int cx = (int)(uv[0]*depth.width()), cy = (int)(uv[1]*depth.height());
        int wx = (int)(uv[2]*depth.width()), wy = (int)(uv[3]*depth.height());
        // A portrait phone may deliver a rotated sensor plane.
        if (Math.abs(cx-wx)<5 && Math.abs(cy-wy)<5) return null;
        int chest = sample(depth,confidence,cx,cy);
        int waist = sample(depth,confidence,wx,wy);
        return chest == 0 || waist == 0 ? null : new Reading(frameNs,chest,waist);
    }

    @Override public void close() {
        closed = true;
        previousFrame = previousDepth = 0;
    }
}
