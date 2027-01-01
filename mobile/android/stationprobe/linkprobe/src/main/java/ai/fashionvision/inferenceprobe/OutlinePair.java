package ai.fashionvision.inferenceprobe;

import static ai.fashionvision.inferenceprobe.FieldTrial.need;

/** Two stable segmentation samples per pose. Never converts pixels to physical units. */
final class OutlinePair implements AutoCloseable {
    private static final long SIDE_MS=25_000L;
    static final class SideTimeout extends IllegalStateException {}
    record Sample(boolean side,int x,int y,int height,int width,double shoulderToFloor) {
        boolean steady(Sample other) {
            int drift=Math.max(4,height/60);
            return side==other.side && Math.abs(x-other.x)<=drift && Math.abs(y-other.y)<=drift
                    && Math.abs(height-other.height)<=2*drift
                    && Math.abs(shoulderToFloor-other.shoulderToFloor)<=2*drift
                    && Math.abs(width-other.width)<=Math.max(3,width/20);
        }
    }
    private Sample front, previous;
    private long last, turned;
    private boolean closed;

    boolean side() { return front!=null; }
    String progress() {
        if(closed) return "";
        return (side()?"SIDE ":"FRONT ")+(previous==null?"0/2":"1/2");
    }
    boolean expired(long now) { return side() && (now<=turned || now-turned>SIDE_MS); }
    long deadline(long sessionEnd) { return side()?Math.min(turned+SIDE_MS,sessionEnd):sessionEnd; }
    void checkTime(long now) {
        if(closed || (side() && now<=turned)) throw new IllegalStateException("closed or invalid time");
        if(expired(now)) throw new SideTimeout();
    }
    void miss() { previous=null; }

    String accept(Sample sample,long now) {
        checkTime(now);
        need(sample.side==side(),"Check view order");
        boolean stable=previous!=null && now>last && now-last<=2500 && sample.steady(previous);
        last=now;
        previous=sample;
        if(!stable) return null;
        previous=null;
        if(!side()) {
            front=sample;
            turned=now;
            return null;
        }
        // Hands can rise above the head during the turn. Compare the visible
        // shoulder-to-floor span instead, retaining full silhouette checks per view.
        need(Math.abs(front.shoulderToFloor-sample.shoulderToFloor)<=front.shoulderToFloor*.08,
                "Scale changed · keep the same distance");
        need(Math.abs(front.y-sample.y)<=front.height*.06,"Frame shifted · keep phone height fixed");
        String result="Front "+front.width+" px · Side "+sample.width+" px";
        close();
        return result;
    }

    @Override public void close() {
        front=previous=null;
        last=turned=0;
        closed=true;
    }
}
