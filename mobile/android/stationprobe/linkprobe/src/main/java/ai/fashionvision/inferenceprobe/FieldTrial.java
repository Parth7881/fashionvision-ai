package ai.fashionvision.inferenceprobe;

import java.util.Arrays;
import java.util.Locale;
import java.util.function.BooleanSupplier;

/**
 * Controlled engineering trial only. Scale comes from three marks beside the
 * subject, never a target value. No storage, store DTO or chart lookup here.
 */
final class FieldTrial implements AutoCloseable {
    static final class Retry extends RuntimeException {
        Retry(String message) { super(message); }
    }
    static void need(boolean valid, String hint) {
        if (!valid) throw new Retry(hint);
    }
    record Scale(double x, double y, double pitch, double spanMm, double targetX, double targetY, double lowerX,
                 double planePitch) {
        Scale(double x,double y,double pitch,double spanMm,double targetX,double targetY,double lowerX) {
            this(x,y,pitch,spanMm,targetX,targetY,lowerX,0);
        }
        double bodyPitch() { return planePitch>0?planePitch:pitch; }
        boolean same(Scale b) {
            return Math.abs(x-b.x)<=3 && Math.abs(y-b.y)<=3
                    && Math.abs(pitch/b.pitch-1)<=.006;
        }
    }

    // Isolated solid magenta squares on the left. Lime markers to their right.
    // Flood only coloured pixels. Reject excess colour rather than allocating
    // an unbounded component list or selecting a favourable subset.
    static Scale readScale(byte[] rgb,int w,int h,boolean rigid) {
        return readScale(rgb,w,h,rigid,false);
    }

    static Scale readScale(byte[] rgb,int w,int h,boolean rigid,boolean paired) {
        need(!(rigid && paired),"Check reference mode");
        need(w>=300 && h>=500 && w<h && h<=4096 && rgb.length==3*w*h,"Use portrait framing");
        byte[] map=new byte[w*h];
        int[] queue=new int[w*h/30];
        int[] xs=new int[7],ys=new int[7];
        try {
            for(int i=0;i<map.length;i++) {
                int r=rgb[3*i]&255,g=rgb[3*i+1]&255,b=rgb[3*i+2]&255;
                if(i%w<w*.34 && r>115 && b>110 && Math.min(r,b)>g+65 && Math.abs(r-b)<95)
                    map[i]=1;
                else if(i%w>w*.34 && g>115 && g>Math.max(r,b)+65) map[i]=2;
            }
            int refs=0,targets=0;
            for(int i=0;i<map.length;i++) {
                byte color=map[i];
                if(color==0) continue;
                int n=1,left=w,right=0,top=h,bottom=0;
                queue[0]=i;
                map[i]=0;
                for(int j=0;j<n;j++) {
                    int k=queue[j],x=k%w,y=k/w;
                    left=Math.min(left,x); right=Math.max(right,x);
                    top=Math.min(top,y); bottom=Math.max(bottom,y);
                    for(int step=0;step<4;step++) {
                        int m=switch(step) {case 0 -> k-w;case 1 -> k+w;case 2 -> x==0?-1:k-1;
                            default -> x==w-1?-1:k+1;};
                        if(m<0 || m>=map.length || map[m]!=color) continue;
                        need(n<queue.length,"Remove extra bright colours");
                        queue[n++]=m; map[m]=0;
                    }
                }
                int dx=right-left+1,dy=bottom-top+1;
                if(n<Math.max(25,w*h/20000)) continue;
                need(left>1 && top>1 && bottom<h-2 && right<w-2 && dx<=w*.09
                        && dy<=w*.09 && dx>=.55*dy && dy>=.55*dx && n>=.52*dx*dy,
                        "Use separate solid square marks");
                int k=color==1?refs++:3+targets++;
                need(refs<=3 && targets<=(rigid?4:paired?3:2),"Remove extra coloured marks");
                xs[k]=(left+right)/2; ys[k]=(top+bottom)/2;
            }
            need(refs==3,"Show three pink marks on the left");
            int length=ys[2]-ys[0];
            need(length>=.32*h && Math.abs(2*ys[1]-ys[0]-ys[2])<=.012*length
                    && Math.abs(xs[2]-xs[0])<=.015*length
                    && Math.abs(2*xs[1]-xs[0]-xs[2])<=.01*length,"Level phone. Check 50 cm gaps");
            double pitch=1000.0/length;
            if(paired) {
                int rail=ys[5]-ys[3];
                int left=Math.min(xs[3],Math.min(xs[4],xs[5]));
                int right=Math.max(xs[3],Math.max(xs[4],xs[5]));
                need(targets==3 && left>.75*w && rail>=400 && length>=400
                        && right-left<=.01*rail && Math.abs(2*ys[4]-ys[3]-ys[5])<=.01*rail,
                        "Show three aligned green reference squares on the right");
                return new Scale(xs[1],ys[1],pitch,0,left,ys[4],right,1000.0/rail);
            }
            if(rigid) {
                need(targets==4,"Depth unchecked. Show 4 green marks, 28 cm in from both ends");
                // Two independent local spans must agree with the reference plane.
                // Allow 2% on each 280 mm check and between checks. Never correct
                // the outer span using a test answer or a suspect reference.
                need(length>=400,"Move closer. Keep all marks in view");
                int minX=xs[3],maxX=xs[3];
                for(int k=4;k<=6;k++) {
                    minX=Math.min(minX,xs[k]); maxX=Math.max(maxX,xs[k]);
                }
                need((maxX-minX)*pitch<=15,"Align all four green marks vertically");
                double upper=(ys[4]-ys[3])*pitch,lower=(ys[6]-ys[5])*pitch;
                double tolerance=280*.02;
                need(Math.abs(upper-280)<=tolerance && Math.abs(lower-280)<=tolerance
                        && Math.abs(upper-lower)<=tolerance,
                        "Scale mismatch. Check depth and both 28 cm gaps");
                need((ys[6]-ys[3])*pitch>=650,"Use a span of at least 65 cm");
                return new Scale(xs[1],ys[1],pitch,(ys[6]-ys[3])*pitch,xs[3],ys[3],xs[6]);
            }
            need(targets==2 || targets==0,"Show both green marks");
            if(targets==2) need((ys[4]-ys[3])*pitch>=65
                    && Math.abs(xs[4]-xs[3])*pitch<=130,"Align green marks");
            return new Scale(xs[1],ys[1],pitch,(ys[4]-ys[3])*pitch,xs[3],ys[3],xs[4]);
        } finally {
            Arrays.fill(map,(byte)0); Arrays.fill(queue,0);
            Arrays.fill(xs,0); Arrays.fill(ys,0);
        }
    }

    private final PosePipeline.Net detector,landmarks;
    synchronized PosePipeline.Observation observePixels(byte[] rgb,int w,int h) {
        if (closed || rigid || width!=0 || station!=null || outline!=null || landmarks==null)
            throw new IllegalStateException("mode");
        return PosePipeline.observe(rgb,w,h,0,detector,landmarks);
    }
    private final boolean rigid;
    private StationScale station;
    private java.util.function.Consumer<int[]> onSections;

    // One local receiver for the store build. Never parse the human-readable report.
    synchronized void onSections(java.util.function.Consumer<int[]> receiver) {
        if (width!=0 || station==null || station.paired() || closed || onSections!=null || receiver==null)
            throw new IllegalStateException("station");
        onSections=receiver;
    }
    private Scale priorScale;
    private BodySection.View priorView,front,firstFront;
    private long last,frontAt;
    // Scoped camera exposure identifiers. Never interpret them as UTC.
    private java.util.function.Consumer<long[]> onFrames;
    private long previousNs,firstNs,secondNs,currentNs;

    synchronized void onFrames(java.util.function.Consumer<long[]> receiver) {
        if (closed || width!=0 || onSections==null || onFrames!=null || receiver==null)
            throw new IllegalStateException("frame mode");
        onFrames=receiver;
    }

    synchronized void exposure(long ns) {
        if (onFrames==null || closed || ns<=currentNs) {
            close();
            throw new IllegalStateException("camera clock");
        }
        currentNs=ns;
    }
    private boolean closed;
    private OutlinePair outline;
    private WallStrips strips;
    private boolean wallFound;
    private int width,height,rotation;
    String hint="Hold still";

    FieldTrial(boolean rigid,PosePipeline.Net detector,PosePipeline.Net landmarks) {
        this.rigid=rigid;
        this.detector=detector;
        this.landmarks=landmarks;
    }

    synchronized void useStation(StationScale checked) {
        if(checked==null || rigid || outline!=null || width!=0 || closed || station!=null
                || priorView!=null || front!=null)
            throw new IllegalStateException("station");
        station=checked;
    }

    synchronized void outlineOnly() {
        if (!ai.fashionvision.linkprobe.BuildConfig.SUPERVISED_TRIAL
                || rigid || width!=0 || closed || outline!=null) throw new IllegalStateException("mode");
        outline=new OutlinePair();
    }

    boolean turning() { return outline!=null ? outline.side() : front!=null; }
    long deadline(long sessionEnd) {
        if(outline!=null) return outline.deadline(sessionEnd);
        return front==null?sessionEnd:Math.min(frontAt+25000,sessionEnd);
    }
    String progress() {
        if(outline!=null) return outline.progress();
        return rigid || closed ? "" : (turning()?"SIDE ":"FRONT ")+(priorView==null?"0/2":"1/2");
    }

    void checkWall() {
        if(outline==null || closed || width!=0) throw new IllegalStateException("mode");
        strips=new WallStrips();
    }

    String wallStatus() {
        return strips==null ? "" : wallFound ? "Wall 3/3" : "Wall unconfirmed";
    }

    synchronized String sample(byte[] rgb,int w,int h,int angle,long now,BooleanSupplier active) {
        if(closed || !active.getAsBoolean()) return null;
        if(width!=0 && (w!=width || h!=height || angle!=rotation)) {
            close();
            throw new IllegalStateException("stream changed");
        }
        width=w; height=h; rotation=angle;
        if(outline!=null) {
            try { outline.checkTime(now); }
            catch(IllegalStateException failure) { close(); throw failure; }
        }
        checkTurnTime(now);
        byte[] upright=PosePipeline.rotate(rgb,w,h,angle);
        int cols=angle%180==0?w:h, rows=angle%180==0?h:w;
        PosePipeline.Observation pose=null;
        try {
            if(outline!=null) {
                if(!active.getAsBoolean()) return null;
                if(strips!=null) {
                    strips.check(upright,cols,rows,now);
                    wallFound=strips.seen();
                }
                try {
                    pose=PosePipeline.observe(upright,cols,rows,0,detector,landmarks);
                } catch(IllegalStateException e) {
                    if(e.getMessage()!=null && e.getMessage().startsWith("weak landmark presence:"))
                        throw new Retry("Keep head and feet visible");
                    throw e;
                }
                if(!active.getAsBoolean()) return null;
                boolean wasSide=turning();
                String result=outline.accept(BodySection.outline(pose,cols,rows,wasSide),now);
                hint=!wasSide && turning() ? "Turn sideways, elbows up" : "Hold still";
                if(result!=null) {
                    if(strips!=null) result+="\n"+wallStatus();
                    close();
                }
                return result;
            }
            Scale scale=readScale(upright,cols,rows,rigid,station!=null && station.paired());
            if(station!=null) station.checkPlane(scale);
            if(!active.getAsBoolean()) return null;
            if(rigid) {
                if(acceptScale(scale,now)) {
                    String result=String.format(Locale.ROOT,"Object only · %.1f mm between outer marks. Scale checks agree, depth unverified.",scale.spanMm);
                    close();
                    return result;
                }
                hint="Keep phone and marks still";
                return null;
            }
            pose=PosePipeline.observe(upright,cols,rows,0,detector,landmarks);
            if(!active.getAsBoolean()) return null;
            return acceptView(BodySection.read(upright,pose,cols,rows,scale,front!=null),now);
        } catch(Retry retry) {
            if(outline!=null) outline.miss();
            priorScale=null;
            priorView=null;
            hint=(front==null?"":"Front held · ")+retry.getMessage();
            return null;
        } finally {
            Arrays.fill(upright,(byte)0);
            if(pose!=null) {
                if(pose.mask!=null) Arrays.fill(pose.mask,0);
                for(double[] xy:pose.xy) Arrays.fill(xy,0);
                for(double[] c:pose.confidence) Arrays.fill(c,0);
            }
        }
    }

    private boolean acceptScale(Scale s,long now) {
        boolean stable=priorScale!=null && now>last && now-last<=2000
                && s.same(priorScale) && Math.abs(s.spanMm-priorScale.spanMm)<=5
                && Math.hypot(s.targetX-priorScale.targetX,s.targetY-priorScale.targetY)<=3;
        priorScale=s;
        last=now;
        return stable;
    }

    private void checkTurnTime(long now) {
        if(front!=null && (now<=frontAt || now-frontAt>25000)) {
            close();
            throw new IllegalStateException("expired pair");
        }
    }

    String acceptView(BodySection.View view,long now) {
        if(closed) throw new IllegalStateException("closed");
        if(station!=null) station.checkPlane(view.scale());
        checkTurnTime(now);
        need(view.side()==(front!=null),"Check view order");
        boolean stable=priorView!=null && now>last && now-last<=2500 && priorView.stable(view);
        BodySection.View previous=priorView;
        long priorNs=previousNs;
        if(onFrames!=null && currentNs<=priorNs) {
            close();
            throw new IllegalStateException("missing exposure");
        }
        previousNs=currentNs;
        priorView=view;
        last=now;
        hint=front==null?"Hold front still":"Front held · hold side still";
        if(!stable) return null;
        priorView=null;
        if(front==null) {
            firstFront=previous;
            front=view;
            firstNs=priorNs;
            secondNs=currentNs;
            frontAt=now;
            hint="Front held · turn sideways and keep arms clear";
            return null;
        }
        try {
            String result=BodySection.report(front,view,station,firstFront,previous);
            if(onSections!=null) {
                need(!front.marked() && !view.marked(),"Use automatic sites only");
                int[] spans=new int[8];
                int i=0;
                for(var sample:new BodySection.View[]{firstFront,front,previous,view}) {
                    spans[i++]=(int)Math.round(sample.upper().mm()*10);
                    spans[i++]=(int)Math.round(sample.waist().mm()*10);
                }
                if(onFrames!=null)
                    onFrames.accept(new long[]{firstNs,secondNs,priorNs,currentNs});
                onSections.accept(spans);
            }
            close();
            return result;
        } catch(Retry mismatch) {
            // A refusal must never enter the UI's successful result branch.
            firstFront=front=null;
            frontAt=0;
            hint=mismatch.getMessage()+" · reset to FRONT";
            return null;
        }
    }

    @Override public synchronized void close() {
        if(strips!=null) strips.clear();
        wallFound=false;
        if(outline!=null) outline.close();
        closed=true;
        priorScale=null;
        priorView=front=firstFront=null;
        station=null;
        onSections=null;
        onFrames=null;
        previousNs=firstNs=secondNs=currentNs=0;
        frontAt=last=0;
    }
}
