package ai.fashionvision.inferenceprobe;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;

import java.util.Arrays;
import org.junit.Test;

/**
 * Negative-path and mapping tests for the public PosePipeline API (G3 diagnostic scope).
 *
 * <p>Hand-built tensors stand in for the pinned networks, so no task archive, no pose.bin
 * fixture, no LiteRT runtime and no device are required. These tests pin control flow and
 * geometry bookkeeping only; they say nothing about landmark accuracy, body measurement or
 * sizing, and they are not evidence about any real capture.
 *
 * <p>Assumptions, stated because they are not derivable from the signatures alone:
 * {@code clockwise} is in degrees (0/90/180/270, matching PoseCheck); detector anchors follow
 * the pinned graph constants (strides 8/16/32 over a 224 square, grid offset 0.5, 2/2/6 anchors
 * per cell, 2254 rows x 12); a 400x400 source needs no letterbox padding, so normalised
 * detector coordinates map straight onto source pixels. Requires JUnit 4.13+ for assertThrows.
 */
public class PosePipelineTest {

  @Test public void outlineRejectsMissingMalformedAndWeakMasks() {
    PosePipeline.Net three = lmkNet(128, 128, 0.9);
    assertThrows(IllegalStateException.class,
        () -> PosePipeline.observe(BLACK, W, W, 0, singlePose(), three));
    float[] invalid = new float[256 * 256];
    invalid[10] = Float.NaN;
    for (float[] bad : new float[][] {invalid, new float[255 * 256]}) {
      assertThrows(IllegalStateException.class, () ->
          PosePipeline.observe(BLACK, W, W, 0, singlePose(), in -> {
            float[][] outputs = Arrays.copyOf(three.infer(in), 4);
            outputs[3] = bad;
            return outputs;
          }));
    }
    assertThrows(IllegalStateException.class, () ->
        PosePipeline.observe(BLACK, W, W, 0, singlePose(), in -> {
          float[][] outputs = Arrays.copyOf(lmkNet(128, 128, 0.1).infer(in), 4);
          outputs[3] = new float[256 * 256];
          return outputs;
        }));
  }

  @Test public void mapsOffCentrePeakToOriginalNonSquarePixels() {
    double[] logits = new double[256 * 256];
    Arrays.fill(logits, -40);
    logits[1] = 40;
    // The peak is at upright (1,0). Source is 4x3 for every orientation.
    int[] indices = {1, 4, 10, 7};
    for (int i = 0; i < indices.length; i++) {
      float[] expected = new float[12];
      expected[indices[i]] = 1;
      assertArrayEquals(expected, PosePipeline.project(logits,
          new double[] {1,0,0,0,1,0}, 4, 3, i * 90), 1e-6f);
    }
  }

  @Test public void projectInterpolatesAfterSigmoidAndPadsWithZero() {
    double[] logits = new double[256 * 256];
    logits[1] = 40;
    // Source x = 2 * cropX + 1. Outside column contributes zero at x=0.
    assertArrayEquals(new float[] {0.25f, 0.5f, 0.75f, 1},
        PosePipeline.project(logits, new double[] {2,0,1,0,2,0}, 4, 1, 0), 1e-6f);
    assertThrows(IllegalStateException.class,
        () -> PosePipeline.project(logits, new double[6], 4, 1, 0));
  }

  @Test public void parityRejectsShiftAndBadProbabilities() {
    byte[] expected = {(byte) 255, 0, 0, 0, 0, 0};
    double[] result = OutlineReplay.compare(new float[] {0,1,0,0,0,0}, expected, 3, 2, 90);
    assertArrayEquals(new double[] {1,0}, result, 0);
    result = OutlineReplay.compare(new float[] {0,1,0,0,0,0}, expected, 3, 2, 0);
    assertEquals(0, result[0], 0);
    org.junit.Assert.assertFalse(OutlineReplay.acceptable(result[0], result[1], 0, 0));
    org.junit.Assert.assertFalse(OutlineReplay.acceptable(1, 0, 5.01, 0));
    org.junit.Assert.assertFalse(OutlineReplay.acceptable(1, 0, 0, 0.051));
    assertThrows(IllegalStateException.class,
        () -> OutlineReplay.compare(new float[] {Float.NaN}, new byte[1], 1, 1, 0));
  }

  private static final int DET = 224;
  private static final int BOXES = 2254;
  private static final int COORDS = 12;
  private static final int RAW_LM = 39;
  private static final int HM = 64;
  private static final int LANDMARKS = 33;

  private static final int W = 400;
  private static final byte[] BLACK = new byte[W * W * 3];

  private static final float NEG = -10f;
  private static final float POS = 10f;

  // ---------- stubs ----------

  /** Net stub: ignores the input tensor and replays fixed row-major fp32 outputs. */
  private static PosePipeline.Net net(final float[]... tensors) {
    return new PosePipeline.Net() {
      @Override
      public float[][] infer(float[] input) {
        return tensors;
      }
    };
  }

  private static float[][] anchors() {
    float[][] a = new float[BOXES][2];
    int[] grid = {28, 14, 7};
    int[] perCell = {2, 2, 6};
    int i = 0;
    for (int layer = 0; layer < grid.length; layer++) {
      int g = grid[layer];
      for (int row = 0; row < g; row++) {
        for (int col = 0; col < g; col++) {
          for (int k = 0; k < perCell[layer]; k++, i++) {
            a[i][0] = (col + 0.5f) / g;
            a[i][1] = (row + 0.5f) / g;
          }
        }
      }
    }
    assertEquals(BOXES, i);
    return a;
  }

  /** Writes one raw box row that decodes to the given normalised centre, size and keypoints. */
  private static void place(
      float[] boxes,
      float[][] anchors,
      int idx,
      double cx,
      double cy,
      double size,
      double kx0,
      double ky0,
      double kx1,
      double ky1) {
    int o = idx * COORDS;
    boxes[o] = (float) ((cx - anchors[idx][0]) * DET);
    boxes[o + 1] = (float) ((cy - anchors[idx][1]) * DET);
    boxes[o + 2] = (float) (size * DET);
    boxes[o + 3] = (float) (size * DET);
    boxes[o + 4] = (float) ((kx0 - anchors[idx][0]) * DET);
    boxes[o + 5] = (float) ((ky0 - anchors[idx][1]) * DET);
    boxes[o + 6] = (float) ((kx1 - anchors[idx][0]) * DET);
    boxes[o + 7] = (float) ((ky1 - anchors[idx][1]) * DET);
  }

  private static float[] negativeLogits() {
    float[] s = new float[BOXES];
    Arrays.fill(s, NEG);
    return s;
  }

  /**
   * One positive box: kp0 at the frame centre, kp1 0.15 below it, so theta = pi, radius = 60 px
   * and the aligned ROI square is 150 px on a 400x400 source.
   */
  private static PosePipeline.Net singlePose() {
    return singlePose(0.5, 0.65);
  }

  private static PosePipeline.Net singlePose(double kx1, double ky1) {
    float[][] a = anchors();
    float[] boxes = new float[BOXES * COORDS];
    place(boxes, a, 7, 0.5, 0.5, 0.5, 0.5, 0.5, kx1, ky1);
    float[] scores = negativeLogits();
    scores[7] = POS;
    return net(boxes, scores);
  }

  /** Landmark stub: 39x5 ROI pixels, presence scalar, uniformly low heatmap (no refinement). */
  private static PosePipeline.Net lmkNet(double x, double y, double presence) {
    float[] lm = new float[RAW_LM * 5];
    for (int i = 0; i < RAW_LM; i++) {
      lm[i * 5] = (float) x;
      lm[i * 5 + 1] = (float) y;
    }
    float[] heat = new float[HM * HM * RAW_LM];
    Arrays.fill(heat, -20f);
    return net(lm, new float[] {(float) presence}, heat);
  }

  // ---------- rotate: exact physical pixel movement ----------

  /** 3x2 RGB, every pixel distinct, so a transposed or mirrored result cannot pass. */
  private static final byte[] SRC_3X2 = {
    1, 2, 3, 11, 12, 13, 21, 22, 23,
    31, 32, 33, 41, 42, 43, 51, 52, 53
  };

  @Test
  public void rotateZeroKeepsPixelOrder() {
    assertArrayEquals(SRC_3X2, PosePipeline.rotate(SRC_3X2, 3, 2, 0));
  }

  @Test
  public void rotate90MovesBottomLeftPixelToTopLeft() {
    byte[] expected = {
      31, 32, 33, 1, 2, 3,
      41, 42, 43, 11, 12, 13,
      51, 52, 53, 21, 22, 23
    };
    assertArrayEquals(expected, PosePipeline.rotate(SRC_3X2, 3, 2, 90));
  }

  @Test
  public void rotate180ReversesPixelOrder() {
    byte[] expected = {
      51, 52, 53, 41, 42, 43, 21, 22, 23,
      31, 32, 33, 11, 12, 13, 1, 2, 3
    };
    byte[] actual = PosePipeline.rotate(SRC_3X2, 3, 2, 180);
    // pixel-wise: p5,p4,p3,p2,p1,p0
    byte[] want = {
      51, 52, 53, 41, 42, 43, 31, 32, 33,
      21, 22, 23, 11, 12, 13, 1, 2, 3
    };
    assertArrayEquals(want, actual);
    assertEquals(expected.length, actual.length);
  }

  @Test
  public void rotate270MovesTopRightPixelToTopLeft() {
    byte[] expected = {
      21, 22, 23, 51, 52, 53,
      11, 12, 13, 41, 42, 43,
      1, 2, 3, 31, 32, 33
    };
    assertArrayEquals(expected, PosePipeline.rotate(SRC_3X2, 3, 2, 270));
  }

  @Test
  public void rotate90ThenRotate270RestoresSource() {
    byte[] once = PosePipeline.rotate(SRC_3X2, 3, 2, 90);
    assertArrayEquals(SRC_3X2, PosePipeline.rotate(once, 2, 3, 270));
  }

  @Test
  public void rotateRejectsBadArguments() {
    assertThrows(
        IllegalArgumentException.class, () -> PosePipeline.rotate(SRC_3X2, 3, 2, 45));
    assertThrows(
        IllegalArgumentException.class, () -> PosePipeline.rotate(SRC_3X2, 3, 3, 90));
    assertThrows(IllegalArgumentException.class, () -> PosePipeline.rotate(null, 3, 2, 90));
    assertThrows(
        IllegalArgumentException.class, () -> PosePipeline.rotate(SRC_3X2, 0, 2, 90));
  }

  // ---------- detect: null only when nothing is above threshold ----------

  @Test
  public void nullWhenNoDetectorScoreIsPositive() {
    PosePipeline.Net det = net(new float[BOXES * COORDS], negativeLogits());
    assertNull(PosePipeline.detect(BLACK, W, W, 0, det, lmkNet(128.0, 0.0, 0.9)));
  }

  // ---------- detect: ambiguity and malformed outputs ----------

  @Test
  public void twoSeparatedPositiveBoxesAreAmbiguous() {
    float[][] a = anchors();
    float[] boxes = new float[BOXES * COORDS];
    place(boxes, a, 0, 0.2, 0.2, 0.08, 0.2, 0.2, 0.2, 0.26);
    place(boxes, a, 1000, 0.8, 0.8, 0.08, 0.8, 0.8, 0.8, 0.86);
    float[] scores = negativeLogits();
    scores[0] = POS;
    scores[1000] = POS;
    PosePipeline.Net det = net(boxes, scores);
    assertThrows(
        IllegalStateException.class,
        () -> PosePipeline.detect(BLACK, W, W, 0, det, lmkNet(128.0, 0.0, 0.9)));
  }

  @Test
  public void nonFiniteBoxThrowsEvenWithNoPositiveScoreOnBlack() {
    float[] boxes = new float[BOXES * COORDS];
    boxes[0] = Float.NaN;
    PosePipeline.Net det = net(boxes, negativeLogits());
    assertThrows(
        IllegalStateException.class,
        () -> PosePipeline.detect(BLACK, W, W, 0, det, lmkNet(128.0, 0.0, 0.9)));
  }

  @Test
  public void wrongDetectorTensorSizeThrows() {
    PosePipeline.Net det = net(new float[BOXES * COORDS], new float[10]);
    assertThrows(
        IllegalStateException.class,
        () -> PosePipeline.detect(BLACK, W, W, 0, det, lmkNet(128.0, 0.0, 0.9)));
  }

  @Test
  public void weakPresenceThrows() {
    assertThrows(
        IllegalStateException.class,
        () -> PosePipeline.detect(BLACK, W, W, 0, singlePose(), lmkNet(128.0, 0.0, 0.1)));
  }

  @Test
  public void degenerateRoiThrows() {
    PosePipeline.Net det = singlePose(0.5, 0.5); // kp1 == kp0, radius 0
    assertThrows(
        IllegalStateException.class,
        () -> PosePipeline.detect(BLACK, W, W, 0, det, lmkNet(128.0, 0.0, 0.9)));
  }

  // ---------- detect: synthetic ROI output maps back into source pixels ----------

  @Test
  public void roiLandmarksMapBackToSourcePixels() {
    // ROI centre (200,200), side 150, theta = pi. ROI point (128,0) -> offset (0,-75)
    // before rotation, (0,+75) after, i.e. (200,275) in source pixels.
    double[][] points =
        PosePipeline.detect(BLACK, W, W, 0, singlePose(), lmkNet(128.0, 0.0, 0.9));
    assertNotNull(points);
    assertEquals(LANDMARKS, points.length);
    for (double[] p : points) {
      assertEquals(2, p.length);
      assertEquals(200.0, p[0], 1e-3);
      assertEquals(275.0, p[1], 1e-3);
    }
  }

  // ---------- detect: argument validation ----------

  @Test
  public void detectRejectsBadArguments() {
    PosePipeline.Net lmk = lmkNet(128.0, 0.0, 0.9);
    assertThrows(
        IllegalArgumentException.class,
        () -> PosePipeline.detect(new byte[7], W, W, 0, singlePose(), lmk));
    assertThrows(
        IllegalArgumentException.class,
        () -> PosePipeline.detect(BLACK, W, W, 45, singlePose(), lmk));
    assertThrows(
        IllegalArgumentException.class, () -> PosePipeline.detect(BLACK, W, W, 0, null, lmk));
    assertThrows(
        IllegalArgumentException.class,
        () -> PosePipeline.detect(BLACK, W, W, 0, singlePose(), null));
  }
}
