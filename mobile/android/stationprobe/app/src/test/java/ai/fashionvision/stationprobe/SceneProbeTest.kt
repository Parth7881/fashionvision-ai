package ai.fashionvision.stationprobe

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SceneProbeTest {

    private fun cells(value: Int) = IntArray(CELL_COUNT) { value }

    private fun probe() = SceneProbe(smoothing = 1.0)

    private fun ms(value: Long) = value * 1_000_000L

    private fun ProbeResult.snap(): ProbeSnapshot {
        assertTrue("expected Accepted, got $this", this is ProbeResult.Accepted)
        return (this as ProbeResult.Accepted).snapshot
    }

    @Test
    fun firstFrameHasNoRateAndNoChange() {
        val s = probe().accept(ms(0), cells(120)).snap()
        assertEquals(1L, s.frames)
        assertEquals(0.0, s.fps, 0.0001)
        assertEquals(0, s.changeLevel)
        assertEquals("still", s.changeLabel)
        assertEquals(0L, s.steadyMillis)
    }

    @Test
    fun rateIsDerivedFromFrameTimestamps() {
        val p = probe()
        var last = p.accept(ms(0), cells(120)).snap()
        for (i in 1..9) last = p.accept(ms(i * 50L), cells(120)).snap()
        assertEquals(10L, last.frames)
        assertEquals(20.0, last.fps, 0.1)
        assertEquals(0L, last.gaps)
        assertEquals(0L, last.dropped)
    }

    @Test
    fun lightLabelsTrackBrightness() {
        assertEquals("too dark", probe().accept(ms(0), cells(10)).snap().lightLabel)
        assertEquals("good", probe().accept(ms(0), cells(128)).snap().lightLabel)
        assertEquals("too bright", probe().accept(ms(0), cells(250)).snap().lightLabel)
    }

    @Test
    fun steadySceneAccumulatesSteadyTime() {
        val p = probe()
        p.accept(ms(0), cells(120))
        p.accept(ms(100), cells(120))
        val s = p.accept(ms(200), cells(120)).snap()
        assertEquals(0, s.changeLevel)
        assertEquals(200L, s.steadyMillis)
    }

    @Test
    fun sceneChangeRaisesLevelAndResetsSteadyTime() {
        val p = probe()
        p.accept(ms(0), cells(60))
        p.accept(ms(100), cells(60))
        val s = p.accept(ms(200), cells(140)).snap()
        assertTrue(s.changeLevel > 50)
        assertEquals("scene changing", s.changeLabel)
        assertEquals(0L, s.steadyMillis)
    }

    @Test
    fun backwardsTimestampIsDroppedAndStateSurvives() {
        val p = probe()
        p.accept(ms(0), cells(60))
        p.accept(ms(100), cells(60))
        val rejected = p.accept(ms(50), cells(200))
        assertTrue(rejected is ProbeResult.Dropped)
        assertEquals(2L, p.frames)
        val s = p.accept(ms(200), cells(60)).snap()
        assertEquals(3L, s.frames)
        assertEquals(1L, s.dropped)
        assertEquals(200L, s.steadyMillis)
    }

    @Test
    fun repeatedTimestampIsDropped() {
        val p = probe()
        p.accept(ms(0), cells(60))
        p.accept(ms(100), cells(60))
        assertTrue(p.accept(ms(100), cells(60)) is ProbeResult.Dropped)
        assertEquals(2L, p.frames)
    }

    @Test
    fun longGapResetsRateSteadyAndBaseline() {
        val p = probe()
        p.accept(ms(0), cells(60))
        p.accept(ms(100), cells(60))
        val s = p.accept(ms(2_000), cells(200)).snap()
        assertEquals(3L, s.frames)
        assertEquals(1L, s.gaps)
        assertEquals(0.0, s.fps, 0.0001)
        assertEquals(0, s.changeLevel)
        assertEquals("still", s.changeLabel)
        assertEquals(0L, s.steadyMillis)
    }

    @Test
    fun rateRebuildsAfterGap() {
        val p = probe()
        p.accept(ms(0), cells(120))
        p.accept(ms(5_000), cells(120))
        val s = p.accept(ms(5_050), cells(120)).snap()
        assertEquals(20.0, s.fps, 0.1)
        assertEquals(1L, s.gaps)
        assertEquals(50L, s.steadyMillis)
    }

    @Test
    fun gapShorterThanThresholdIsNotADiscontinuity() {
        val p = probe()
        p.accept(ms(0), cells(120))
        val s = p.accept(ms(900), cells(120)).snap()
        assertEquals(0L, s.gaps)
        assertEquals(900L, s.steadyMillis)
    }

    @Test
    fun discardClearsRetainedFrameAndCounters() {
        val p = probe()
        p.accept(ms(0), cells(60))
        p.accept(ms(100), cells(200))
        p.discard()
        assertEquals(0L, p.frames)
        val s = p.accept(ms(900), cells(200)).snap()
        assertEquals(1L, s.frames)
        assertEquals(0L, s.dropped)
        assertEquals(0.0, s.fps, 0.0001)
        assertEquals(0, s.changeLevel)
        assertEquals(0L, s.steadyMillis)
    }

    @Test
    fun timestampsBeforeDiscardDoNotConstrainTheNextSession() {
        val p = probe()
        p.accept(ms(10_000), cells(60))
        p.discard()
        assertTrue(p.accept(ms(5), cells(60)) is ProbeResult.Accepted)
    }

    @Test(expected = IllegalArgumentException::class)
    fun wrongCellCountIsRejected() {
        probe().accept(ms(0), IntArray(CELL_COUNT - 1))
    }
}
