package ai.fashionvision.depthprobe;

import android.media.Image;
import com.google.ar.core.Coordinates2d;
import com.google.ar.core.Frame;
import com.google.ar.core.TrackingState;
import com.google.ar.core.exceptions.NotYetAvailableException;

/** Optional foreground diagnostic. Camera and session ownership stay with the caller. */
final class ArCoreSections implements AutoCloseable {
    private final SectionSurface filter = new SectionSurface();
    private boolean stopped;
    private long attempted;
    enum Outcome { UNAVAILABLE, CLOCK, CROP, SUPPORT, ACCEPTED, STOPPED }
    private Outcome outcome=Outcome.UNAVAILABLE;
    Outcome outcome() { return outcome; }

    // Both sites and rectified silhouette spans must come from this exact ARCore image.
    record Sites(long frameNs, float chestX, float chestY, float waistX, float waistY,
                 double chestSpanPx, double waistSpanPx) {}

    SingleLensStudy.View observe(Frame frame, Sites sites) {
        if (sites == null || !(sites.chestSpanPx > 0 && sites.waistSpanPx > 0)
                || !Double.isFinite(sites.chestSpanPx) || !Double.isFinite(sites.waistSpanPx))
            return null;
        SectionSurface.Reading z = read(frame, sites.frameNs, sites.chestX, sites.chestY,
                sites.waistX, sites.waistY);
        return z == null ? null : new SingleLensStudy.View(z, sites.chestSpanPx, sites.waistSpanPx);
    }

    // Input points must already be site-checked in the original, unrotated CPU image.
    // CameraX timestamps and screen/preview coordinates are not accepted here.
    SectionSurface.Reading read(Frame frame, long sitesNs, float chestX, float chestY,
                                float waistX, float waistY) {
        if (stopped || frame == null) return null;
        try {
            return acquire(frame,sitesNs,chestX,chestY,waistX,waistY);
        } catch (RuntimeException invalid) {
            close();
            return null;
        }
    }

    private SectionSurface.Reading acquire(Frame frame, long sitesNs, float chestX, float chestY,
                                           float waistX, float waistY) {
        if (frame.getCamera().getTrackingState() != TrackingState.TRACKING) {
            close();
            return null;
        }
        long ns = frame.getTimestamp();
        outcome=Outcome.CLOCK;
        if (ns <= attempted || sitesNs != ns) return null;
        attempted = ns;
        int[] size = frame.getCamera().getImageIntrinsics().getImageDimensions();
        float[] xy = {chestX, chestY, waistX, waistY};
        outcome=Outcome.CROP;
        for (int i=0; i<4; i++)
            if (!(xy[i] >= 0 && xy[i] < size[i%2])) return null;
        float[] uv = new float[4];
        try (Image depth = frame.acquireRawDepthImage16Bits();
             Image confidence = frame.acquireRawDepthConfidenceImage()) {
            if (!DepthImages.fullFrame(depth) || !DepthImages.fullFrame(confidence)) return null;
            frame.transformCoordinates2d(Coordinates2d.IMAGE_PIXELS, xy,
                    Coordinates2d.TEXTURE_NORMALIZED, uv);
            long zTime=depth.getTimestamp(), scoreTime=confidence.getTimestamp();
            SectionSurface.Reading reading=filter.take(ns, zTime, scoreTime,
                    DepthImages.plane(depth,2), DepthImages.plane(confidence,1), uv);
            outcome=reading!=null?Outcome.ACCEPTED:
                    (zTime!=ns || scoreTime!=ns?Outcome.CLOCK:Outcome.SUPPORT);
            return reading;
        } catch (NotYetAvailableException unavailable) {
            outcome=Outcome.UNAVAILABLE;
            return null;
        }
    }

    boolean stopped() { return stopped; }

    @Override public void close() {
        stopped = true;
        outcome=Outcome.STOPPED;
        filter.close();
    }
}
