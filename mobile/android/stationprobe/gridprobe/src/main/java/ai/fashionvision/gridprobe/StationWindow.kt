package ai.fashionvision.gridprobe

import java.util.Locale
import kotlin.math.abs
import kotlin.math.atan2

private val required = setOf(10,11,12,20,21,22,23)

enum class MarkerFault(val hint:String) {
    SMALL("Squares too small · move closer"),
    DISTORTED("Distorted square · face the board straight on"),
    DUPLICATE("Duplicate marker · keep only one board in view")
}

private fun missingHint(tags:Map<Int,Dot>):String {
    val missing = required-tags.keys
    val instruction = when {
        missing.isEmpty() -> "Check board IDs"
        missing.size==7 -> "Fill the preview with one clear board"
        missing==setOf(11) -> "Check middle marker on the left"
        missing.all { it in setOf(12,20,21) } -> "Check top markers"
        missing.all { it in setOf(10,22,23) } -> "Check bottom markers"
        missing.all { it in 10..12 } -> "Check left column"
        missing.all { it in 20..23 } -> "Check right markers"
        else -> "Show the full board with a white margin"
    }
    return "${7-missing.size}/7 · $instruction"
}

// Match the upright geometry guards in measurement/station.py and station_audit.py.
// No reference target size, height or clothing information enters this calculation.
fun stationIssue(tags: Map<Int,Dot>): String? {
    if (tags.keys != required) return missingHint(tags)
    if (tags.values.any { !(it.x >= 0 && it.x < StreamAudit.HEIGHT &&
                it.y >= 0 && it.y < StreamAudit.WIDTH) }) return "Check marker bounds"
    val tape = (10..12).map(tags::getValue)
    val step1 = tape[0].y - tape[1].y
    val step2 = tape[1].y - tape[2].y
    val span = step1 + step2
    if (step1<=0 || step2<=0) return "Keep the board upright"
    if (span < 240) return "Move closer with the full board visible"
    if (tape.maxOf { it.x }-tape.minOf { it.x } > span/60) {
        val dx = tape[2].x-tape[0].x
        if (abs(dx)<=span/60) return "Check middle marker alignment"
        val turn = if (dx>0) "clockwise" else "counterclockwise"
        val degrees = Math.toDegrees(atan2(abs(dx),span))
        return String.format(Locale.ROOT,"Rotate phone %s %.1f°",turn,degrees)
    }
    if (abs(step1-step2)>span*.02) {
        val side = if (step2>step1) "Top" else "Bottom"
        return "$side gap larger · keep phone parallel to board"
    }
    val (a,b,c,d) = (20..23).map(tags::getValue)
    fun aligned(u:Double,v:Double,tilt:Double,other:Double): Boolean {
        val limit = .025*(u+v)
        return minOf(u,v)>0 && maxOf(abs(u-v),abs(tilt),abs(other)) <= limit
    }
    if (!aligned(b.x-a.x,c.x-d.x,a.y-b.y,d.y-c.y) ||
        !aligned(d.y-a.y,c.y-b.y,a.x-d.x,b.x-c.x)) return "Face the board straight on"
    return null
}

data class StationReport(val complete:Int, val processed:Int, val slowestMs:Long,
                         val reason:String?, val points:Map<Int,Dot>?, val detected:Int) {
    fun text(): String {
        val stats = "$detected/$processed full sets · $complete aligned · max ${slowestMs} ms"
        val p = points ?: return (reason ?: "No stable markers")+"\n"+stats
        val reference = p.getValue(10).y-p.getValue(12).y
        val left = p.getValue(23).y-p.getValue(20).y
        val right = p.getValue(22).y-p.getValue(21).y
        val ratio = String.format(Locale.ROOT,"%.5f",(left+right)/(2*reference))
        return "Stable markers · Ratio $ratio\n$stats\nUpright pixels only\n"+centresJson()
    }

    fun centresJson():String {
        val p = points ?: return "null"
        return required.joinToString(",",prefix="{",postfix="}") {
            val dot = p.getValue(it)
            String.format(Locale.ROOT,"\"%d\":[%.3f,%.3f]",it,dot.x,dot.y)
        }
    }
}

/** Worker results are admitted only under StreamAudit's monitor. Keep no image data.
 * Require a continuous final hold. Never select the reading nearest a reference. */
class StationWindow {
    var processed = 0
        private set
    private var complete = 0
    private var detected = 0
    private var slowestMs = 0L
    private data class Sample(val stamp:Long,val points:Map<Int,Dot>,val tolerance:Double)
    private val recent = ArrayDeque<Sample>()
    private var hint:String? = "Waiting for markers"

    fun sample(stamp:Long, tags:Map<Int,Dot>, elapsedMs:Long, fault:MarkerFault?=null):String {
        processed++
        slowestMs = maxOf(slowestMs,elapsedMs)
        if (fault==null && tags.keys==required) detected++
        val issue = fault?.hint ?: stationIssue(tags)
        if (issue != null) {
            recent.clear()
            hint = issue
            return issue
        }
        complete++
        val limit = (tags.getValue(10).y-tags.getValue(12).y)*.01
        if (recent.isNotEmpty() && stamp-recent.last().stamp !in 1..300_000_000L) recent.clear()
        // Keep the shortest final interval satisfying both duration and count.
        // Require every pair to agree, including excursions either side of the first sample.
        recent.addLast(Sample(stamp,tags.toMap(),limit))
        while (recent.size>5 && stamp-recent[1].stamp>=250_000_000L) recent.removeFirst()
        val conflict = recent.indexOfLast { old ->
            tags.any { (id,p) -> p.distance(old.points.getValue(id))>minOf(limit,old.tolerance) }
        }
        repeat(conflict+1) { recent.removeFirst() }
        hint = when {
            recent.size>=5 && stamp-recent.first().stamp>=250_000_000L -> null
            conflict>=0 || hint==MOTION -> MOTION
            else -> "7/7 · hold steady"
        }
        return hint ?: "7/7 aligned · keep still"
    }

    fun report(problem:String?):StationReport {
        val reason = problem ?: hint
        return StationReport(complete,processed,slowestMs,reason,
            if (reason==null) recent.last().points else null,detected)
    }

    private companion object {
        const val MOTION = "Markers shifted · use a stable support"
    }
}
