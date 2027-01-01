package ai.fashionvision.depthprobe;

import static org.junit.Assert.*;
import org.junit.Test;

public final class ProbeAttemptTest {
    @Test public void nonpositiveTimeIsNotACameraError() {
        for (long time : new long[] {0, -1}) {
            var attempt = new ProbeAttempt();
            attempt.stage = ProbeAttempt.Stage.VALIDATE;
            var failure = assertThrows(IllegalArgumentException.class, () ->
                    new DepthRun().frame(10, true, () -> new DepthRun.Pixel(time, 1200, 255)));
            assertEquals("VALIDATE-ZERO_TIME", attempt.code(failure));
        }
    }

    @Test public void reportUsesOnlyFixedCategories() {
        var attempt = new ProbeAttempt();
        attempt.stage = ProbeAttempt.Stage.PLANES;
        assertEquals("PLANES-BOUNDS", attempt.code(new IndexOutOfBoundsException("secret")));
        assertEquals("PLANES-ARGUMENT", attempt.code(new IllegalArgumentException("secret")));
        assertEquals("PLANES-OTHER", attempt.code(new RuntimeException("private data")));
        assertEquals("CHECK-PERMISSION", new ProbeAttempt().code(new SecurityException()));
    }
}
