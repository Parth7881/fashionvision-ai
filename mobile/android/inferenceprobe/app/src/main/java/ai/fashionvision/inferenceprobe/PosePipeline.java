package ai.fashionvision.inferenceprobe;

/**
 * G3 diagnostic link between the pinned pose detector and pose landmarks networks.
 *
 * <p>Dependency-free Java 17 port of the approved Windows reference pipeline. Raw model
 * tensors are supplied by the caller through {@link Net}; this class only performs the
 * preprocessing, decoding and geometry between the two networks. Both paths return
 * 33 landmark XY pixels in the original input frame. The outline path also returns
 * visibility, presence and the foreground probability plane in that same frame.
 *
 * <p>Diagnostic only: no sizing, no height, no pose readiness, no capture, no
 * persistence, no network, no Android APIs, no mutable state.
 */
public final class PosePipeline {

    /** Raw network adapter. Every tensor is flat, row-major, fp32. */
    public interface Net {
        /**
         * @param input flat input tensor, row-major (row, col, channel)
         * @return detector outputs {@code [boxes, scores]} or landmark outputs
         *         {@code [landmarks, presence, heatmap]}, each flat and row-major,
         *         plus segmentation for observe(), identified by unique element count
         */
        float[][] infer(float[] input);
    }

    static final int DET_SIZE = 224;
    static final int LMK_SIZE = 256;
    static final int NUM_BOXES = 2254;
    static final int NUM_COORDS = 12;
    static final int RAW_LANDMARKS = 39;
    static final int NUM_LANDMARKS = 33;
    static final int HM_SIZE = 64;

    private static final int HM_KERNEL = 7;
    private static final double MIN_SCORE = 0.5;
    private static final double MIN_PRESENCE = 0.5;
    private static final double HM_MIN = 0.5;
    private static final double NMS_IOU = 0.3;
    private static final double ROI_SCALE = 2.5;

    /** Fixed SSD anchor centres, normalised XY on the 224 letterbox. */
    private static final double[][] ANCHORS = anchors();

    private PosePipeline() {
        throw new AssertionError("no instances");
    }

    /**
     * Links the two networks on one frame.
     *
     * @param rgb       packed interleaved uint8 RGB, length w*h*3
     * @param w         original (unrotated) width in pixels
     * @param h         original (unrotated) height in pixels
     * @param clockwise correction rotation applied before inference: 0, 90, 180 or 270
     * @param det       pose detector network
     * @param lmk       pose landmarks network
     * @return 33x2 landmark pixels in the original frame, or null when and only when no
     *         raw detector score reaches the threshold
     * @throws IllegalArgumentException for malformed arguments
     * @throws IllegalStateException    for ambiguous detections, weak presence, a
     *                                  degenerate ROI, or malformed/non-finite model
     *                                  output, including on a blank frame
     */
    static double[][] detect(byte[] rgb, int w, int h, int clockwise, Net det, Net lmk) {
        Observation result = solve(rgb, w, h, clockwise, det, lmk, false);
        return result == null ? null : result.xy;
    }

    /** Pixel positions and row-major probabilities in the original source orientation. */
    static final class Observation {
        final double[][] xy;
        final double[][] confidence;
        final float[] mask;

        Observation(double[][] xy, double[][] confidence, float[] mask) {
            this.xy = xy;
            this.confidence = confidence;
            this.mask = mask;
        }
    }

    static Observation observe(byte[] rgb, int w, int h, int clockwise, Net det, Net lmk) {
        return solve(rgb, w, h, clockwise, det, lmk, true);
    }

    private static Observation solve(byte[] rgb, int w, int h, int clockwise,
            Net det, Net lmk, boolean outline) {
        int angle = checkAngle(clockwise);
        checkImage(rgb, w, h);
        if (det == null || lmk == null) {
            throw new IllegalArgumentException("det and lmk must be non-null");
        }

        byte[] upright = rotate(rgb, w, h, angle);
        boolean swap = angle == 90 || angle == 270;
        int uw = swap ? h : w;
        int uh = swap ? w : h;

        // Detector stage: centred square letterbox onto 224, zero padding, [-1,1] RGB.
        double side = Math.max(uw, uh);
        double[] detInv = roiInverse(uw / 2.0, uh / 2.0, side, side, 0.0, DET_SIZE, DET_SIZE);
        byte[] patch = warp(upright, uw, uh, detInv, DET_SIZE, DET_SIZE, false);
        float[] detIn = new float[DET_SIZE * DET_SIZE * 3];
        for (int i = 0; i < detIn.length; i++) {
            detIn[i] = (patch[i] & 0xFF) / 127.5f - 1.0f;
        }
        double[][] out = invoke(det, detIn,
                new int[] {NUM_BOXES * NUM_COORDS, NUM_BOXES}, "detector");

        double[][] coords = new double[NUM_BOXES][NUM_COORDS];
        double[] scores = new double[NUM_BOXES];
        int keptCount = 0;
        for (int i = 0; i < NUM_BOXES; i++) {
            double[] box = coords[i];
            int base = i * NUM_COORDS;
            for (int j = 0; j < NUM_COORDS; j++) {
                box[j] = out[0][base + j] / DET_SIZE;
            }
            box[0] += ANCHORS[i][0];
            box[1] += ANCHORS[i][1];
            for (int j = 4; j < NUM_COORDS; j += 2) {
                box[j] += ANCHORS[i][0];
                box[j + 1] += ANCHORS[i][1];
            }
            scores[i] = sigmoid(out[1][i]);
            if (scores[i] >= MIN_SCORE) {
                keptCount++;
            }
        }
        if (keptCount == 0) {
            return null; // the only non-exceptional empty result
        }
        int[] kept = new int[keptCount];
        for (int i = 0, k = 0; i < NUM_BOXES; i++) {
            if (scores[i] >= MIN_SCORE) {
                kept[k++] = i;
            }
        }

        double[][] merged = weightedNms(coords, scores, kept);
        if (merged.length != 1) {
            throw new IllegalStateException(
                    "ambiguous detection: " + merged.length + " merged clusters above threshold");
        }

        // Alignment: centre on keypoint 0, radius to keypoint 1, square side 2.5*radius.
        double[] box = merged[0];
        double[] kp0 = applyAffine(detInv, box[4] * DET_SIZE, box[5] * DET_SIZE);
        double[] kp1 = applyAffine(detInv, box[6] * DET_SIZE, box[7] * DET_SIZE);
        double dx = kp1[0] - kp0[0];
        double dy = kp1[1] - kp0[1];
        double roi = ROI_SCALE * Math.hypot(dx, dy);
        if (!finite(kp0) || !finite(kp1) || !Double.isFinite(roi) || roi < 1.0) {
            throw new IllegalStateException("degenerate alignment ROI: side=" + roi);
        }
        double theta = Math.atan2(dy, dx) + Math.PI / 2.0;

        // Landmark stage: rotated square ROI onto 256, replicated border, [0,1] RGB.
        double[] lmkInv = roiInverse(kp0[0], kp0[1], roi, roi, theta, LMK_SIZE, LMK_SIZE);
        byte[] crop = warp(upright, uw, uh, lmkInv, LMK_SIZE, LMK_SIZE, true);
        float[] lmkIn = new float[LMK_SIZE * LMK_SIZE * 3];
        for (int i = 0; i < lmkIn.length; i++) {
            lmkIn[i] = (crop[i] & 0xFF) / 255.0f;
        }
        int heat = HM_SIZE * HM_SIZE * RAW_LANDMARKS;
        double[][] lmkOut = invoke(lmk, lmkIn, outline
                ? new int[] {RAW_LANDMARKS * 5, 1, heat, LMK_SIZE * LMK_SIZE}
                : new int[] {RAW_LANDMARKS * 5, 1, heat}, "landmark");

        double presence = lmkOut[1][0];
        if (presence < MIN_PRESENCE) {
            throw new IllegalStateException("weak landmark presence: " + presence);
        }
        double[][] xy = new double[NUM_LANDMARKS][2];
        for (int i = 0; i < NUM_LANDMARKS; i++) {
            xy[i][0] = lmkOut[0][i * 5] / LMK_SIZE;
            xy[i][1] = lmkOut[0][i * 5 + 1] / LMK_SIZE;
        }
        refine(xy, lmkOut[2]);

        double[][] points = new double[NUM_LANDMARKS][];
        for (int i = 0; i < NUM_LANDMARKS; i++) {
            double[] p = applyAffine(lmkInv, xy[i][0] * LMK_SIZE, xy[i][1] * LMK_SIZE);
            points[i] = toSource(p[0], p[1], w, h, angle);
            if (!finite(points[i])) {
                throw new IllegalStateException("non-finite landmark " + i);
            }
        }
        if (!outline) return new Observation(points, null, null);
        double[][] confidence = new double[NUM_LANDMARKS][2];
        for (int i = 0; i < NUM_LANDMARKS; i++) {
            confidence[i][0] = sigmoid(lmkOut[0][5 * i + 3]);
            confidence[i][1] = sigmoid(lmkOut[0][5 * i + 4]);
        }
        return new Observation(points, confidence, project(lmkOut[3], lmkInv, w, h, angle));
    }

    // Invert the crop-to-upright map. Interpolate probabilities with zero outside
    // the crop, then index the result in the same source coordinates as the points.
    static float[] project(double[] logits, double[] m, int w, int h, int angle) {
        double det = m[0] * m[4] - m[1] * m[3];
        if (!finite(m) || !Double.isFinite(det) || Math.abs(det) < 1e-12) {
            throw new IllegalStateException("invalid mask projection");
        }
        int uw = angle == 90 || angle == 270 ? h : w;
        int uh = angle == 90 || angle == 270 ? w : h;
        float[] mask = new float[w * h];
        double[] prob = new double[logits.length];
        for (int i = 0; i < prob.length; i++) prob[i] = sigmoid(logits[i]);
        for (int y = 0; y < uh; y++) {
            for (int x = 0; x < uw; x++) {
                double u = (m[4] * (x - m[2]) - m[1] * (y - m[5])) / det;
                double v = (m[0] * (y - m[5]) - m[3] * (x - m[2])) / det;
                if (u <= -1 || v <= -1 || u >= LMK_SIZE || v >= LMK_SIZE) continue;
                int a = (int) Math.floor(u);
                int b = (int) Math.floor(v);
                double fx = u - a;
                double fy = v - b;
                int index;
                switch (angle) {
                    case 90: index = (h - 1 - x) * w + y; break;
                    case 180: index = (h - 1 - y) * w + w - 1 - x; break;
                    case 270: index = x * w + w - 1 - y; break;
                    default: index = y * w + x;
                }
                mask[index] = (float) ((1 - fy) * ((1 - fx) * at(prob, a, b)
                        + fx * at(prob, a + 1, b)) + fy * ((1 - fx) * at(prob, a, b + 1)
                        + fx * at(prob, a + 1, b + 1)));
            }
        }
        return mask;
    }

    private static double at(double[] prob, int x, int y) {
        if (x < 0 || y < 0 || x >= LMK_SIZE || y >= LMK_SIZE) return 0;
        return prob[y * LMK_SIZE + x];
    }

    /**
     * Physically rotates packed interleaved uint8 RGB clockwise by 0, 90, 180 or 270
     * degrees. For 90 and 270 the result is h wide and w tall. Always a fresh array.
     */
    static byte[] rotate(byte[] rgb, int w, int h, int clockwise) {
        int angle = checkAngle(clockwise);
        checkImage(rgb, w, h);
        byte[] dst = new byte[rgb.length];
        if (angle == 0) {
            System.arraycopy(rgb, 0, dst, 0, rgb.length);
            return dst;
        }
        if (angle == 180) {
            for (int y = 0; y < h; y++) {
                for (int x = 0; x < w; x++) {
                    int s = ((h - 1 - y) * w + (w - 1 - x)) * 3;
                    int d = (y * w + x) * 3;
                    dst[d] = rgb[s];
                    dst[d + 1] = rgb[s + 1];
                    dst[d + 2] = rgb[s + 2];
                }
            }
            return dst;
        }
        int dw = h;
        int dh = w;
        for (int r = 0; r < dh; r++) {
            for (int c = 0; c < dw; c++) {
                int sy = angle == 90 ? h - 1 - c : c;
                int sx = angle == 90 ? r : w - 1 - r;
                int s = (sy * w + sx) * 3;
                int d = (r * dw + c) * 3;
                dst[d] = rgb[s];
                dst[d + 1] = rgb[s + 1];
                dst[d + 2] = rgb[s + 2];
            }
        }
        return dst;
    }

    /** Maps a point in the clockwise-rotated frame back to original pixels. */
    private static double[] toSource(double x, double y, int w, int h, int angle) {
        switch (angle) {
            case 0:
                return new double[] {x, y};
            case 90:
                return new double[] {y, (h - 1) - x};
            case 180:
                return new double[] {(w - 1) - x, (h - 1) - y};
            default:
                return new double[] {(w - 1) - y, x};
        }
    }

    /** Fixed anchor centres for strides 8/16/32 with 2/2/6 anchors per cell. */
    private static double[][] anchors() {
        int[][] layers = {{8, 2}, {16, 2}, {32, 6}};
        double[][] out = new double[NUM_BOXES][2];
        int k = 0;
        for (int[] layer : layers) {
            int stride = layer[0];
            int perCell = layer[1];
            int fm = (DET_SIZE + stride - 1) / stride;
            for (int i = 0; i < fm; i++) {
                for (int j = 0; j < fm; j++) {
                    for (int r = 0; r < perCell; r++) {
                        out[k][0] = (j + 0.5) / fm;
                        out[k][1] = (i + 0.5) / fm;
                        k++;
                    }
                }
            }
        }
        if (k != NUM_BOXES) {
            throw new AssertionError("anchor layout produced " + k + " boxes");
        }
        return out;
    }

    /**
     * Weighted IoU suppression: merges overlapping boxes by score instead of picking the
     * top one. Stops after two clusters, which is enough to detect ambiguity.
     */
    private static double[][] weightedNms(double[][] coords, double[] scores, int[] kept) {
        int[] order = orderByScoreDesc(scores, kept);
        double[][] merged = new double[2][];
        int count = 0;
        while (order.length > 0 && count < 2) {
            int head = order[0];
            double[] hb = coords[head];
            double hx0 = hb[0] - hb[2] / 2.0;
            double hy0 = hb[1] - hb[3] / 2.0;
            double hx1 = hx0 + hb[2];
            double hy1 = hy0 + hb[3];
            double hArea = Math.max(hb[2], 0.0) * Math.max(hb[3], 0.0);

            int[] group = new int[order.length];
            int[] rest = new int[order.length];
            int gn = 0;
            int rn = 0;
            for (int t = 0; t < order.length; t++) {
                int i = order[t];
                double iou;
                if (t == 0) {
                    iou = 1.0; // the head always joins its own cluster
                } else {
                    double[] b = coords[i];
                    double x0 = b[0] - b[2] / 2.0;
                    double y0 = b[1] - b[3] / 2.0;
                    double iw = Math.min(hx1, x0 + b[2]) - Math.max(hx0, x0);
                    double ih = Math.min(hy1, y0 + b[3]) - Math.max(hy0, y0);
                    double inter = Math.max(iw, 0.0) * Math.max(ih, 0.0);
                    double union = hArea + Math.max(b[2], 0.0) * Math.max(b[3], 0.0) - inter;
                    iou = union > 0.0 ? inter / union : 0.0;
                }
                if (iou > NMS_IOU) {
                    group[gn++] = i;
                } else {
                    rest[rn++] = i;
                }
            }

            double total = 0.0;
            double[] acc = new double[NUM_COORDS];
            for (int g = 0; g < gn; g++) {
                double weight = scores[group[g]];
                total += weight;
                double[] b = coords[group[g]];
                for (int j = 0; j < NUM_COORDS; j++) {
                    acc[j] += b[j] * weight;
                }
            }
            if (total > 0.0) {
                for (int j = 0; j < NUM_COORDS; j++) {
                    acc[j] /= total;
                }
                merged[count++] = acc;
            } else {
                merged[count++] = coords[head].clone();
            }

            int[] next = new int[rn];
            System.arraycopy(rest, 0, next, 0, rn);
            order = next;
        }
        double[][] trimmed = new double[count][];
        System.arraycopy(merged, 0, trimmed, 0, count);
        return trimmed;
    }

    /** Stable descending argsort, matching numpy argsort(-scores, kind=stable). */
    private static int[] orderByScoreDesc(double[] scores, int[] idx) {
        int n = idx.length;
        int[] src = idx.clone();
        int[] dst = new int[n];
        for (int width = 1; width < n; width <<= 1) {
            for (int lo = 0; lo < n; lo += 2 * width) {
                int mid = Math.min(lo + width, n);
                int hi = Math.min(lo + 2 * width, n);
                int i = lo;
                int j = mid;
                int k = lo;
                while (i < mid && j < hi) {
                    dst[k++] = scores[src[j]] > scores[src[i]] ? src[j++] : src[i++];
                }
                while (i < mid) {
                    dst[k++] = src[i++];
                }
                while (j < hi) {
                    dst[k++] = src[j++];
                }
            }
            int[] swap = src;
            src = dst;
            dst = swap;
        }
        return src;
    }

    /**
     * Sigmoid-weighted 7x7 centre of mass on the heatmap. Bins use integer column/64 and
     * row/64 with no half-pixel shift, and the landmark is left unchanged when the window
     * peak stays below the threshold, matching the upstream OpenCV refinement.
     */
    private static void refine(double[][] xy, double[] heat) {
        int offset = (HM_KERNEL - 1) / 2;
        for (int i = 0; i < NUM_LANDMARKS; i++) {
            int col = (int) (xy[i][0] * HM_SIZE); // truncates toward zero, as the reference
            int row = (int) (xy[i][1] * HM_SIZE);
            if (col < 0 || col >= HM_SIZE || row < 0 || row >= HM_SIZE) {
                continue;
            }
            int c0 = Math.max(0, col - offset);
            int c1 = Math.min(HM_SIZE - 1, col + offset);
            int r0 = Math.max(0, row - offset);
            int r1 = Math.min(HM_SIZE - 1, row + offset);
            double total = 0.0;
            double sumX = 0.0;
            double sumY = 0.0;
            double peak = Double.NEGATIVE_INFINITY;
            for (int r = r0; r <= r1; r++) {
                for (int c = c0; c <= c1; c++) {
                    double v = sigmoid(heat[(r * HM_SIZE + c) * RAW_LANDMARKS + i]);
                    total += v;
                    sumX += v * c;
                    sumY += v * r;
                    peak = Math.max(peak, v);
                }
            }
            if (total <= 0.0 || peak < HM_MIN) {
                continue;
            }
            xy[i][0] = (sumX / total) / HM_SIZE;
            xy[i][1] = (sumY / total) / HM_SIZE;
        }
    }

    /**
     * Runs one network and validates its contract.
     *
     * @param sizes expected element count of each output, in declared order
     * @throws IllegalStateException on a malformed or non-finite tensor, including on a
     *                               blank frame: that is a runtime fault, never a
     *                               negative detection
     */
    private static double[][] invoke(Net net, float[] input, int[] sizes, String stage) {
        float[][] raw = net.infer(input);
        if (raw == null) {
            throw new IllegalStateException(stage + " returned no outputs");
        }
        if (raw.length != sizes.length) {
            throw new IllegalStateException(stage + " returned " + raw.length
                    + " outputs, expected " + sizes.length);
        }
        double[][] out = new double[sizes.length][];
        for (int i = 0; i < sizes.length; i++) {
            float[] tensor = raw[i];
            if (tensor == null || tensor.length != sizes[i]) {
                throw new IllegalStateException(stage + " output " + i + " has "
                        + (tensor == null ? "no" : String.valueOf(tensor.length))
                        + " elements, expected " + sizes[i]);
            }
            double[] values = new double[tensor.length];
            for (int j = 0; j < tensor.length; j++) {
                if (!Float.isFinite(tensor[j])) {
                    throw new IllegalStateException(
                            stage + " output " + i + " element " + j + " is not finite");
                }
                values[j] = tensor[j];
            }
            out[i] = values;
        }
        return out;
    }

    /**
     * Inverse (destination to source) affine mapping the rotated ROI corners onto
     * (0,0)..(outW,outH), which is the form warpAffine uses internally and also the form
     * needed to carry decoded points back into the upright frame. Corners are rounded to
     * fp32 first, matching the float32 point pairs of the reference implementation.
     */
    private static double[] roiInverse(double cx, double cy, double rw, double rh,
            double theta, int outW, int outH) {
        double a = Math.cos(theta);
        double b = Math.sin(theta);
        double hw = rw / 2.0;
        double hh = rh / 2.0;
        float p0x = (float) (cx - a * hw + b * hh);
        float p0y = (float) (cy - b * hw - a * hh);
        float p1x = (float) (cx + a * hw + b * hh);
        float p1y = (float) (cy + b * hw - a * hh);
        float p2x = (float) (cx - a * hw - b * hh);
        float p2y = (float) (cy - b * hw + a * hh);
        double[] m = {
            ((double) p1x - p0x) / outW, ((double) p2x - p0x) / outH, p0x,
            ((double) p1y - p0y) / outW, ((double) p2y - p0y) / outH, p0y,
        };
        if (!finite(m)) {
            throw new IllegalStateException("degenerate ROI transform");
        }
        return m;
    }

    private static double[] applyAffine(double[] m, double x, double y) {
        return new double[] {m[0] * x + m[1] * y + m[2], m[3] * x + m[4] * y + m[5]};
    }

    /**
     * OpenCV warpAffine with INTER_LINEAR for packed uint8 RGB.
     *
     * <p>Source coordinates are quantised exactly as OpenCV does: the inverse map is
     * accumulated in 1/1024 fixed point with a half-bin round delta, then reduced to a
     * whole pixel plus a 1/32 fraction index. The bilinear weights are the integer form
     * of the OpenCV short table, scaled by 1&lt;&lt;15 and summing to 32768, and each channel
     * is rounded with the same (sum + 16384) &gt;&gt; 15 cast. Border is zero (BORDER_CONSTANT
     * black) or clamped (BORDER_REPLICATE).
     *
     * @param minv inverse (destination to source) affine
     */
    private static byte[] warp(byte[] src, int sw, int sh, double[] minv,
            int outW, int outH, boolean replicate) {
        final int interBits = 5;
        final int tab = 1 << interBits;
        final int abBits = 10;
        final int abScale = 1 << abBits;
        final int roundDelta = abScale / tab / 2;

        int[] adelta = new int[outW];
        int[] bdelta = new int[outW];
        for (int x = 0; x < outW; x++) {
            adelta[x] = cvRound(minv[0] * x * abScale);
            bdelta[x] = cvRound(minv[3] * x * abScale);
        }

        byte[] dst = new byte[outW * outH * 3];
        for (int y = 0; y < outH; y++) {
            int bx0 = cvRound((minv[1] * y + minv[2]) * abScale) + roundDelta;
            int by0 = cvRound((minv[4] * y + minv[5]) * abScale) + roundDelta;
            int rowBase = y * outW * 3;
            for (int x = 0; x < outW; x++) {
                int bigX = (bx0 + adelta[x]) >> (abBits - interBits);
                int bigY = (by0 + bdelta[x]) >> (abBits - interBits);
                int sx = sat16(bigX >> interBits);
                int sy = sat16(bigY >> interBits);
                int fx = bigX & (tab - 1);
                int fy = bigY & (tab - 1);
                int w00 = (tab - fy) * (tab - fx) * tab;
                int w01 = (tab - fy) * fx * tab;
                int w10 = fy * (tab - fx) * tab;
                int w11 = fy * fx * tab;
                int outBase = rowBase + x * 3;
                for (int c = 0; c < 3; c++) {
                    int sum = sample(src, sw, sh, sx, sy, c, replicate) * w00
                            + sample(src, sw, sh, sx + 1, sy, c, replicate) * w01
                            + sample(src, sw, sh, sx, sy + 1, c, replicate) * w10
                            + sample(src, sw, sh, sx + 1, sy + 1, c, replicate) * w11;
                    int v = (sum + (1 << 14)) >> 15;
                    dst[outBase + c] = (byte) (v < 0 ? 0 : (v > 255 ? 255 : v));
                }
            }
        }
        return dst;
    }

    private static int sample(byte[] src, int sw, int sh, int x, int y, int c,
            boolean replicate) {
        if (replicate) {
            x = x < 0 ? 0 : (x < sw ? x : sw - 1);
            y = y < 0 ? 0 : (y < sh ? y : sh - 1);
        } else if (x < 0 || x >= sw || y < 0 || y >= sh) {
            return 0;
        }
        return src[(y * sw + x) * 3 + c] & 0xFF;
    }

    /** Round half to even, as OpenCV saturate_cast of a double to int. */
    private static int cvRound(double v) {
        double r = Math.rint(v);
        if (r >= Integer.MAX_VALUE) {
            return Integer.MAX_VALUE;
        }
        if (r <= Integer.MIN_VALUE) {
            return Integer.MIN_VALUE;
        }
        return (int) r;
    }

    private static int sat16(int v) {
        return v < -32768 ? -32768 : (v > 32767 ? 32767 : v);
    }

    private static double sigmoid(double x) {
        double c = x < -50.0 ? -50.0 : (x > 50.0 ? 50.0 : x);
        return 1.0 / (1.0 + Math.exp(-c));
    }

    private static boolean finite(double[] values) {
        for (double v : values) {
            if (!Double.isFinite(v)) {
                return false;
            }
        }
        return true;
    }

    private static int checkAngle(int clockwise) {
        if (clockwise != 0 && clockwise != 90 && clockwise != 180 && clockwise != 270) {
            throw new IllegalArgumentException(
                    "clockwise must be 0, 90, 180 or 270 but was " + clockwise);
        }
        return clockwise;
    }

    private static void checkImage(byte[] rgb, int w, int h) {
        if (rgb == null) {
            throw new IllegalArgumentException("rgb must be non-null");
        }
        if (w < 1 || h < 1) {
            throw new IllegalArgumentException(
                    "width and height must be positive but were " + w + "x" + h);
        }
        long expected = (long) w * (long) h * 3L;
        if (rgb.length != expected) {
            throw new IllegalArgumentException("rgb length " + rgb.length
                    + " does not match " + w + "x" + h + " packed RGB (" + expected + ")");
        }
    }
}
