package ai.fashionvision.inferenceprobe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import java.util.HashSet;
import java.util.Set;
import org.junit.Test;

/** Pure JUnit tests for the run token and frame pacing gate. No Android types are referenced. */
public class RunGateTest {

    /** Monotonic elapsed millisecond source under test control. */
    private static final class FakeClock {
        private long elapsedMs;

        long now() {
            return elapsedMs;
        }

        void advance(long ms) {
            elapsedMs += ms;
        }
    }

    @Test
    public void isInactiveBeforeAnyStart() {
        RunGate gate = new RunGate();
        assertFalse(gate.active(0L));
        assertFalse(gate.active(1L));
        assertFalse(gate.take(0L, 0L));
        assertFalse(gate.take(1L, 10000L));
    }

    @Test
    public void startIssuesAnActiveNonZeroToken() {
        RunGate gate = new RunGate();
        long token = gate.start();
        assertTrue(token != 0L);
        assertTrue(gate.active(token));
        assertFalse(gate.active(0L));
        assertFalse(gate.active(token + 1L));
    }

    @Test
    public void tokensAreNeverReusedAndNeverZero() {
        RunGate gate = new RunGate();
        Set<Long> seen = new HashSet<>();
        for (int i = 0; i < 1000; i++) {
            long token = gate.start();
            assertTrue("zero token at " + i, token != 0L);
            assertTrue("repeated token at " + i, seen.add(token));
        }
        assertEquals(1000, seen.size());
    }

    @Test
    public void firstFrameOfAWindowIsAlwaysTaken() {
        RunGate gate = new RunGate();
        long token = gate.start();
        assertTrue(gate.take(token, 987654L));
    }

    @Test
    public void pacesFromTheLastAcceptedFrame() {
        RunGate gate = new RunGate();
        FakeClock clock = new FakeClock();
        long token = gate.start();
        assertTrue(gate.take(token, clock.now()));
        clock.advance(400L);
        assertFalse(gate.take(token, clock.now()));
        clock.advance(99L);
        assertFalse("499 ms is still inside the window", gate.take(token, clock.now()));
        clock.advance(1L);
        assertTrue("500 ms exactly is accepted", gate.take(token, clock.now()));
        clock.advance(499L);
        assertFalse(gate.take(token, clock.now()));
        clock.advance(1L);
        assertTrue(gate.take(token, clock.now()));
    }

    @Test
    public void rejectedFramesDoNotMoveTheWindow() {
        RunGate gate = new RunGate();
        long token = gate.start();
        assertTrue(gate.take(token, 1000L));
        assertFalse(gate.take(token, 1400L));
        assertFalse(gate.take(token, 1499L));
        assertTrue("window is measured from 1000, not from the rejected frames",
                gate.take(token, 1500L));
    }

    @Test
    public void takeRejectsUnknownTokens() {
        RunGate gate = new RunGate();
        long token = gate.start();
        assertFalse(gate.take(token + 1L, 0L));
        assertFalse(gate.take(0L, 0L));
        assertFalse(gate.take(-token, 0L));
        assertTrue("the current window was not consumed", gate.take(token, 0L));
    }

    @Test
    public void restartInvalidatesTheOldTokenAndOpensAFreshWindow() {
        RunGate gate = new RunGate();
        FakeClock clock = new FakeClock();
        long first = gate.start();
        assertTrue(gate.take(first, clock.now()));
        clock.advance(10L);
        long second = gate.start();
        assertFalse(gate.active(first));
        assertTrue(gate.active(second));
        assertTrue("a restart does not inherit the previous pacing window",
                gate.take(second, clock.now()));
    }

    @Test
    public void staleTokensCannotConsumeTheCurrentWindow() {
        RunGate gate = new RunGate();
        FakeClock clock = new FakeClock();
        long stale = gate.start();
        assertTrue(gate.take(stale, clock.now()));
        clock.advance(20L);
        long current = gate.start();
        clock.advance(5L);
        assertFalse("an in flight frame from the old run is dropped",
                gate.take(stale, clock.now()));
        assertTrue("and it did not consume the new first frame", gate.take(current, clock.now()));
        clock.advance(100L);
        assertFalse(gate.take(stale, clock.now()));
        clock.advance(399L);
        assertFalse("the stale attempts did not shift the window", gate.take(current, clock.now()));
        clock.advance(1L);
        assertTrue(gate.take(current, clock.now()));
    }

    @Test
    public void stopDeactivatesAndIsIdempotent() {
        RunGate gate = new RunGate();
        gate.stop();
        long token = gate.start();
        gate.stop();
        gate.stop();
        assertFalse(gate.active(token));
        assertFalse(gate.active(0L));
        assertFalse(gate.take(token, 0L));
    }

    @Test
    public void stopThenStartOpensAFreshWindow() {
        RunGate gate = new RunGate();
        FakeClock clock = new FakeClock();
        long first = gate.start();
        assertTrue(gate.take(first, clock.now()));
        gate.stop();
        clock.advance(1L);
        assertFalse(gate.take(first, clock.now()));
        long second = gate.start();
        assertTrue("the first frame after an explicit restart is taken",
                gate.take(second, clock.now()));
    }

    @Test
    public void nonAdvancingOrBackwardsReadingsAreNotTaken() {
        RunGate gate = new RunGate();
        long token = gate.start();
        assertTrue(gate.take(token, 5000L));
        assertFalse(gate.take(token, 5000L));
        assertFalse("a reading that goes backwards must not open the gate",
                gate.take(token, 4000L));
        assertTrue(gate.take(token, 5500L));
    }
}
