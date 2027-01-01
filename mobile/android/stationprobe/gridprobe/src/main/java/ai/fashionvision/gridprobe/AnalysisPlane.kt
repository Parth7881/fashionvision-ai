package ai.fashionvision.gridprobe

import java.nio.ByteBuffer

/** CameraX crop is half-open in the raw buffer. Never reapply the sensor crop. */
class AnalysisPlane(
    private val width: Int, private val height: Int,
    private val left: Int, private val top: Int, right: Int, bottom: Int,
    private val rotation: Int
) {
    init {
        require(width in 1..2560 && height in 1..2560 && width * height <= 2560 * 1920)
        require(left in 0 until width && right in (left + 1)..width)
        require(top in 0 until height && bottom in (top + 1)..height)
        require(rotation == 0 || rotation == 90 || rotation == 180 || rotation == 270)
    }

    private val columns = right - left
    private val rows = bottom - top
    val uprightWidth = if (rotation % 180 == 0) columns else rows
    val uprightHeight = if (rotation % 180 == 0) rows else columns

    /** Detector borrows our copy only. The source plane belongs to CameraX. */
    fun <T> withPixels(buffer:ByteBuffer,rowStride:Int,pixelStride:Int,detect:(ByteArray)->T):T {
        val pixels=read(buffer,rowStride,pixelStride)
        return try { detect(pixels) } finally { pixels.fill(0) }
    }

    fun read(buffer: ByteBuffer, rowStride: Int, pixelStride: Int): ByteArray {
        val source = buffer.duplicate()
        val lastColumn = (width - 1L) * pixelStride
        require(pixelStride > 0 && rowStride > lastColumn)
        // Padding after the last real pixel isn't guaranteed to be mapped.
        require((height - 1L) * rowStride + lastColumn < source.remaining())
        val start = source.position() + top * rowStride + left * pixelStride
        val pixels = ByteArray(columns * rows)
        val step = when (rotation) {
            0 -> 1
            90 -> rows
            180 -> -1
            else -> -rows
        }
        for (y in 0 until rows) {
            val offset = start + y * rowStride
            if (rotation == 0 && pixelStride == 1) {
                source.position(offset)
                source.get(pixels, y * columns, columns)
                continue
            }
            var dest = when (rotation) {
                0 -> y * columns
                90 -> rows - 1 - y
                180 -> pixels.lastIndex - y * columns
                else -> (columns - 1) * rows + y
            }
            for (x in 0 until columns) {
                pixels[dest] = source.get(offset + x * pixelStride)
                dest += step
            }
        }
        return pixels
    }
}
