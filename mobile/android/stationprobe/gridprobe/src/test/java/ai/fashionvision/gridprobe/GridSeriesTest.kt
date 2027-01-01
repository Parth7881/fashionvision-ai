package ai.fashionvision.gridprobe

import org.junit.Assert.*
import org.junit.Test

class GridSeriesTest {
    @Test fun standardLargeFourByThreePlaneIsReadable() {
        val data = ByteArray(2560*1920)
        data[data.lastIndex] = 17
        val plane = AnalysisPlane(2560,1920,0,0,2560,1920,0)
        assertArrayEquals(data, plane.read(java.nio.ByteBuffer.wrap(data),2560,1))
    }

    @Test fun framingCannotCombineTwoStreamConfigurations() {
        val series = GridSeries()
        val changed = stream.copy(rotation=270)
        series.accept(points(), stream, 1f, 1000)
        series.accept(points(), stream, 1f, 1200)
        assertEquals(0, series.accept(points(), changed, 1f, 1400).count)
    }

    @Test fun focusRequiresAStationaryConfirmedLockAfterFraming() {
        val gate=FocusGate()
        assertEquals(FocusGate.Step.FIND_GRID,gate.frame(0,true,false))
        gate.request(300)
        assertEquals(FocusGate.Step.WAIT,gate.frame(500,false,false))
        assertEquals(FocusGate.Step.WAIT,gate.frame(700,true,true))
        assertEquals(FocusGate.Step.COLLECT,gate.frame(900,true,false))
        assertEquals(FocusGate.Step.COLLECT,gate.frame(30000,true,false))
        assertEquals(FocusGate.Step.LOST,gate.frame(31000,false,false))
    }

    @Test fun movingLensAndLateConfirmationFailClosed() {
        val gate=FocusGate()
        gate.request(200)
        assertEquals(FocusGate.Step.WAIT,gate.frame(8199,false,false))
        assertEquals(FocusGate.Step.FAILED,gate.frame(8200,true,false))
        val fresh=FocusGate()
        fresh.request(100)
        assertEquals(FocusGate.Step.COLLECT,fresh.frame(300,true,false))
        assertEquals(FocusGate.Step.LOST,fresh.frame(500,true,true))
    }

    private val stream = StreamKey(640,480,90,"0",listOf(0,0,4000,3000),1f,null)
    private fun points(a: Double=0.0,b: Double=0.0) = List(64) {
        val x = it%8-3.5
        val y = it/8-3.5
        val z = 1+a*x+b*y
        Dot(320+36*x/z,240+36*y/z)
    }

    @Test fun needsThreeStableFramesAndRejectsDuplicateViews() {
        val s = GridSeries()
        repeat(2) { assertEquals(0,s.accept(points(),stream,2f,it*200L).count) }
        assertEquals(1,s.accept(points(),stream,2f,400).count)
        repeat(4) { assertEquals(1,s.accept(points(),stream,2f,2000L+it*200).count) }
        assertNull(s.complete())
    }

    @Test fun fiveDifferentPosesAndReset() {
        val s = GridSeries()
        val views=listOf(points(),points(.025),points(-.025),points(0.0,.025),points(0.0,-.025))
        views.forEachIndexed { i,p -> repeat(3) { s.accept(p,stream,2f,i*2000L+it*200) } }
        assertEquals(5,s.complete()!!.size)
        s.clear()
        assertNull(s.complete())
        assertEquals(0,s.size)
    }

    @Test fun incompatibleFramesDoNotMix() {
        for (next in listOf(stream.copy(rotation=0),stream.copy(zoom=2f),
            stream.copy(camera="other"),stream.copy(crop=listOf(2,0,4002,3000)),
            stream.copy(mode=1),stream.copy(width=800))) {
            val s=GridSeries()
            repeat(3){ s.accept(points(),stream,1f,it*200L) }
            assertTrue(s.accept(points(.025),next,1f,2000).reset)
            assertEquals(0,s.size)
        }
    }

    @Test fun resetsExposeTheSpecificOpticalChange() {
        for ((next,reason) in listOf(
            stream.copy(crop=listOf(4,0,4004,3000)) to "crop",
            stream.copy(camera="1") to "camera",
            stream.copy(focal=1.05f) to "focal length",
            stream.copy(zoom=1.1f) to "zoom",
            stream.copy(rotation=180) to "orientation",
            stream.copy(mode=1) to "correction",
            stream.copy(height=600) to "resolution"
        )) {
            val s=GridSeries()
            repeat(3) { s.accept(points(),stream,2f,it*200L) }
            val reset=s.accept(points(.025),next,2f,600)
            assertTrue(reset.reset)
            assertEquals(0,reset.count)
            assertTrue(reset.hint,reset.hint.contains(reason,ignoreCase=true))
        }
    }

    @Test fun focusDriftDuringMoveClearsPriorAnglesEvenWithNoGrid() {
        val s=GridSeries()
        repeat(3) { s.accept(points(),stream,2f,it*200L) }
        assertEquals(1,s.accept(emptyList(),stream,2.5f,600).count)
        val change=s.accept(emptyList(),stream,2.51f,800)
        assertTrue(change.reset)
        assertTrue(change.hint,change.hint.contains("focus",ignoreCase=true))
        repeat(3) { s.accept(points(.025),stream,2f,2000L+it*200) }
        assertEquals(1,s.size)
        assertNull(s.complete())
    }

    @Test fun lostGridOrTimeGapBreaksHold() {
        val s=GridSeries()
        s.accept(points(),stream,1f,0)
        s.accept(emptyList(),stream,1f,200)
        s.accept(points(),stream,1f,400)
        s.accept(points(),stream,1f,2600)
        assertEquals(0,s.accept(points(),stream,1f,2800).count)
    }

    @Test fun badCoordinatesAndFocus() {
        val s=GridSeries()
        repeat(3) { s.accept(List(64){Dot(Double.NaN,1.0)},stream,1f,it*200L) }
        assertEquals(0,s.size)
        repeat(3) { s.accept(points(),stream,1f,1000+it*200L) }
        assertTrue(s.accept(points(.025),stream,2f,3000).reset)
        assertEquals(0,s.size)
    }

    @Test fun symmetricBoardOrderingDoesNotCountAsDifferentViews() {
        val p=points(.025)
        val rotated=List(64){p[(it%8)*8+7-it/8]}
        assertEquals(canonical(p),canonical(rotated))
        assertEquals(canonical(p),canonical(p.reversed()))
    }

    @Test fun paddedLumaAndShortBuffer() {
        val input=java.nio.ByteBuffer.wrap(byteArrayOf(1,8,2,8,8,3,8,4))
        val plane=AnalysisPlane(2,2,0,0,2,2,0)
        assertArrayEquals(byteArrayOf(1,2,3,4),plane.read(input,5,2))
        input.limit(7)
        assertThrows(IllegalArgumentException::class.java){ plane.read(input,5,2) }
    }
}
