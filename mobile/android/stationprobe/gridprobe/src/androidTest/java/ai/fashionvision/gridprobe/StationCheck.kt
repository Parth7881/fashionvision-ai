package ai.fashionvision.gridprobe

import android.content.Context
import android.graphics.ImageFormat
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.os.Bundle
import java.nio.ByteBuffer
import kotlin.math.abs
import org.opencv.core.CvType
import org.opencv.core.Mat
import org.opencv.objdetect.ArucoDetector
import org.opencv.objdetect.DetectorParameters
import org.opencv.objdetect.Objdetect

/** Instrumentation only. Never opens the camera or saves an image. */
object StationCheck {
    fun inventory(context: Context, out: Bundle) {
        val sizes = sortedSetOf<String>()
        var missing = 0
        try {
            val manager = context.getSystemService(CameraManager::class.java) ?: return
            for (id in manager.cameraIdList) {
                val info = manager.getCameraCharacteristics(id)
                if (info[CameraCharacteristics.LENS_FACING] != CameraCharacteristics.LENS_FACING_BACK) continue
                val outputs = info[CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP]
                    ?.getOutputSizes(ImageFormat.YUV_420_888)
                if (outputs.isNullOrEmpty()) missing++
                else for (size in outputs) {
                    if (size.width in 1..2560 && size.height in 1..2560 &&
                        size.width * size.height <= 2560 * 1920) sizes.add(size.toString())
                }
            }
            out.putString("rear_yuv_candidates", sizes.joinToString(",").ifEmpty { "none" })
            out.putInt("missing_maps", missing)
        } catch (_: Exception) {
            out.putString("rear_yuv_candidates", "unavailable")
        }
    }

    // Asymmetric synthetic 3+4 markers. Each rotation must recover the same
    // identity at the same upright pixel, not merely return a count of seven.
    fun rotations(): Int {
        val dictionary = Objdetect.getPredefinedDictionary(Objdetect.DICT_4X4_50)
        val parameters = DetectorParameters()
        parameters.set_cornerRefinementMethod(Objdetect.CORNER_REFINE_SUBPIX)
        val detector = ArucoDetector(dictionary, parameters)
        val centres = mapOf(
            10 to (120 to 1020), 11 to (120 to 720), 12 to (120 to 420),
            20 to (490 to 320), 21 to (590 to 320), 22 to (590 to 1070), 23 to (490 to 1070)
        )
        val width = 1080
        val height = 1440
        val board = ByteArray(width * height) { -1 }
        val marker = Mat()
        try {
            for ((id, centre) in centres) {
                val side = if (id < 20) 30 else 24
                Objdetect.generateImageMarker(dictionary, id, side, marker)
                val pattern = ByteArray(side * side)
                marker.get(0, 0, pattern)
                for (r in 0 until side) {
                    val dest = (centre.second - side/2 + r) * width + centre.first - side/2
                    pattern.copyInto(board, dest, r * side, (r+1) * side)
                }
            }
        } finally { marker.release() }
        for (rotation in listOf(0,90,180,270)) {
            val w = if (rotation % 180 == 0) width else height
            val h = if (rotation % 180 == 0) height else width
            val row = w + 21
            val source = ByteArray(row * (h + 11))
            for (y in 0 until height) for (x in 0 until width) {
                val pos = when (rotation) {
                    0 -> y * row + x
                    90 -> (width-1-x) * row + y
                    180 -> (height-1-y) * row + width-1-x
                    else -> x * row + height-1-y
                }
                source[3*row + 5 + pos] = board[y*width + x]
            }
            val layout = AnalysisPlane(w+13, h+11, 5, 3, 5+w, 3+h, rotation)
            val pixels = layout.read(ByteBuffer.wrap(source), row, 1)
            check(pixels.contentEquals(board))
            val gray = Mat(layout.uprightHeight, layout.uprightWidth, CvType.CV_8UC1)
            val ids = Mat()
            val corners = mutableListOf<Mat>()
            try {
                gray.put(0, 0, pixels)
                detector.detectMarkers(gray, corners, ids)
                val remaining = centres.toMutableMap()
                for ((index, square) in corners.withIndex()) {
                    val expected = checkNotNull(remaining.remove(ids[index,0][0].toInt()))
                    val points = List(4) { square[0,it] }
                    check(abs(points.map { it[0] }.average() - (expected.first - 0.5)) < 0.5)
                    check(abs(points.map { it[1] }.average() - (expected.second - 0.5)) < 0.5)
                }
                check(remaining.isEmpty())
            } finally {
                corners.forEach { it.release() }
                ids.release()
                gray.release()
            }
        }
        return 4
    }
}
