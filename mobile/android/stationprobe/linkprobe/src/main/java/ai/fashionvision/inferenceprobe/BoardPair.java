package ai.fashionvision.inferenceprobe;

import java.util.Arrays;

/** One serial worker. Take the second stable profile in each view, never the closest to truth. */
final class BoardPair implements AutoCloseable {
    private final Torso.Pending pending = new Torso.Pending();
    private Torso.Profile previous;
    private boolean side, closed;
    private long last = -1, frontAt;

    boolean needsSide() { return side; }

    void miss() {
        wipe(previous);
        previous = null;
    }

    private static void wipe(Torso.Profile profile) {
        if (profile != null) Arrays.fill(profile.spans(),0);
    }

    private static boolean stable(Torso.Profile a,Torso.Profile b) {
        if (a.pair()!=b.pair() || Math.abs(a.shoulder()-b.shoulder())>4 ||
                Math.abs(a.hip()-b.hip())>4) return false;
        int start = Math.max(a.start(), b.start());
        int end = Math.min(a.start()+4*a.spans().length, b.start()+4*b.spans().length);
        if (end-start<28) return false;
        for (int y=start;y<end;y+=4) {
            if (!(Math.abs(a.spans()[(y-a.start())/4]-b.spans()[(y-b.start())/4])<=4)) return false;
        }
        return true;
    }

    Torso.Result add(Torso.Profile current,long now) {
        if (closed || now<=last || (side && now-frontAt>20000) || current.waist()) {
            wipe(current);
            close();
            throw new Torso.Refusal("sequence");
        }
        boolean consecutive = now-last<=2000;
        last=now;
        if (current.side()!=side) {
            wipe(current);
            miss();
            return null;
        }
        boolean held = previous!=null && consecutive && stable(previous,current);
        miss();
        if (!held) {
            previous=current;
            return null;
        }
        if (!side) {
            pending.start(current);
            frontAt=now;
            side=true;
            return null;
        }
        closed=true;
        return pending.finish(current);
    }

    @Override public void close() {
        closed=true;
        miss();
        pending.close();
    }
}
