package ai.fashionvision.inferenceprobe;

import static ai.fashionvision.inferenceprobe.FieldTrial.need;

/** Transfer a vertical reference to a parallel standing plane in a fixed,
 * rectified stream with equal axis scales. No estimate of body depth from pose.
 * Both views and both sites must lie inside the surveyed standing interval.
 */
final class StationScale {
    private final double ratio, relativeError;
    private final int wall, near, far;
    final String setup;

    private StationScale(double ratio,double relativeError,String setup) {
        this(ratio,relativeError,setup,0,0,0);
    }
    private StationScale(double ratio,double relativeError,String setup,int wall,int near,int far) {
        this.ratio=ratio;
        this.relativeError=relativeError;
        this.setup=setup;
        this.wall=wall;
        this.near=near;
        this.far=far;
    }

    boolean paired() { return wall!=0; }

    // Lab only. Never reinterpret the five fixed-plane values used by the store.
    // The independent survey bounds the holder-to-section mismatch at BOTH sites.
    // Residual includes marker spacing, lens distortion, localization beyond one
    // pixel of span error and unmodelled effects across the whole working volume.
    static StationScale parseLab(String profile) {
        if(profile==null || !profile.startsWith("P")) return parse(profile);
        String hint="Check the two-reference survey";
        need(profile.matches("P[1-9][0-9]{0,4}(,[1-9][0-9]{0,4}){4}"),hint);
        String[] fields=profile.substring(1).split(",");
        int wall=Integer.parseInt(fields[0]),near=Integer.parseInt(fields[1]);
        int far=Integer.parseInt(fields[2]),alignment=Integer.parseInt(fields[3]);
        double residual=Integer.parseInt(fields[4])/1e6;
        need(wall>=1500 && wall<=3000 && near>=1500 && near<far && far<=wall
                && wall-near<=300 && alignment<near,hint);
        double error=(1+alignment/(double)near)*(1+residual)*(400.0/399)-1;
        need(error<=.01,"Reference error exceeds 1%");
        return new StationScale(1,error,"Use the surveyed rail on the right at torso depth. "
                +"Three green squares 50 cm apart. Keep chest and waist centres within "
                +alignment+" mm of the rail in both views. The camera cannot verify alignment.",
                wall,near,far);
    }

    void checkPlane(FieldTrial.Scale scale) {
        need(paired()==(scale.planePitch()>0),"Check reference mode");
        if(!paired()) return;
        double wallPixels=1000/scale.pitch(),railPixels=1000/scale.planePitch();
        need(wallPixels>=400 && railPixels>=400
                && wall*(wallPixels-1)/(railPixels+1)>=near
                && wall*(wallPixels+1)/(railPixels-1)<=far,
                "Reference outside surveyed range");
    }

    static StationScale parse(String profile) {
        String hint="Check the station survey before capture";
        need(profile!=null && profile.length()<=29 && profile.matches("[1-9][0-9]{0,4}(,[1-9][0-9]{0,4}){4}"),hint);
        String[] fields=profile.split(",");
        // Four mm values, followed by a multiplicative scale bound in ppm.
        double reference=Integer.parseInt(fields[0]), line=Integer.parseInt(fields[1]);
        double dr=Integer.parseInt(fields[2]), dz=Integer.parseInt(fields[3]);
        double residual=Integer.parseInt(fields[4])/1_000_000.0;
        need(reference>=1500 && reference<=3000 && line>=1500 && line<=3000
                && Math.abs(reference-line)<=300 && dr<reference && dz<line,hint);
        double ratio=line/reference;
        double low=(line-dz)/(reference+dr)*(1-residual);
        double high=(line+dz)/(reference-dr)*(1+residual);
        double error=Math.max(1-low/ratio,high/ratio-1);
        need(error<=.01,"Scale uncertainty exceeds 1%. Check the station");
        return new StationScale(ratio,error,"Lens to reference "+fields[0]+" mm (±"+fields[2]
                +"). Both torso centres "+fields[1]+" mm (±"+fields[3]+").");
    }

    double convert(double apparentMm) {
        need(apparentMm>0 && Double.isFinite(apparentMm),"Invalid span");
        return apparentMm*ratio;
    }

    double error(double mm) { return mm*relativeError; }

    void requireBudget(double mm) {
        need(mm>0 && error(mm)<=10,"Scale uncertainty exceeds 10 mm. Use manual fitting");
    }
}
