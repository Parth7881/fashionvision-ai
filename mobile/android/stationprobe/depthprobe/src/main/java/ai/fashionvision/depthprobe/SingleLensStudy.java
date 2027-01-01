package ai.fashionvision.depthprobe;

/**
 * Centre-aligned, rigid, elliptical section with a quarter turn.
 * This is a sensitivity experiment only. No station report, sizes or hidden surface.
 */
final class SingleLensStudy {
    record View(SectionSurface.Reading visible, double chestPx, double waistPx) {}
    record Interval(double widthLow, double widthHigh, double depthLow, double depthHigh) {}
    record Study(Interval chest, Interval waist) {}

    // For focal length f, near visible distance n and unknown thickness D,
    // the two silhouette tangents yield W = span/f * sqrt(n*(n+D)).
    // The side view supplies the complementary equation with W and D swapped.
    private static double axis(double span, double f, double near, double thickness) {
        return (span/f)*Math.sqrt(near*(near+thickness));
    }

    private static Interval section(double x, double y, int front, int side, double f,
                                    double pxError, double focalError, double rangeError) {
        double fMin=f-focalError, fMax=f+focalError;
        if (!(x>pxError && y>pxError && Math.max(x,y)+pxError<fMin
                && Math.min(front,side)-rangeError>=1000
                && Math.max(front,side)+rangeError<=3500)) return null;
        double lowW=0, highW=800, lowD=0, highD=800;
        for (int step=0; step<24; step++) {
            double nextLow=axis(x-pxError,fMax,front-rangeError,lowD);
            double nextHigh=axis(x+pxError,fMin,front+rangeError,highD);
            lowD=axis(y-pxError,fMax,side-rangeError,lowW);
            highD=axis(y+pxError,fMin,side+rangeError,highW);
            lowW=nextLow;
            highW=nextHigh;
        }
        if (!(lowW>=80 && lowD>=80 && highW<800 && highD<800
                && (highW-lowW)/(highW+lowW)<=0.01
                && (highD-lowD)/(highD+lowD)<=0.01)) return null;
        return new Interval(lowW,highW,lowD,highD);
    }

    static Study estimate(View front, View side, double focalPx, double pxError,
                          double focalErrorPx, double rangeErrorMm) {
        if (front==null || side==null || front.visible==null || side.visible==null
                || front.visible.sensorNs()<=0 || side.visible.sensorNs()<=front.visible.sensorNs()
                || side.visible.sensorNs()-front.visible.sensorNs()>60_000_000_000L
                || !(focalPx>focalErrorPx && focalPx<=100000 && pxError>0
                && focalErrorPx>0 && rangeErrorMm>0)) return null;
        Interval chest=section(front.chestPx,side.chestPx,front.visible.chestMm(),
                side.visible.chestMm(),focalPx,pxError,focalErrorPx,rangeErrorMm);
        Interval waist=section(front.waistPx,side.waistPx,front.visible.waistMm(),
                side.visible.waistMm(),focalPx,pxError,focalErrorPx,rangeErrorMm);
        return chest==null || waist==null ? null : new Study(chest,waist);
    }

    private SingleLensStudy() {}
}
