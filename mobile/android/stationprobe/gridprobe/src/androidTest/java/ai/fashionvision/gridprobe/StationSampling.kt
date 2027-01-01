package ai.fashionvision.gridprobe

import android.os.Bundle
import android.os.SystemClock
import org.opencv.core.CvType
import org.opencv.core.Mat
import org.opencv.core.Size
import org.opencv.imgproc.Imgproc
import org.opencv.objdetect.Objdetect
import kotlin.math.abs
import kotlin.math.round

/** Generated pixels only. Measures detector cost separately from scene generation. */
object StationSampling {
    private val dictionary = Objdetect.getPredefinedDictionary(Objdetect.DICT_4X4_50)

    fun run(out: Bundle) {
        val scratch = Mat.ones(3,4,CvType.CV_8UC1)
        try {
            scratch.clearImage()
            check(!scratch.empty() && org.opencv.core.Core.countNonZero(scratch)==0)
        } finally { scratch.release() }
        val detector = StationDetector()
        var rotated = 0
        for (height in listOf(640, 1440, 1920, 2304, 2560)) {
            val successes = IntArray(2)
            val elapsed = mutableListOf<Long>()
            val frame = Mat(height, height * 3 / 4, CvType.CV_8UC1)
            try {
                for (long in listOf(false, true)) for (depth in listOf(1950, 2000, 2050)) {
                    val truth = render(frame, depth, long)
                    if (height == 1920) {
                        val upright = ByteArray(height*frame.cols())
                        frame.get(0,0,upright)
                        for (rotation in listOf(90,270)) {
                            val raw = ByteArray(upright.size)
                            val width = frame.cols()
                            for (y in 0 until height) for (x in 0 until width) {
                                val index = if (rotation==90) (width-1-x)*height+y else x*height+height-1-y
                                raw[index] = upright[y*width+x]
                            }
                            val layout = AnalysisPlane(height,width,0,0,height,width,0)
                            var held:ByteArray? = null
                            val result = layout.withPixels(java.nio.ByteBuffer.wrap(raw),height,1) {
                                held = it
                                detector.detect(it,rotation).points
                            }
                            check(checkNotNull(held).all { it == 0.toByte() })
                            check(stationIssue(result)==null && truth.all { (id,p) ->
                                p.distance(result.getValue(id))<0.71
                            })
                            // Send synthetic coordinates only, through the same audit and
                            // serialization used for the on-screen reading. No camera access.
                            val run = StreamAudit(true)
                            val delivery = Delivery(1920,1440,0,0,1920,1440,rotation)
                            val lens = Lens("fixture",listOf(0,0,1920,1440),1f,4f,null)
                            for (i in 1..60) {
                                val stamp = i*100_000_000L
                                run.frame(stamp,delivery)
                                run.markers(stamp,result,0)
                                run.result(stamp,lens)
                            }
                            val report = checkNotNull(run.finish().station)
                            check(report.points!=null)
                            check(run.finish().station==null)
                            val cancelled = StreamAudit(true)
                            cancelled.frame(1L,delivery)
                            cancelled.markers(1L,result,0)
                            cancelled.cancel()
                            cancelled.frame(2L,delivery)
                            cancelled.result(2L,lens)
                            check(cancelled.markers(2L,result,0)==null)
                            val late = cancelled.finish()
                            check(late.frames==0 && late.station==null && late.matched==0)
                            val slot = (if(long) "long-" else "short-") + (1+(depth-1950)/50)
                            out.putString("fixture_${rotation}_$slot",report.centresJson())
                            rotated++
                        }
                    }
                    for (blur in 0..1) {
                        if (blur == 1) Imgproc.GaussianBlur(frame, frame, Size(0.0, 0.0), 2.0)
                        val start = SystemClock.elapsedRealtimeNanos()
                        val found = detector.centres(frame).points
                        elapsed.add(SystemClock.elapsedRealtimeNanos() - start)
                        if (found.keys == truth.keys && found.all { (id, p) ->
                                val expected = truth.getValue(id)
                                abs(p.x - expected.x) < 0.5 && abs(p.y - expected.y) < 0.5
                            }) successes[blur]++
                    }
                }
            } finally { frame.release() }
            elapsed.sort()
            val medianUs = (elapsed[5] + elapsed[6]) / 2000
            out.putString("sampling_$height", "sharp=${successes[0]} blur=${successes[1]} " +
                "median_us=$medianUs max_us=${elapsed.last() / 1000}")
            if (height == 640) check(successes.all { it == 0 })
        }
        out.putInt("marker_rotations",rotated)
        out.putInt("cleared_and_cancelled",rotated)
        check(rotated==12)
    }

    private fun render(frame: Mat, depth: Int, long: Boolean): Map<Int, Dot> {
        val width = frame.cols()
        val height = frame.rows()
        val scale = round(height * 1003.0 / 1440) / depth
        val bottom = if (long) 200 else 500
        val top = if (long) 1700 else 1300
        val positions = mapOf(
            10 to (-400 to 300), 11 to (-400 to 900), 12 to (-400 to 1500),
            20 to (-100 to top), 21 to (100 to top), 22 to (100 to bottom), 23 to (-100 to bottom)
        )
        val bytes = ByteArray(width * height) { 224.toByte() }
        val expected = mutableMapOf<Int, Dot>()
        val marker = Mat()
        try {
            for ((id, position) in positions) {
                val side = round((if (id < 20) 60 else 48) * scale).toInt()
                val left = round(width / 2.0 + position.first * scale).toInt() - side / 2
                val y = round(height / 2.0 + (900 - position.second) * scale).toInt() - side / 2
                expected[id] = Dot(left + (side - 1) / 2.0, y + (side - 1) / 2.0)
                Objdetect.generateImageMarker(dictionary, id, side, marker)
                val square = ByteArray(side * side)
                marker.get(0, 0, square)
                for (i in 0 until side) {
                    square.copyInto(bytes, (y+i)*width + left, i*side, (i+1)*side)
                }
            }
            frame.put(0, 0, bytes)
        } finally { marker.release() }
        return expected
    }
}
