package ai.fashionvision.inferenceprobe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertTrue;

import java.util.HashSet;
import java.util.Set;

import org.junit.Test;

/** Pure JVM tests for the stop-reason classification. No Android on the classpath. */
public class StopReasonTest {

    /** Stands in for a detector or guard outcome at a throw site. */
    private static Throwable raise(StopReason r) {
        return new StopReason.Stop(r);
    }

    @Test
    public void guardTripAndUnexpectedResultAreDistinguishable() {
        StopReason guard = StopReason.of(raise(StopReason.DETECTION_GUARD));
        StopReason result = StopReason.of(raise(StopReason.DETECTION_RESULT));
        assertEquals(StopReason.DETECTION_GUARD, guard);
        assertEquals(StopReason.DETECTION_RESULT, result);
        assertNotEquals(guard.message(), result.message());
        assertNotEquals(guard.code(), result.code());
    }

    @Test
    public void eachCaseRoundTrips() {
        for (StopReason r : StopReason.values()) {
            assertEquals(r, StopReason.of(new StopReason.Stop(r)));
            assertEquals(r, StopReason.of(new StopReason.BadFrame(r)));
        }
    }

    @Test
    public void unknownThrowablesFallBackSafely() {
        assertEquals(StopReason.UNKNOWN, StopReason.of(new RuntimeException("x=12,y=34")));
        assertEquals(StopReason.UNKNOWN, StopReason.of(new IllegalStateException()));
        assertEquals(StopReason.UNKNOWN, StopReason.of(new OutOfMemoryError()));
        assertEquals(StopReason.UNKNOWN, StopReason.of(null));
        assertEquals(StopReason.UNKNOWN, StopReason.of(new StopReason.Stop(null)));
    }

    @Test
    public void wrappedSignalIsNotTrustedAndFallsBack() {
        Throwable wrapped = new RuntimeException("wrapper",
                new RuntimeException("inner", raise(StopReason.INFERENCE_FAILED)));
        assertEquals(StopReason.UNKNOWN, StopReason.of(wrapped));
    }

    @Test
    public void throwableWhoseGetCauseThrowsIsClassifiedWithoutPropagating() {
        RuntimeException hostile = new RuntimeException("hostile") {
            private static final long serialVersionUID = 1L;

            @Override
            public synchronized Throwable getCause() {
                throw new IllegalStateException("cause access refused");
            }
        };
        assertEquals(StopReason.UNKNOWN, StopReason.of(hostile));
    }

    @Test
    public void loopingAndDeepCauseChainsTerminate() {
        RuntimeException self = new RuntimeException("self") {
            private static final long serialVersionUID = 1L;

            @Override
            public synchronized Throwable getCause() {
                return this;
            }
        };
        assertEquals(StopReason.UNKNOWN, StopReason.of(self));

        Throwable deep = raise(StopReason.DETECTION_GUARD);
        for (int i = 0; i < 20; i++) {
            deep = new RuntimeException("layer", deep);
        }
        assertEquals(StopReason.UNKNOWN, StopReason.of(deep));
    }

    @Test
    public void exceptionTypesPreserveThePriorContracts() {
        assertTrue(new StopReason.Stop(StopReason.SESSION_CLOSED) instanceof IllegalStateException);
        assertTrue(new StopReason.BadFrame(StopReason.FRAME_FORMAT) instanceof IllegalArgumentException);
    }

    @Test
    public void displayStringsAreFixedSafeAndUnique() {
        Set<String> codes = new HashSet<>();
        Set<String> messages = new HashSet<>();
        for (StopReason r : StopReason.values()) {
            String m = r.message();
            assertEquals("Stopped", r.title());
            assertTrue(m, m.contains("Press Start to run again."));
            assertTrue(m, m.contains(r.code()));
            assertEquals(m, m, r.message());
            assertFalse(m, m.contains("Exception"));
            assertFalse(m, m.contains("Error"));
            assertFalse(m, m.contains("ms"));
            assertTrue("duplicate code", codes.add(r.code()));
            assertTrue("duplicate message", messages.add(m));
        }
    }
}
