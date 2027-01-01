package ai.fashionvision.gridprobe

import java.util.Locale

data class Delivery(
    val width: Int, val height: Int, val left: Int, val top: Int,
    val right: Int, val bottom: Int, val rotation: Int
) {
    val full get() = left == 0 && top == 0 && right == width && bottom == height
}

data class Lens(
    val camera: String, val crop: List<Int>, val zoom: Float, val focal: Float, val mode: Int?
) {
    val valid get() = camera.isNotBlank() && crop.size == 4 &&
        crop[0] < crop[2] && crop[1] < crop[3] &&
        zoom.isFinite() && zoom > 0f && focal.isFinite() && focal > 0f
}

data class StreamReport(
    val issue: String?, val frames: Int, val matched: Int, val rate: Double,
    val maxGapMs: Long, val first: Delivery?, val correction: Int?,
    val station: StationReport? = null, val unpairedResults:Int = 0
) {
    fun text(): String {
        val delivery = first ?: return "No frames received. Check camera access."
        val crop = if (delivery.full) "full crop" else "cropped"
        val fps = String.format(Locale.ROOT, "%.1f", rate)
        return listOf(
            station?.text() ?: issue ?: "Stable frame size and lens data",
            "${delivery.width} × ${delivery.height}  ·  $crop  ·  ${delivery.rotation}°",
            "$matched/$frames matched  ·  $fps fps  ·  max gap $maxGapMs ms",
            "Lens correction mode ${correction ?: "unknown"}"
        ).joinToString("\n") + if (station == null) "" else "\n$unpairedResults unpaired results in span"
    }
}

/** One bounded run. Camera2 and CameraX callbacks may arrive in either order. */
class StreamAudit(withMarkers:Boolean = false) {
    companion object {
        const val WIDTH = 1920
        const val HEIGHT = 1440
        const val DURATION_MS = 8000L
        private const val LIMIT = 1024
    }

    private val timestamps = ArrayList<Long>()
    private val metadata = HashMap<Long, Lens>()
    private var first: Delivery? = null
    private var issue: String? = null
    private var stopped = false
    private var station = if (withMarkers) StationWindow() else null

    @Synchronized fun markers(stamp:Long, tags:Map<Int,Dot>, elapsedMs:Long,
                              fault:MarkerFault?=null):String? {
        val window = station ?: return null
        if (stopped || issue != null) return null
        if (timestamps.lastOrNull() != stamp || window.processed+1 != timestamps.size) {
            issue = "Detector timestamp mismatch"
            return null
        }
        return window.sample(stamp,tags,elapsedMs,fault)
    }

    @Synchronized fun frame(stamp: Long, delivery: Delivery) {
        if (stopped) return
        if (timestamps.size >= LIMIT) {
            issue = "Too many frames"
            return
        }
        if (first == null) first = delivery
        if (issue == null) issue = when {
            stamp <= 0 || stamp <= (timestamps.lastOrNull() ?: 0L) -> "Frame time repeated or reversed"
            delivery != first -> "Stream geometry changed"
            delivery.width != WIDTH || delivery.height != HEIGHT -> "Unexpected frame size"
            !delivery.full -> "Partial camera frame"
            delivery.rotation != 90 && delivery.rotation != 270 -> "Hold the phone upright"
            else -> null
        }
        timestamps.add(stamp)
    }

    @Synchronized fun result(stamp: Long, lens: Lens) {
        if (stopped) return
        if (metadata.size >= LIMIT) issue = "Too many camera results"
        else if (metadata.put(stamp, lens) != null) issue = "Duplicate camera result"
    }

    @Synchronized fun cancel() {
        stopped = true
        timestamps.clear()
        metadata.clear()
        first = null
        station = null
    }

    @Synchronized fun finish(stalled: Boolean = false): StreamReport {
        val count = timestamps.size
        val lenses = timestamps.mapNotNull { metadata[it] }
        val span = if (count < 2) 0L else timestamps.last() - timestamps.first()
        val gap = timestamps.zipWithNext { a, b -> b - a }.maxOrNull() ?: 0L
        val problem = issue ?: when {
            stopped || count == 0 -> "No camera frames"
            stalled || gap > 1_000_000_000L -> "Camera feed interrupted"
            span < 5_000_000_000L -> "Too little frame history"
            lenses.size != count -> "Incomplete camera metadata"
            lenses.any { !it.valid } -> "Invalid lens data"
            lenses.any { it != lenses.first() } -> "Lens or sensor crop changed"
            station?.let { it.processed != count } == true -> "Detector did not finish"
            else -> null
        }
        val rate = if (span > 0) (count - 1) * 1e9 / span else 0.0
        val unpaired = if (count==0) 0 else metadata.keys.count {
            it in timestamps.first()..timestamps.last()
        } - lenses.size
        val report = StreamReport(problem,count,lenses.size,rate,gap/1_000_000L,
            first,lenses.firstOrNull()?.mode,station?.report(problem),unpaired.coerceAtLeast(0))
        cancel()
        return report
    }
}
