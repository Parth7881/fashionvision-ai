package ai.fashionvision.depthprobe;

import java.nio.ByteBuffer;

/** One uninterrupted observation window. Retain only counts and scalar statistics. */
final class DepthRun {
    enum Pair { OK, MISSING_CONFIDENCE, CROP, SHAPE, NO_TIME, OLDER, NEWER }
    record Pixel(long timestamp, int mm, int confidence, int valid, int upperHalf,
                 Pair pair, DepthGrid.Sample grid) {
        Pixel(long timestamp, int mm, int confidence, int valid, int upperHalf, Pair pair) {
            this(timestamp, mm, confidence, valid, upperHalf, pair, null);
        }

        Pixel(long timestamp, int mm, int confidence, int valid, int upperHalf) {
            this(timestamp, mm, confidence, valid, upperHalf, Pair.OK);
        }

        // Scalar fixtures use only the centre pixel.
        Pixel(long timestamp, int mm, int confidence) {
            this(timestamp, mm, confidence, mm > 0 && confidence > 0 ? 1 : 0,
                    mm > 0 && confidence >= 128 ? 1 : 0);
        }

        static Pixel missingConfidence(long timestamp) {
            return new Pixel(timestamp, 0, 0, 0, 0, Pair.MISSING_CONFIDENCE);
        }

        static Pixel rejected(long timestamp, Pair reason) {
            if (reason == null || reason == Pair.OK) throw new IllegalArgumentException();
            return new Pixel(timestamp, 0, 0, 0, 0, reason);
        }

        boolean hasCentre() { return mm != 0 && confidence != 0; }
    }

    static final class Coverage {
        final DepthGrid grid = new DepthGrid();
        private int paired, centre, neighbourOnly, valid, upperHalf, missing;
        private int crop, shape, noTime, older, newer, bothZero, noDepth, noConfidence;

        void add(Pixel p) {
            switch (p.pair) {
                case MISSING_CONFIDENCE -> missing++;
                case CROP -> crop++;
                case SHAPE -> shape++;
                case NO_TIME -> noTime++;
                case OLDER -> older++;
                case NEWER -> newer++;
                case OK -> {
                    grid.add(p.grid, p.valid > 0);
                    paired++;
                    if (p.hasCentre()) centre++;
                    else {
                        if (p.valid > 0) neighbourOnly++;
                        if (p.mm == 0 && p.confidence == 0) bothZero++;
                        else if (p.mm == 0) noDepth++;
                        else noConfidence++;
                    }
                    valid += p.valid;
                    upperHalf += p.upperHalf;
                }
            }
        }

        String summary() {
            int unpaired = crop + shape + noTime + older + newer;
            return paired + "," + centre + "," + neighbourOnly + "," + valid + ","
                    + upperHalf + "," + missing + "," + unpaired;
        }

        String reasons() {
            return crop + "," + shape + "," + noTime + "," + older + "," + newer + ","
                    + bothZero + "," + noDepth + "," + noConfidence;
        }
    }

    final Coverage aligned = new Coverage();
    final Coverage delayed = new Coverage();
    private static final long[] LAG_NS = {1_000_000L, 16_000_000L, 33_000_000L, 67_000_000L, 100_000_000L};
    private final int[] histogram = new int[LAG_NS.length + 1];
    interface Read { Pixel pixel(); }
    static final class LostTracking extends IllegalStateException {}
    static final class InvalidTime extends IllegalArgumentException {}

    private boolean tracking, ended;
    private long previous, total;
    private long newestDepth;
    private int lastSearchSecond = -1;
    private int late, priorMatches, cursor;
    // The last 120 tracked camera times stay in memory for one run only.
    // No frame, pose or pixel data is kept for retroactive alignment.
    private final long[] history = new long[120];
    int frames, samples, stale, unavailable, invalid, waiting, ahead;
    int min = Integer.MAX_VALUE, max;

    // Called synchronously by the frame reader while both images are still open.
    Pixel readPair(long time, long confidenceTime, DepthPatch.Plane depth,
                   DepthPatch.Plane confidence, int second) {
        Pixel p = DepthPatch.read(time, confidenceTime, depth, confidence);
        if (p.pair != Pair.OK || time <= newestDepth || time > previous) return p;
        DepthGrid.Sample sample = DepthGrid.inspect(depth, confidence, p.valid > 0,
                second > lastSearchSecond);
        if (sample != null && sample.searched()) lastSearchSecond = second;
        return new Pixel(time, p.mm, p.confidence, p.valid, p.upperHalf, p.pair, sample);
    }

    void frame(long time, boolean tracked, Read read) {
        if (ended || (tracking && !tracked)) {
            ended = true;
            throw new LostTracking();
        }
        if (time <= previous) return;
        previous = time;
        frames++;
        if (!tracked) {
            waiting++;
            return;
        }
        tracking = true;
        Pixel p = read.pixel();
        if (p != null && p.timestamp > newestDepth && p.timestamp < time) {
            for (long t : history) {
                if (t == p.timestamp) {
                    priorMatches++;
                    break;
                }
            }
        }
        history[cursor] = time;
        cursor = (cursor + 1) % history.length;
        if (p == null) {
            unavailable++;
        } else if (p.timestamp <= 0) {
            throw new InvalidTime();
        } else if (p.mm < 0 || p.mm > 65535
                || p.confidence < 0 || p.confidence > 255 || p.pair == null
                || p.valid < (p.hasCentre() ? 1 : 0)
                || p.valid > DepthPatch.AREA - (p.hasCentre() ? 0 : 1)
                || p.upperHalf < 0 || p.upperHalf > p.valid
                || (p.pair != Pair.OK && (p.mm != 0 || p.confidence != 0 || p.valid != 0))) {
            throw new IllegalArgumentException();
        } else if (p.timestamp <= newestDepth) {
            stale++;
        } else {
            newestDepth = p.timestamp;
            // Reject this update and any replay of it, even when a later camera
            // frame catches up. Never pair, time-shift or score the rejected data.
            if (p.timestamp > time) {
                ahead++;
                return;
            }
            if (p.timestamp != time) {
                long lag = time - p.timestamp;
                int bin = 0;
                while (bin < LAG_NS.length && lag >= LAG_NS[bin]) bin++;
                histogram[bin]++;
                delayed.add(p);
                late++;
                stale++;
                return;
            }
            aligned.add(p);
            if (p.pair != Pair.OK || !p.hasCentre()) {
                invalid++;
                return;
            }
            total += p.mm;
            samples++;
            min = Math.min(min, p.mm);
            max = Math.max(max, p.mm);
        }
    }

    String counts() {
        return "frames=" + frames + " waiting=" + waiting + " missing=" + unavailable
                + " late=" + late + " repeated=" + (stale - late)
                + " invalid=" + invalid + " fresh=" + samples;
    }

    String lagBins() {
        StringBuilder result = new StringBuilder();
        for (int n : histogram) {
            if (result.length() != 0) result.append(',');
            result.append(n);
        }
        return result.toString();
    }

    int lateCount() { return late; }

    int delayedCentreCount() { return delayed.centre; }

    int neighbourOnlyCount() { return aligned.neighbourOnly + delayed.neighbourOnly; }

    String report() {
        return counts() + " prior=" + priorMatches + " lag=" + lagBins() + " exact=" + aligned.summary()
                + " delayed=" + delayed.summary() + " exactReasons=" + aligned.reasons()
                + " delayedReasons=" + delayed.reasons() + " ahead=" + ahead
                + " exactGrid=" + aligned.grid.summary() + " delayedGrid=" + delayed.grid.summary();
    }

    int mean() {
        if (samples == 0) throw new IllegalStateException();
        return (int) Math.round((double) total / samples);
    }

    static int centre(ByteBuffer data, int width, int height, int row, int pixel, int bytes) {
        return new DepthPatch.Plane(data, width, height, row, pixel, bytes)
                .value(width / 2, height / 2);
    }
}
