package ai.fashionvision.inferenceprobe;

import java.nio.ByteBuffer;
import java.util.Arrays;

/** Local parity only. The networks see RGB, never the expected values. */
final class OutlineReplay {
    static final String SHA256 = "365d882d846b068cb5da1e747c36520bb823d7ce4c84e58c0718cc69b8570947";

    private OutlineReplay() {}

    static void run(byte[] data, ProbeReport report, PosePipeline.Net det, PosePipeline.Net lmk) {
        Torso.Pending[] slots = new Torso.Pending[16];
        Arrays.setAll(slots, i -> new Torso.Pending());
        try {
            replay(data,report,det,lmk,slots);
        } finally {
            for (Torso.Pending slot : slots) slot.close();
        }
    }

    // Recreate a padded read-only RGBA plane. The shared CameraX packer must
    // reproduce all colours before the pose model sees any fixture pixels.
    private static byte[] fromPlane(byte[] source, int width, int height, int clockwise) {
        int stride = width*4+16;
        byte[] rgba = new byte[height*stride];
        try {
            for (int y=0; y<height; y++) for (int x=0; x<width; x++) {
                int src = (y*width+x)*3, dst = y*stride+x*4;
                rgba[dst]=source[src];
                rgba[dst+1]=source[src+1];
                rgba[dst+2]=source[src+2];
                rgba[dst+3]=(byte)255;
            }
            byte[] packed=FrameRgb.pack(ByteBuffer.wrap(rgba).asReadOnlyBuffer(),
                    width,height,stride,4,0,0,width,height,clockwise);
            if (!Arrays.equals(packed,source)) throw new IllegalStateException("packed colours");
            return packed;
        } finally {
            Arrays.fill(rgba,(byte)0);
            Arrays.fill(source,(byte)0);
        }
    }

    private static void replay(byte[] data, ProbeReport report, PosePipeline.Net det,
                               PosePipeline.Net lmk, Torso.Pending[] slots) {
        ByteBuffer input = ByteBuffer.wrap(data);
        long[] times = new long[20];
        int sections = 0, refusals = 0;
        int count = 0;
        boolean passed = true;
        for (String name : new String[] {"public", "front", "side", "front2", "side2"}) {
            int w = input.getInt();
            int h = input.getInt();
            if (w != (count == 0 ? 1000 : 800) || h != (count == 0 ? 667 : 800)) {
                throw new IllegalStateException("outline dimensions");
            }
            byte[] rgb = new byte[w * h * 3];
            input.get(rgb);
            float[] points = new float[33 * 4];
            for (int i = 0; i < points.length; i++) points[i] = input.getFloat();
            byte[] reference = new byte[w * h];
            input.get(reference);
            double minIou = 1, maxMae = 0, worstPoint = 0, worstConfidence = 0;
            for (int rotation = 0; rotation < 360; rotation += 90) {
                int sw = rotation % 180 == 0 ? w : h;
                int sh = rotation % 180 == 0 ? h : w;
                int correction = (360 - rotation) % 360;
                byte[] sensor = fromPlane(PosePipeline.rotate(rgb,w,h,rotation),sw,sh,correction);
                long start = System.nanoTime();
                PosePipeline.Observation obs;
                byte[] registered;
                try {
                    obs = PosePipeline.observe(sensor, sw, sh, correction, det, lmk);
                    times[count++] = System.nanoTime() - start;
                    registered = count > 4 ? PosePipeline.rotate(sensor,sw,sh,correction) : null;
                } finally {
                    Arrays.fill(sensor,(byte)0);
                }
                if (registered != null) try {
                    if (!Arrays.equals(registered,rgb)) throw new IllegalStateException("registration");
                    int pair = (count-5)/8;
                    boolean side = name.startsWith("side");
                    PosePipeline.Observation upright = Torso.upright(obs,correction);
                    for (int k = 0; k < 2; k++) {
                        Torso.Pending slot = slots[8*pair+2*(rotation/90)+k];
                        Torso.Profile p = Torso.profile(registered,upright,pair,side,k == 1);
                        if (!side) {
                            slot.start(p);
                            continue;
                        }
                        if (pair == 0 && k == 1) {
                            try {
                                slot.finish(p);
                                throw new IllegalStateException("invented waist level");
                            } catch (Torso.Refusal e) {
                                if (!"level".equals(e.getMessage())) throw e;
                                refusals++;
                                if (rotation==0) report.put("fv_straight_waist","refused");
                            }
                            continue;
                        }
                        Torso.Result r = slot.finish(p);
                        sections++;
                        if (rotation==0) {
                            String key = "fv_pair" + pair + (k == 0 ? "_upper_" : "_waist_");
                            report.put(key+"row_px", r.row());
                            report.put(key+"width_px", r.width());
                            report.put(key+"depth_px", r.depth());
                            report.put(key+"ellipse_px", r.ellipse());
                            report.put(key+"low_px", r.low());
                            report.put(key+"high_px", r.high());
                        }
                        // Fixed raster truth is used only after inference and matching.
                        int[] expected = pair == 0 ? new int[]{280,152,104}
                                : k == 0 ? new int[]{284,144,96} : new int[]{356,116,68};
                        passed &= r.row() == expected[0] && Math.abs(r.width()-expected[1]) <= .4
                                && Math.abs(r.depth()-expected[2]) <= .4;
                    }
                } finally {
                    Arrays.fill(registered,(byte)0);
                }
                if (obs == null) throw new IllegalStateException("missing outline " + name);
                double[] metrics = compare(obs.mask, reference, w, h, rotation);
                minIou = Math.min(minIou, metrics[0]);
                maxMae = Math.max(maxMae, metrics[1]);
                for (int i = 0; i < 33; i++) {
                    double x = points[i * 4], y = points[i * 4 + 1];
                    double sx = rotation == 0 ? x : rotation == 90 ? h - 1 - y
                            : rotation == 180 ? w - 1 - x : y;
                    double sy = rotation == 0 ? y : rotation == 90 ? x
                            : rotation == 180 ? h - 1 - y : w - 1 - x;
                    worstPoint = Math.max(worstPoint,
                            Math.hypot(obs.xy[i][0] - sx, obs.xy[i][1] - sy));
                    for (int k = 0; k < 2; k++) {
                        worstConfidence = Math.max(worstConfidence,
                                Math.abs(obs.confidence[i][k] - points[i * 4 + 2 + k]));
                    }
                }
            }
            String prefix = "fv_outline_" + name + "_";
            report.put(prefix + "iou_pct", 100 * minIou);
            report.put(prefix + "mae_pct", 100 * maxMae);
            report.put(prefix + "max_px", worstPoint);
            report.put(prefix + "max_conf_delta", worstConfidence);
            passed &= acceptable(minIou, maxMae, worstPoint, worstConfidence);
        }
        passed &= sections == 12 && refusals == 4;
        report.put("fv_pair_sections",sections);
        report.put("fv_pair_refusals",refusals);
        if (input.hasRemaining()) throw new IllegalStateException("excess outline input");
        // Blank after positives also catches stale output reuse.
        if (PosePipeline.observe(new byte[320 * 240 * 3], 320, 240, 0, det, lmk) != null) {
            throw new IllegalStateException("unexpected blank outline");
        }
        Arrays.sort(times);
        report.put("fv_outline_blank", "empty");
        report.put("fv_outline_views", count);
        report.put("fv_outline_p50_ms", (times[9] + times[10]) / 2e6);
        report.put("fv_outline_max_ms", times[times.length-1] / 1e6);
        report.put("fv_outline_status", passed ? "pass" : "fail");
        if (!passed) {
            report.put("fv_probe_status", "fail");
            report.put("fv_failure_stage", "outline");
            report.put("fv_failure_detail", "Windows reference mismatch");
        }
    }

    static boolean acceptable(double iou, double mae, double error, double delta) {
        return iou >= 0.98 && mae <= 0.01 && error <= 5 && delta <= 0.05;
    }

    // Traverse each reference row using strides in the rotated sensor plane.
    static double[] compare(float[] mask, byte[] reference, int w, int h, int rotation) {
        if (mask.length != w * h || reference.length != w * h) {
            throw new IllegalStateException("mask length mismatch");
        }
        int intersection = 0, union = 0;
        double sum = 0;
        int step = rotation == 0 ? 1 : rotation == 90 ? h : rotation == 180 ? -1 : -h;
        for (int y = 0; y < h; y++) {
            int pos = rotation == 0 ? y * w : rotation == 90 ? h - 1 - y
                    : rotation == 180 ? (h - y) * w - 1 : (w - 1) * h + y;
            for (int x = 0; x < w; x++, pos += step) {
                float actual = mask[pos];
                int expected = reference[y * w + x] & 255;
                if (!(actual >= 0 && actual <= 1)) throw new IllegalStateException("invalid mask");
                if (actual >= 0.5 && expected >= 128) intersection++;
                if (actual >= 0.5 || expected >= 128) union++;
                sum += Math.abs(actual - expected / 255.0);
            }
        }
        if (union == 0) throw new IllegalStateException("empty comparison");
        return new double[] {(double) intersection / union, sum / mask.length};
    }
}
