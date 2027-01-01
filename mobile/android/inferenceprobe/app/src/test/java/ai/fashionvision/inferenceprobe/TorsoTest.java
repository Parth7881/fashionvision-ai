package ai.fashionvision.inferenceprobe;

import static org.junit.Assert.*;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;
import org.junit.BeforeClass;
import org.junit.Test;

public class TorsoTest {
    static final byte[][] pixels = new byte[4][];
    static final PosePipeline.Observation[] obs = new PosePipeline.Observation[4];

    @BeforeClass public static void readWindowsReferences() throws Exception {
        byte[] data = Files.readAllBytes(Path.of(System.getProperty("fv.outlines")));
        assertTrue(TensorValidation.hashMatches(OutlineReplay.SHA256,
                TensorValidation.toHex(MessageDigest.getInstance("SHA-256").digest(data))));
        ByteBuffer in = ByteBuffer.wrap(data);
        in.position(8 + 1000 * 667 * 4 + 528);
        for (int i = 0; i < 4; i++) {
            assertEquals(800, in.getInt());
            assertEquals(800, in.getInt());
            pixels[i] = new byte[800 * 800 * 3];
            in.get(pixels[i]);
            double[][] xy = new double[33][2], conf = new double[33][2];
            for (int j = 0; j < 33; j++) {
                xy[j] = new double[]{in.getFloat(), in.getFloat()};
                conf[j] = new double[]{in.getFloat(), in.getFloat()};
            }
            float[] mask = new float[800 * 800];
            for (int j = 0; j < mask.length; j++) mask[j] = (in.get() & 255) / 255f;
            obs[i] = new PosePipeline.Observation(xy, conf, mask);
        }
        assertFalse(in.hasRemaining());
    }

    private Torso.Profile read(int i, boolean waist) {
        return Torso.profile(pixels[i], obs[i], i / 2, i % 2 == 1, waist);
    }

    @Test public void closeDropsPendingFrontEvenIfSideArrivesLate() {
        Torso.Pending slot = new Torso.Pending();
        Torso.Profile front = read(2,false);
        slot.start(front);
        slot.close();
        slot.close();
        assertArrayEquals(new double[front.spans().length],front.spans(),0);
        Torso.Profile late = read(3,false);
        assertThrows(Torso.Refusal.class, () -> slot.finish(late));
        assertArrayEquals(new double[late.spans().length],late.spans(),0);
        assertThrows(Torso.Refusal.class, () -> slot.start(read(2,false)));
    }

    @Test public void failedOrSuccessfulAttemptCannotBeReused() {
        for (boolean wrong : new boolean[]{true,false}) {
            Torso.Pending slot = new Torso.Pending();
            Torso.Profile front = read(2,false);
            slot.start(front);
            if (wrong) assertThrows(Torso.Refusal.class, () -> slot.finish(read(1,false)));
            else check(slot.finish(read(3,false)),284,144,96);
            assertArrayEquals(new double[front.spans().length],front.spans(),0);
            assertThrows(Torso.Refusal.class, () -> slot.finish(read(3,false)));
        }
    }

    @Test public void duplicateFrontInvalidatesBoth() {
        Torso.Pending slot = new Torso.Pending();
        Torso.Profile first = read(0,true), second = read(2,true);
        slot.start(first);
        assertThrows(Torso.Refusal.class, () -> slot.start(second));
        assertArrayEquals(new double[first.spans().length],first.spans(),0);
        assertArrayEquals(new double[second.spans().length],second.spans(),0);
        assertThrows(Torso.Refusal.class, () -> slot.finish(read(3,true)));
    }

    @Test public void uprightMappingPreservesAsymmetricRowAndColumn() {
        for (int rotation : new int[]{0,90,180,270}) {
            int x = switch(rotation) {case 90 -> 799-271; case 180 -> 799-33; case 270 -> 271; default -> 33;};
            int y = switch(rotation) {case 90 -> 33; case 180 -> 799-271; case 270 -> 799-33; default -> 271;};
            float[] mask = new float[800*800];
            mask[y*800+x] = .75f;
            double[][] points = new double[33][2];
            points[11] = new double[]{x,y};
            PosePipeline.Observation upright = Torso.upright(
                    new PosePipeline.Observation(points,new double[33][2],mask),(360-rotation)%360);
            assertArrayEquals(new double[]{33,271},upright.xy[11],0);
            assertEquals(.75f,upright.mask[271*800+33],0);
        }
    }

    @Test public void knownSpansAtDifferentRows() {
        check(Torso.match(read(0,false),read(1,false)),280,152,104);
        check(Torso.match(read(2,false),read(3,false)),284,144,96);
        check(Torso.match(read(2,true),read(3,true)),356,116,68);
    }

    private static void check(Torso.Result out, int row, int width, int depth) {
        assertEquals(row, out.row());
        assertEquals(width, out.width(), 0.4);
        assertEquals(depth, out.depth(), 0.4);
        assertTrue(out.low() < out.ellipse() && out.ellipse() < out.high());
        assertTrue(out.high() - out.low() > 8);
    }

    @Test public void noUniqueWaistOnStraightSides() {
        assertThrows(Torso.Refusal.class, () -> Torso.match(read(0,true),read(1,true)));
    }

    @Test public void wrongViewPairAndSite() {
        assertThrows(Torso.Refusal.class, () -> Torso.profile(pixels[0],obs[0],0,true,false));
        assertThrows(Torso.Refusal.class, () -> Torso.profile(pixels[1],obs[1],0,false,false));
        assertThrows(Torso.Refusal.class, () -> Torso.match(read(0,false),read(3,false)));
        assertThrows(Torso.Refusal.class, () -> Torso.match(read(2,false),read(3,true)));
        assertThrows(Torso.Refusal.class, () -> Torso.match(read(1,false),read(0,false)));
    }

    @Test public void clippedMissingOrExtraForeground() {
        for (int index : new int[]{0, 280 * 800 + 120, 284 * 800 + 420}) {
            float[] mask = obs[2].mask.clone();
            for (int i = 0; i < 3; i++) mask[index + i * 800] = index % 800 == 420 ? 0 : 1;
            PosePipeline.Observation o = new PosePipeline.Observation(obs[2].xy,obs[2].confidence,mask);
            assertThrows(Torso.Refusal.class, () -> Torso.profile(pixels[2],o,1,false,false));
        }
    }

    @Test public void missingContrastAndArmInBand() {
        assertThrows(Torso.Refusal.class, () -> Torso.profile(new byte[800*800*3],obs[2],1,false,false));
        double[][] xy = obs[2].xy.clone();
        xy[13] = new double[]{510,280};
        PosePipeline.Observation o = new PosePipeline.Observation(xy,obs[2].confidence,obs[2].mask);
        assertThrows(Torso.Refusal.class, () -> Torso.profile(pixels[2],o,1,false,false));
    }

    @Test public void neverMergeSeparatedExtremaOrDisplacedLandmarks() {
        Torso.Profile front = read(2,false), side = read(3,false);
        double[] copy = side.spans().clone();
        Arrays.fill(copy, 92);
        copy[3] = copy[4] = 108;
        assertThrows(Torso.Refusal.class, () -> Torso.match(front, new Torso.Profile(
                1,true,false,side.shoulder(),side.hip(),side.start(),copy)));
        assertThrows(Torso.Refusal.class, () -> Torso.match(front, new Torso.Profile(
                1,true,false,side.shoulder()+30,side.hip(),side.start(),side.spans())));
    }

    @Test public void circularProxyStillHasShapeAmbiguity() {
        Torso.Result r = Torso.geometry(300,100,100);
        assertEquals(100*Math.PI,r.ellipse(),1e-5);
        assertEquals(200*Math.sqrt(2),r.low(),1e-5);
        assertEquals(400,r.high(),1e-5);
        assertThrows(Torso.Refusal.class, () -> Torso.geometry(300,Double.NaN,80));
    }
}
