package ai.fashionvision.inferenceprobe;

/** Registered 800-square synthetic frames only. All outputs are pixels, never a body size. */
final class Torso {
    private static final int N = 800;
    private static final int STEP = 4; // sampling pitch on the pinned display plane
    private Torso() {}

    static final class Refusal extends IllegalArgumentException {
        Refusal(String reason) { super(reason); }
    }

    record Profile(int pair, boolean side, boolean waist, double shoulder, double hip,
                   int start, double[] spans) {}
    record Result(int row, double width, double depth, double ellipse, double low, double high) {}

    /** One section, one pair. Takes ownership of profile arrays. Never keep a mask here. */
    static final class Pending implements AutoCloseable {
        private Profile front;
        private boolean closed;

        synchronized void start(Profile value) {
            if (closed || front != null || value == null || value.side) {
                close();
                wipe(value);
                throw new Refusal("sequence");
            }
            front = value;
        }

        synchronized Result finish(Profile side) {
            try {
                require(!closed && front != null && side != null, "sequence");
                return match(front,side);
            } finally {
                wipe(side);
                close();
            }
        }

        private static void wipe(Profile p) {
            if (p != null) java.util.Arrays.fill(p.spans,0);
        }

        @Override public synchronized void close() {
            closed = true;
            wipe(front);
            front = null;
        }
    }

    /** Map both source-space products of observe() to the registered upright square. */
    static PosePipeline.Observation upright(PosePipeline.Observation raw, int clockwise) {
        require(raw != null && raw.mask != null && raw.mask.length == N*N && raw.xy.length == 33,
                "frame");
        require(clockwise >= 0 && clockwise < 360 && clockwise % 90 == 0, "rotation");
        if (clockwise == 0) return raw;
        double[][] xy = new double[33][];
        for (int i = 0; i < xy.length; i++) {
            double x = raw.xy[i][0], y = raw.xy[i][1];
            xy[i] = switch (clockwise) {
                case 90 -> new double[]{N-1-y,x};
                case 180 -> new double[]{N-1-x,N-1-y};
                default -> new double[]{y,N-1-x};
            };
        }
        float[] mask = new float[N*N];
        for (int y=0; y<N; y++) for (int x=0; x<N; x++) {
            int dest = switch (clockwise) {
                case 90 -> x*N+N-1-y;
                case 180 -> N*N-1-(y*N+x);
                default -> (N-1-x)*N+y;
            };
            mask[dest] = raw.mask[y*N+x];
        }
        return new PosePipeline.Observation(xy,raw.confidence,mask);
    }

    private static void require(boolean condition, String reason) {
        if (!condition) throw new Refusal(reason);
    }

    private static boolean visible(PosePipeline.Observation o, int i) {
        return o.confidence[i][0] > .5 && o.confidence[i][1] > .5;
    }

    static Profile profile(byte[] rgb, PosePipeline.Observation o, int pair, boolean side, boolean waist) {
        require(pair >= 0 && o != null && o.xy.length == 33 && o.confidence.length == 33
                && rgb.length == N*N*3 && o.mask != null && o.mask.length == N*N, "frame");
        double[][] p = o.xy;
        for (int i = 0; i < 33; i++) {
            for (double c : o.confidence[i]) require(c >= 0 && c <= 1, "confidence");
            for (double coord : p[i]) require(coord > 0 && coord < N, "point");
        }
        int top = N, bottom = -1;
        for (int i = 0; i < o.mask.length; i++) {
            float v = o.mask[i];
            require(v >= 0 && v <= 1, "probability");
            if (v <= .5f) continue;
            require(i%N >= 8 && i%N < N-8, "clipped");
            top = Math.min(top, i/N);
            bottom = Math.max(bottom, i/N);
        }
        int height = bottom - top + 1;
        require(top >= 8 && bottom < N-8 && height >= .42*N && Math.abs(bottom-760) <= 8,
                "framing");
        double sx = (p[11][0]+p[12][0])/2, sy = (p[11][1]+p[12][1])/2;
        double hx = (p[23][0]+p[24][0])/2, hy = (p[23][1]+p[24][1])/2;
        require(visible(o,0) && p[0][1] > top && p[0][1] < top+.18*height
                && p[0][1] < sy && hy-sy > .15*height && Math.abs(hx-sx) < .08*height
                && Math.abs(p[11][1]-p[12][1]) < .06*height, "posture");
        int chains = 0;
        for (int i = 0; i < 2; i++) {
            if (visible(o,11+i) && visible(o,23+i) && visible(o,25+i) && visible(o,27+i)
                    && p[25+i][1] - p[23+i][1] > .1*height
                    && p[27+i][1] - p[25+i][1] > .1*height
                    && Math.abs(p[27+i][1]-760) < .09*height) chains++;
        }
        require(chains >= (side ? 1 : 2), "legs");
        double shoulders = (p[11][0]-p[12][0])/height;
        double hips = (p[23][0]-p[24][0])/height;
        double nose = (p[0][0]-sx)/height;
        if (side) {
            for (int i : new int[]{7,8,29,30,31,32}) require(visible(o,i), "heading");
            double heading = (p[0][0]-(p[7][0]+p[8][0])/2)/height;
            double sign = Math.signum(heading);
            require(Math.abs(shoulders) < .085 && Math.abs(hips) < .045
                    && Math.abs(p[7][0]-p[8][0]) < .025*height && Math.abs(heading) > .025
                    && sign*nose > .025 && sign*(p[31][0]-p[29][0]) > .045*height
                    && sign*(p[32][0]-p[30][0]) > .045*height, "side");
        } else {
            require(shoulders > .14 && hips > .075 && Math.abs(nose) < .06, "front");
        }
        int clear = 0;
        for (int i = 13; i <= 14; i++) {
            for (int k : new int[]{i,i+2}) {
                if (o.confidence[k][0] > .5) {
                    require(visible(o,k) && p[k][1] < sy+.22*(hy-sy)-2*STEP, "arm");
                }
            }
            if (visible(o,i) && visible(o,i+2)) clear++;
        }
        require(clear >= (side ? 1 : 2), "arms");
        int start = STEP*(int)Math.ceil((sy+(waist ? .54 : .22)*(hy-sy))/STEP);
        int stop = STEP*(int)Math.floor((sy+(waist ? .81 : .48)*(hy-sy))/STEP);
        require(stop-start >= 6*STEP && start > 0 && stop < N-1, "band");
        double[] spans = new double[(stop-start)/STEP+1];
        for (int i = 0; i < spans.length; i++) {
            int y = start + STEP*i;
            int x = (int)Math.rint(sx+(hx-sx)*(y-sy)/(hy-sy));
            spans[i] = width(rgb, o.mask, x, y);
            if (i > 0) require(Math.abs(spans[i]-spans[i-1]) <= 6, "discontinuity");
        }
        return new Profile(pair,side,waist,sy,hy,start,spans);
    }

    private static double median(double a, double b, double c) {
        return Math.max(Math.min(a,b), Math.min(Math.max(a,b),c));
    }

    private static double width(byte[] rgb, float[] mask, int x, int y) {
        double[] row = new double[N];
        for (int i = 0; i < N; i++) {
            int j = y*N+i;
            row[i] = median(mask[j-N],mask[j],mask[j+N]);
        }
        require(row[x] >= .8, "missing");
        int left = -1, right = -1, outer = -1, inner = -1;
        for (double t : new double[]{.3,.5,.7}) {
            int a = -1, b = -1;
            for (int i = 0; i < N; i++) {
                if (row[i] < t) continue;
                if (a < 0) a = i;
                else require(b == i, "obstruction");
                b = i+1;
            }
            require(a >= 8 && b <= N-8, "edge");
            if (t == .3) { outer = a; inner = b; }
            if (t == .5) { left = a; right = b; }
            require(a-outer <= 8 && inner-b <= 8, "soft mask");
        }
        double a = edge(rgb,left,y), b = edge(rgb,right,y);
        require(a < x && x < b && b-a >= 16, "span");
        return b-a;
    }

    private static int gray(byte[] rgb, int pixel) {
        int i = pixel*3;
        return (299*(rgb[i]&255)+587*(rgb[i+1]&255)+114*(rgb[i+2]&255)+500)/1000;
    }

    private static double edge(byte[] rgb, int guess, int y) {
        double[] r = new double[16];
        for (int i = 0; i < r.length; i++) {
            int j = y*N+guess-8+i;
            r[i] = median(gray(rgb,j-N),gray(rgb,j),gray(rgb,j+N));
        }
        double a = median(r[0],r[1],r[2]), b = median(r[13],r[14],r[15]);
        require(Math.abs(a-b) >= 32, "contrast");
        double hit = -1;
        for (int i = 0; i < 15; i++) {
            double u = (r[i]-a)/(b-a), v = (r[i+1]-a)/(b-a);
            if ((u >= .5) == (v >= .5)) continue;
            require(hit < 0 && i >= 2 && i < 13 && v-u >= .15, "ambiguous edge");
            hit = guess-8+i+(.5-u)/(v-u);
        }
        require(hit >= 0, "no edge");
        return hit;
    }

    private static double smooth(Profile p, int y) {
        int i = (y-p.start)/STEP;
        return median(p.spans[i-1],p.spans[i],p.spans[i+1]);
    }

    static Result match(Profile a, Profile b) {
        require(!a.side && b.side && a.pair == b.pair && a.waist == b.waist
                && Math.abs(a.shoulder-b.shoulder) <= 12 && Math.abs(a.hip-b.hip) <= 12, "pair");
        int start = Math.max(a.start,b.start)+STEP;
        int end = Math.min(a.start+STEP*(a.spans.length-2),b.start+STEP*(b.spans.length-2));
        require(end-start >= STEP*4, "overlap");
        Result[] rows = new Result[(end-start)/STEP+1];
        double best = Double.NEGATIVE_INFINITY;
        double sign = a.waist ? -1 : 1;
        for (int i = 0; i < rows.length; i++) {
            int y = start+STEP*i;
            rows[i] = geometry(y,smooth(a,y),smooth(b,y));
            best = Math.max(best,sign*rows[i].ellipse);
        }
        int first = -1, last = -1;
        for (int i = 0; i < rows.length; i++) {
            if (best-sign*rows[i].ellipse > 1) continue;
            if (first == -1) first = i;
            else require(last+1 == i, "level");
            last = i;
        }
        require(first > 0 && last < rows.length-1 && last-first < 3, "level");
        // Both views must support this extremum, not a compromise between
        // disjoint peaks that happens to yield a sharp sum.
        Result r = rows[(first+last)/2];
        for (Result other : rows) {
            require(sign*(other.width-r.width) <= 1 && sign*(other.depth-r.depth) <= 1, "mismatch");
        }
        return r;
    }

    static Result geometry(int y, double w, double d) {
        require(w > 0 && d > 0 && w < N && d < N, "dimensions");
        // Independent ellipse calculation by numerical integration.
        double sum = 0;
        for (int i = 0; i < 128; i++) {
            double t = (i+.5)*Math.PI/256;
            sum += Math.hypot(w*Math.sin(t),d*Math.cos(t));
        }
        return new Result(y,w,d,Math.PI*sum/128,2*Math.hypot(w,d),2*(w+d));
    }
}
