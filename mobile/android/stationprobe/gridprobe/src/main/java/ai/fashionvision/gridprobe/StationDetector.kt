package ai.fashionvision.gridprobe

import org.opencv.core.Core
import org.opencv.core.CvType
import org.opencv.core.Mat
import org.opencv.objdetect.ArucoDetector
import org.opencv.objdetect.DetectorParameters
import org.opencv.objdetect.Objdetect
import kotlin.math.hypot

/** One detector per run, confined to the analysis worker. */
class StationDetector {
    private val detector = ArucoDetector(
        Objdetect.getPredefinedDictionary(Objdetect.DICT_4X4_50),
        DetectorParameters().apply { set_cornerRefinementMethod(Objdetect.CORNER_REFINE_SUBPIX) }
    )

    data class Detection(val points:Map<Int,Dot>,val fault:MarkerFault?=null)

    fun detect(pixels:ByteArray, rotation:Int):Detection {
        require(rotation==90 || rotation==270)
        require(pixels.size == StreamAudit.WIDTH*StreamAudit.HEIGHT)
        val raw = Mat(StreamAudit.HEIGHT,StreamAudit.WIDTH,CvType.CV_8UC1)
        val gray = Mat()
        try {
            raw.put(0,0,pixels)
            Core.rotate(raw,gray,if(rotation==90) Core.ROTATE_90_CLOCKWISE else Core.ROTATE_90_COUNTERCLOCKWISE)
            return centres(gray)
        } finally {
            try {
                gray.clearImage()
                raw.clearImage()
            } finally {
                gray.release()
                raw.release()
            }
        }
    }

    fun centres(frame: Mat): Detection {
        val ids = Mat()
        val corners = mutableListOf<Mat>()
        val result = mutableMapOf<Int, Dot>()
        try {
            detector.detectMarkers(frame, corners, ids)
            for ((i, square) in corners.withIndex()) {
                val id = ids[i,0][0].toInt()
                if (id !in 10..12 && id !in 20..23) continue
                if (id in result) return Detection(emptyMap(),MarkerFault.DUPLICATE)
                val points = List(4) { square[0,it] }
                val edges = List(4) { j ->
                    val a = points[j]
                    val b = points[(j + 1) % 4]
                    hypot(a[0]-b[0], a[1]-b[1])
                }
                if (edges.min() < 16) return Detection(emptyMap(),MarkerFault.SMALL)
                if (edges.max() > 1.2 * edges.min()) return Detection(emptyMap(),MarkerFault.DISTORTED)
                result[id] = Dot(points.map { it[0] }.average(), points.map { it[1] }.average())
            }
        } finally {
            corners.forEach { it.release() }
            ids.release()
        }
        return Detection(result)
    }
}
