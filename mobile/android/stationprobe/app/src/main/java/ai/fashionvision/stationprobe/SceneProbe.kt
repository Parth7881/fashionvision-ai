package ai.fashionvision.stationprobe

import kotlin.math.abs
import kotlin.math.roundToInt

const val GRID = 8
const val CELL_COUNT = GRID * GRID

/** Aggregate diagnostics only. Never a pose, depth, fit or readiness signal. */
data class ProbeSnapshot(
    val frames: Long,
    val dropped: Long,
    val gaps: Long,
    val fps: Double,
    val lightLevel: Int,
    val lightLabel: String,
    val changeLevel: Int,
    val changeLabel: String,
    val steadyMillis: Long,
)

sealed interface ProbeResult {
    data class Accepted(val snapshot: ProbeSnapshot) : ProbeResult
    data class Dropped(val reason: String) : ProbeResult
}

/**
 * Pure state/analysis maths: no Android types, numbers out only.
 * Retains at most one previous frame of [CELL_COUNT] luminance samples, in memory, while a
 * session is active; [discard] releases it. Instances are not thread safe: one per session,
 * created and used only on the analyzer thread.
 */
class SceneProbe(private val smoothing: Double = 0.3) {

    var frames: Long = 0L
        private set

    private var dropped = 0L
    private var gaps = 0L
    private var started = false
    private var lastNs = 0L
    private var windowStartNs = 0L
    private var windowFrames = 0L
    private var light = -1.0
    private var change = 0.0
    private var previous: IntArray? = null
    private var steadyNs = 0L

    /** Releases the retained luminance sample and all derived state. */
    fun discard() {
        frames = 0L
        dropped = 0L
        gaps = 0L
        started = false
        lastNs = 0L
        windowStartNs = 0L
        windowFrames = 0L
        light = -1.0
        change = 0.0
        previous = null
        steadyNs = 0L
    }

    fun accept(timestampNs: Long, cells: IntArray): ProbeResult {
        require(cells.size == CELL_COUNT) { "expected $CELL_COUNT cells, got ${cells.size}" }

        if (started && timestampNs <= lastNs) {
            dropped += 1
            return ProbeResult.Dropped("non-monotonic timestamp")
        }

        val gap = started && timestampNs - lastNs > MAX_GAP_NS
        if (!started || gap) {
            if (gap) gaps += 1
            windowStartNs = timestampNs
            windowFrames = 0L
            steadyNs = timestampNs
            change = 0.0
            previous = null
        }
        started = true
        lastNs = timestampNs
        frames += 1
        windowFrames += 1

        val mean = cells.sum().toDouble() / cells.size
        light = if (light < 0.0) mean else light + smoothing * (mean - light)

        val old = previous
        var delta = 0.0
        if (old != null) {
            var total = 0L
            for (i in cells.indices) total += abs(cells[i] - old[i]).toLong()
            delta = total.toDouble() / cells.size
            change += smoothing * (delta - change)
            if (delta > MOVING_DELTA) steadyNs = timestampNs
        }
        previous = cells.copyOf()

        val span = lastNs - windowStartNs
        val fps = if (windowFrames > 1L && span > 0L) {
            (windowFrames - 1L) * 1_000_000_000.0 / span
        } else {
            0.0
        }
        val lightLevel = (light * 100.0 / 255.0).roundToInt().coerceIn(0, 100)
        val changeLevel = (change * 100.0 / FULL_CHANGE).roundToInt().coerceIn(0, 100)
        val steadyMillis = ((lastNs - steadyNs) / 1_000_000L).coerceAtLeast(0L)

        return ProbeResult.Accepted(
            ProbeSnapshot(
                frames, dropped, gaps, fps,
                lightLevel, lightLabel(lightLevel),
                changeLevel, changeLabel(changeLevel),
                steadyMillis,
            )
        )
    }

    fun lightLabel(level: Int): String = when {
        level < 12 -> "too dark"
        level < 28 -> "dim"
        level <= 82 -> "good"
        level <= 92 -> "bright"
        else -> "too bright"
    }

    fun changeLabel(level: Int): String = when {
        level < 3 -> "still"
        level < 12 -> "slight change"
        else -> "scene changing"
    }

    companion object {
        const val MOVING_DELTA = 6.0
        const val FULL_CHANGE = 48.0

        /** Longer than this between frames restarts the rate window, steady interval and baseline. */
        const val MAX_GAP_NS = 1_000_000_000L
    }
}
