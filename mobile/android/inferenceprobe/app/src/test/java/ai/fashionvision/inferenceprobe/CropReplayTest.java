package ai.fashionvision.inferenceprobe;

import static org.junit.Assert.*;

import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Map;
import org.junit.Test;

public class CropReplayTest {
    // Every channel and corner is distinguishable, including unsigned values above 127.
    private static byte[] chart(String order) {
        byte[] pixels = new byte[order.length() * 3];
        for (int i = 0; i < order.length(); i++) {
            int v = order.charAt(i) - '0';
            pixels[3 * i] = (byte) v;
            pixels[3 * i + 1] = (byte) (100 + v);
            pixels[3 * i + 2] = (byte) (255 - v);
        }
        return pixels;
    }

    @Test public void handDrawnSensorOrderBeforeClockwiseCorrection() {
        byte[] upright = chart("12345678");
        assertArrayEquals(upright, CropReplay.pack(upright, 4, 2, 0));
        assertArrayEquals(chart("48372615"), CropReplay.pack(upright, 4, 2, 90));
        assertArrayEquals(chart("87654321"), CropReplay.pack(upright, 4, 2, 180));
        assertArrayEquals(chart("51627384"), CropReplay.pack(upright, 4, 2, 270));
        assertArrayEquals(chart("12345678"), upright);
    }

    @Test public void oddCropSizesAndSinglePixel() {
        for (int angle : new int[] {0, 90, 180, 270}) {
            byte[] chart = chart("123456789");
            byte[] frame = CropReplay.pack(chart, 3, 3, angle);
            assertArrayEquals(chart, PosePipeline.rotate(frame, 3, 3, angle));
            assertArrayEquals(chart("1"), CropReplay.pack(chart("1"), 1, 1, angle));
        }
    }

    @Test public void rejectsBadDimensionsOrMetadataBeforeAllocation() {
        byte[] rgb = chart("12345678");
        assertThrows(IllegalArgumentException.class, () -> CropReplay.pack(rgb, 4, 2, 45));
        assertThrows(IllegalArgumentException.class, () -> CropReplay.pack(rgb, 3, 2, 0));
        assertThrows(IllegalArgumentException.class, () -> CropReplay.pack(rgb, 0, 2, 0));
        assertThrows(IllegalArgumentException.class, () -> CropReplay.pack(rgb, 1 << 30, 4, 0));
    }

    private static final class Captured extends RuntimeException {
        final float[] tensor;
        Captured(float[] tensor) { this.tensor = tensor; }
    }

    private static float[] baseline(byte[] rgb, int w, int h) {
        return assertThrows(Captured.class, () -> PosePipeline.detect(rgb, w, h, 0,
                input -> { throw new Captured(input); },
                input -> { throw new AssertionError("unexpected landmarks"); })).tensor;
    }

    @Test public void fullReplayMatchesDirectUprightDetectorInputs() throws Exception {
        byte[] walls = Files.readAllBytes(Path.of(System.getProperty("fv.walls")));
        byte[] pose = Files.readAllBytes(Path.of(System.getProperty("fv.pose")));
        float[][] expected = new float[12][];
        int size = 480 * 640 * 3;
        for (int i = 0; i < 10; i++) {
            expected[i] = baseline(Arrays.copyOfRange(walls, i * size, (i + 1) * size), 480, 640);
        }
        ByteBuffer header = ByteBuffer.wrap(pose);
        int w = header.getInt(), h = header.getInt();
        expected[10] = baseline(Arrays.copyOfRange(pose, 8, 8 + w * h * 3), w, h);
        expected[11] = baseline(new byte[size], 480, 640);

        int[] calls = {0};
        Map<String, String> result = WallReplay.run(walls, ProbeRunner.WALLS_SHA256, pose, input -> {
            int i = calls[0]++;
            assertArrayEquals("observation " + i, expected[i / 4], input, 0f);
            float[] logits = new float[2254];
            Arrays.fill(logits, -100f);
            return new float[][] {new float[2254 * 12], logits};
        });
        assertEquals(48, calls[0]);
        assertEquals("48", result.get("fv_wall_crop_checks"));
        // A deliberately dead detector must fail even after perfect pixel and tensor checks.
        assertEquals("fail", result.get("fv_wall_status"));
        assertEquals("4", result.get("fv_wall_threshold_mismatch"));
    }
}
