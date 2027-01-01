package ai.fashionvision.gridprobe

import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.ln

data class Dot(val x: Double, val y: Double) {
    fun distance(p: Dot) = hypot(x-p.x, y-p.y)
}
data class StreamKey(val width:Int, val height:Int, val rotation:Int, val camera:String,
                     val crop:List<Int>, val zoom:Float, val mode:Int?, val focal:Float = 1f)
data class Progress(val count:Int, val hint:String, val reset:Boolean=false)

// The first stable detection is for framing only. Score a new series after the
// camera reports a successful AF lock on the same timestamp as the image.
class FocusGate {
    enum class Step { FIND_GRID, WAIT, COLLECT, FAILED, LOST }
    private var started:Long?=null
    private var verified=false

    fun request(ms:Long) {
        check(started==null)
        started=ms
    }

    fun frame(ms:Long,locked:Boolean,moving:Boolean):Step {
        val start=started ?: return Step.FIND_GRID
        if(verified && (!locked || moving)) return Step.LOST
        if(!verified && ms-start>=8000L) return Step.FAILED
        if(!locked || moving) return Step.WAIT
        verified=true
        return Step.COLLECT
    }
}

// Resolve the eight equivalent orderings in upright crop coordinates.
fun canonical(p:List<Dot>):List<Dot> {
    require(p.size==64)
    val first=listOf(0,7,56,63).minBy { p[it].x+p[it].y }
    val a=if(first%8==0) 1 else -1
    val b=if(first<8) 8 else -8
    val horizontal=p[first+7*a].x>p[first+7*b].x
    return List(64){p[first+(it%8)*(if(horizontal) a else b)+(it/8)*(if(horizontal) b else a)]}
}

class GridSeries {
    private var key:StreamKey?=null
    private var focus=0f
    private val views=mutableListOf<List<Dot>>()
    private val tilts=mutableListOf<Dot>()
    private var hold:List<Dot>?=null
    private var streak=0
    private var last=-1L
    private var ready=0L
    val size get()=views.size

    fun clear(){
        views.clear()
        tilts.clear()
        hold=null
        key=null
        streak=0
        last=-1
        ready=0
    }

    fun complete()=if(size==5) views.toList() else null

    fun miss(hint:String):Progress {
        streak=0
        hold=null
        if (views.isEmpty()) key=null
        return Progress(size,hint)
    }

    fun accept(raw:List<Dot>,stream:StreamKey,dioptres:Float,ms:Long):Progress {
        val prior=key
        val change=when {
            !dioptres.isFinite() || dioptres<0 -> "Invalid focus"
            !stream.zoom.isFinite() || stream.zoom<=0 -> "Invalid zoom"
            !stream.focal.isFinite() || stream.focal<=0 -> "Invalid focal length"
            prior==null -> null
            prior.camera!=stream.camera -> "Camera changed"
            prior.width!=stream.width || prior.height!=stream.height -> "Resolution changed"
            prior.rotation!=stream.rotation -> "Orientation changed"
            prior.focal!=stream.focal -> "Focal length changed"
            prior.zoom!=stream.zoom -> "Zoom changed"
            prior.crop!=stream.crop -> "Crop changed"
            prior.mode!=stream.mode -> "Correction changed"
            abs(dioptres-focus)>0.5f -> "Focus changed"
            else -> null
        }
        if(change!=null){
            clear()
            return Progress(0,"$change. Return to the centre.",true)
        }
        if(ms<=last || ms<ready || size==5) return Progress(size,"Move to the next angle.")
        if(ms-last>1000) miss("Hold still.")
        last=ms
        if(raw.size!=64 || raw.any{it.x !in 4.0..(stream.width-4.0) || it.y !in 4.0..(stream.height-4.0)})
            return miss("Fit all the squares inside the preview.")
        val p=canonical(raw)
        val top=p[0].distance(p[7])
        val bottom=p[56].distance(p[63])
        val left=p[0].distance(p[56])
        val right=p[7].distance(p[63])
        if(minOf(top,bottom,left,right)<minOf(stream.width,stream.height)*0.32)
            return miss("Move closer. Keep the white border visible.")
        val tilt=Dot(ln(top/bottom),ln(left/right))
        if(tilts.any{it.distance(tilt)<0.045}) return miss("Move farther to one side. Aim at the centre.")
        // Even the first three-frame hold must come from one stream.
        if(key==null) {
            key=stream
            focus=dioptres
        }
        val ref=hold
        if(ref==null || p.indices.any{p[it].distance(ref[it])>minOf(stream.width,stream.height)*0.012}){
            hold=p
            streak=0
        }
        if(++streak<3) return Progress(size,"Hold still for a moment.")
        views.add(p)
        tilts.add(tilt)
        ready=ms+1000
        return miss(if(size==5) "Checking the five views…" else "Angle saved. Keep the grid centred.")
    }
}
