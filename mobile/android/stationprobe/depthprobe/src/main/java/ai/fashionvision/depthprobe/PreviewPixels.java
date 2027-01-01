package ai.fashionvision.depthprobe;

/** Display-only YUV conversion. No image or pixel array enters the depth sampler. */
final class PreviewPixels {
    static final int EXPIRY_MS = 700;

    static boolean current(long start, long now, long stamp, long previous) {
        return stamp > previous && now >= start && now - start < EXPIRY_MS;
    }

    // CPU-image positions corresponding to the top left, top right and bottom left
    // corners of the displayed view. Use the current ARCore crop and rotation.
    static void fill(int[] out, int w, int h, float[] corners, DepthPatch.Plane y,
                     DepthPatch.Plane u, DepthPatch.Plane v) {
        if (w <= 0 || h <= 0 || (long)w*h > out.length || corners.length != 6
                || u.width() != (y.width()+1)/2 || u.height() != (y.height()+1)/2
                || u.width() != v.width() || u.height() != v.height())
            throw new IllegalArgumentException();
        float dx = corners[2]-corners[0], dy = corners[3]-corners[1];
        float ex = corners[4]-corners[0], ey = corners[5]-corners[1];
        for (int i=0; i<4; i++) {
            float x = corners[0] + (i&1)*dx + (i>>1)*ex;
            float row = corners[1] + (i&1)*dy + (i>>1)*ey;
            if (!Float.isFinite(x) || !Float.isFinite(row) || x < -1 || row < -1
                    || x > y.width()+1 || row > y.height()+1)
                throw new IllegalArgumentException();
        }
        if (Math.abs(dx*ey-dy*ex) < 1) throw new IllegalArgumentException();
        for (int j=0; j<h; j++) {
            float x0 = corners[0] + ex*(j+0.5f)/h;
            float y0 = corners[1] + ey*(j+0.5f)/h;
            for (int i=0; i<w; i++) {
                int px = Math.max(0, Math.min(y.width()-1, (int)(x0 + dx*(i+0.5f)/w)));
                int py = Math.max(0, Math.min(y.height()-1, (int)(y0 + dy*(i+0.5f)/w)));
                int luma = 298 * (y.value(px,py)-16) + 128;
                int cb = u.value(px/2,py/2)-128, cr = v.value(px/2,py/2)-128;
                out[j*w+i] = 0xff000000 | clip(luma+409*cr)<<16
                        | clip(luma-100*cb-208*cr)<<8 | clip(luma+516*cb);
            }
        }
    }

    private static int clip(int value) { return Math.min(255, Math.max(0, value >> 8)); }
}
