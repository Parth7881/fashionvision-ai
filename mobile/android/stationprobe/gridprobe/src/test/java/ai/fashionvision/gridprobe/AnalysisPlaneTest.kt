package ai.fashionvision.gridprobe

import java.nio.ByteBuffer
import org.junit.Assert.*
import org.junit.Test

class AnalysisPlaneTest {
    @Test fun temporaryCopyIsClearedEvenWhenDetectionFails() {
        val plane = AnalysisPlane(3,2,0,0,3,2,0)
        val raw = ByteArray(6) { 17 }
        for (fail in listOf(false,true)) {
            var held:ByteArray? = null
            val outcome = runCatching {
                plane.withPixels(ByteBuffer.wrap(raw),3,1) {
                    held = it
                    if (fail) error("interrupted")
                    it.sum()
                }
            }
            if (fail) assertTrue(outcome.exceptionOrNull() is IllegalStateException)
            else assertEquals(102,outcome.getOrThrow())
            assertArrayEquals(ByteArray(6),held)
            assertTrue(raw.all { it == 17.toByte() })
        }
    }

    @Test fun asymmetricCropOnPaddedReadOnlyPlane() {
        // Raw 6 x 5. Interior 3 x 2 reads [1 2 3] above [4 5 6].
        val expected = mapOf(
            0 to byteArrayOf(1,2,3,4,5,6),
            90 to byteArrayOf(4,1,5,2,6,3),
            180 to byteArrayOf(6,5,4,3,2,1),
            270 to byteArrayOf(3,6,2,5,1,4)
        )
        for (stride in 1..3) {
            val row = 6 * stride + 5
            val origin = 7
            val raw = ByteBuffer.allocateDirect(origin + 4*row + 5*stride + 1)
            for (i in 0 until 6) {
                raw.put(origin + (2+i/3)*row + (1+i%3)*stride, (i+1).toByte())
            }
            val src = raw.asReadOnlyBuffer().apply { position(origin) }
            for ((rotation, pixels) in expected) {
                val plane = AnalysisPlane(6,5,1,2,4,4,rotation)
                assertEquals(if (rotation%180==0) 3 else 2, plane.uprightWidth)
                assertEquals(if (rotation%180==0) 2 else 3, plane.uprightHeight)
                assertArrayEquals(pixels, plane.read(src,row,stride))
                assertEquals(origin, src.position())
                assertEquals(raw.capacity(), src.limit())
            }
        }
    }

    @Test fun noClampingOrInventedPixels() {
        val invalid = listOf(
            { AnalysisPlane(6,5,0,0,6,5,45) },
            { AnalysisPlane(6,5,-1,0,6,5,0) },
            { AnalysisPlane(6,5,2,3,2,4,0) },
            { AnalysisPlane(6,5,1,1,6,6,0) },
            { AnalysisPlane(Int.MAX_VALUE,5,1,1,6,5,0) },
            { AnalysisPlane(2560,2560,1,1,6,5,0) }
        )
        invalid.forEach { make -> assertThrows(IllegalArgumentException::class.java) { make() } }
        val plane = AnalysisPlane(6,5,1,2,4,4,90)
        val bytes = ByteBuffer.allocate(30)
        for ((row,pixel) in listOf(6 to 0,5 to 1,6 to 2,Int.MAX_VALUE to 1)) {
            assertThrows(IllegalArgumentException::class.java) { plane.read(bytes,row,pixel) }
        }
    }
}
