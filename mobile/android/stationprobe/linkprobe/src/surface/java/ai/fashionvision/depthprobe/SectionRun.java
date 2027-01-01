package ai.fashionvision.depthprobe;

import ai.fashionvision.inferenceprobe.SurfacePose.Sites;
import ai.fashionvision.inferenceprobe.SurfacePose.Row;

/** Coverage only. No assumed range uncertainty, hidden tangent, fit or public payload. */
final class SectionRun implements AutoCloseable {
    record Lens(SensorImage image,float fx,float fy,float cx,float cy) {
        Lens {
            if (!(fx>0 && fy>0 && fx<10*image.w() && fy<10*image.h()
                    && Math.abs(fx/fy-1)<.05 && Math.abs(cx/image.w()-.5)<.1
                    && Math.abs(cy/image.h()-.5)<.1 && image.height()>image.width()))
                throw new IllegalArgumentException("intrinsics");
        }
        boolean matches(Lens other) {
            return image.equals(other.image) && Math.abs(fx-other.fx)<=1 && Math.abs(fy-other.fy)<=1
                    && Math.abs(cx-other.cx)<=1 && Math.abs(cy-other.cy)<=1;
        }
    }
    private record Sample(Sites sites,SectionSurface.Reading z) {
        boolean stable(Sample b) {
            long delta=b.z.sensorNs()-z.sensorNs();
            return delta>0 && delta<=2_000_000_000L && near(sites.upper(),b.sites.upper())
                    && near(sites.waist(),b.sites.waist())
                    && Math.abs(z.chestMm()-b.z.chestMm())<=8
                    && Math.abs(z.waistMm()-b.z.waistMm())<=8;
        }
        private static boolean near(Row a,Row b) {
            return Math.abs(a.x()-b.x())<=4 && Math.abs(a.y()-b.y())<=4
                    && Math.abs(a.span()-b.span())<=3;
        }
    }
    // Conservative motion veto only. A consistent AR transform cannot prove physical scale.
    record Mount(float x,float y,float z,float qx,float qy,float qz,float qw) {
        boolean stable(Mount b) {
            double dx=x-b.x,dy=y-b.y,dz=z-b.z;
            double dot=qx*b.qx+qy*b.qy+qz*b.qz+qw*b.qw;
            double aa=qx*qx+qy*qy+qz*qz+qw*qw;
            double bb=b.qx*b.qx+b.qy*b.qy+b.qz*b.qz+b.qw*b.qw;
            // ARCore translations are in metres. q and -q represent the same rotation.
            return Math.abs(aa-1)<.001 && Math.abs(bb-1)<.001
                    && dx*dx+dy*dy+dz*dz<=.020*.020
                    && Math.abs(dot)/Math.sqrt(aa*bb)>=Math.cos(Math.toRadians(.5));
        }
    }
    private Mount mount;
    boolean tracking(boolean tracked,Mount current) {
        if(closed || done) return false;
        if(tracked && current!=null && current.stable(mount==null?current:mount)) {
            if(mount==null) mount=current;
            return true;
        }
        if(mount!=null || tracked) close();
        return false;
    }
    boolean stopped() { return closed; }
    private Lens lens;
    private Sample prior,front;
    private long last,lastCamera,open;
    private boolean closed,done;
    private int frames,located,usable;
    private String hint="Waiting for tracking";
    private int unavailable,clock,crop,support;
    void rejection(ArCoreSections.Outcome reason) {
        switch(reason) {
            case UNAVAILABLE -> unavailable++;
            case CLOCK -> clock++;
            case CROP -> crop++;
            case SUPPORT -> support++;
            default -> { return; }
        }
    }
    String evidence() {
        if(unavailable+clock+crop+support==0) return "";
        return "\nDepth misses · absent "+unavailable+" · time "+clock+" · crop "+crop+" · filter "+support;
    }

    boolean side() { return front!=null; }
    boolean done() { return done; }

    // Refuse a different CPU image, any repeated camera time or a change of crop/lens.
    void begin(Lens current,long ns,long cameraNs,long cpuNs) {
        if(closed || done || mount==null || open!=0 || ns<=last || cameraNs<=lastCamera || cameraNs!=cpuNs
                || (lens!=null && !lens.matches(current))
                || (front!=null && ns-front.z.sensorNs()>25_000_000_000L)) {
            close();
            throw new IllegalStateException("stream");
        }
        if(lens==null) lens=current;
        open=last=ns;
        lastCamera=cameraNs;
        frames++;
    }

    void miss(String reason) {
        prior=null;
        open=0;
        hint=reason;
    }

    void accept(Sites sites,SectionSurface.Reading z) {
        if(closed || done || open==0 || sites==null) throw new IllegalStateException("no frame");
        located++;
        if(z==null || z.sensorNs()!=open) { miss("No matching reliable depth"); return; }
        open=0;
        usable++;
        Sample p=new Sample(sites,z);
        if(prior==null || !prior.stable(p)) {
            prior=p;
            hint="Hold still";
            return;
        }
        prior=null;
        if(front==null) {
            front=p;
            hint="Turn 90 degrees in place";
        } else {
            done=true;
            hint="Both views sampled · accuracy unverified";
        }
    }

    String status() {
        return (done?"":(side()?"SIDE ":"FRONT ")+(prior==null?"0/2":"1/2")+" · ")+hint
                +"\nFrames "+frames+" · rows "+located+" · depth pairs "+usable+evidence();
    }

    @Override public void close() {
        closed=true;
        prior=front=null;
        lens=null;
        mount=null;
        last=lastCamera=open=0;
        done=false;
        frames=located=usable=0;
        unavailable=clock=crop=support=0;
        hint="Cleared";
    }

    // Empty plane only. One pair per second at most. Never fit a correction on the control.
    static final class Control {
        private static final int REFERENCE_MM=2040;
        private int seen,usable,worst;
        private long last;
        void put(long ns,SectionSurface.Reading z) {
            if(ns<=last || seen>=10) throw new IllegalStateException("control");
            last=ns;
            seen++;
            if(z==null || z.sensorNs()!=ns) return;
            usable++;
            worst=Math.max(worst,Math.max(Math.abs(z.chestMm()-REFERENCE_MM),
                    Math.abs(z.waistMm()-REFERENCE_MM)));
        }
        String summary() {
            return "Wall pairs "+usable+"/10 slots · "+seen+" attempts"
                    +(usable==0?" · no error estimate":" · worst deviation "+worst+" mm from 2040 mm")
                    +"\nControl only · no calibration applied";
        }
    }
}
