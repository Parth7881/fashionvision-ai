package ai.fashionvision.gridprobe

import org.junit.Assert.*
import org.junit.Test

class GridReportTest {
    private val ratios = List(5) { 8.0/9 }
    private val clean = List(5) { GridScore(0.2) }

    @Test fun oneDisplacedRowAtEveryPromptBlocksScaleAndNamesOnlyThatSlot() {
        for ((slot,name) in listOf("Centre","Left","Right","Up","Down").withIndex()) {
            val raw = clean.toMutableList()
            raw[slot] = GridScore(100.0*0.4/7)
            val text = Summary(0,1,4,0,raw[slot].worst,raw).report(ratios)
            assertTrue(text.contains("$name 5.71%*"))
            assertEquals(1,text.count { it == '*' })
            assertFalse(text.contains("Gap / width"))
            assertTrue(text.contains("Refused 4"))
        }
    }

    @Test fun noRoundingIntoBandAndNoRawOnlyRelease() {
        val raw = listOf(GridScore(1.0),GridScore(1.0001),null,GridScore(0.3),GridScore(0.2))
        val text = Summary(0,0,5,0,0.0,raw).report(ratios)
        assertTrue(text.contains("Centre 1.00% "))
        assertTrue(text.contains("Left 1.00%*"))
        assertTrue(text.contains("Right n/a"))
        assertFalse(text.contains("Gap / width"))
        assertFalse(Summary(0,0,5,0,0.0,clean).report(ratios).contains("Gap / width"))
    }

    @Test fun onlyCompleteUncorrectedResultsReleaseRatios() {
        val ok=Summary(5,0,0,0,0.2,clean)
        assertTrue(ok.report(ratios).contains("Gap / width 0.88889"))
        assertFalse(ok.copy(corrected=1).report(ratios).contains("Gap / width"))
        for (bad in listOf(null,Double.NaN,Double.POSITIVE_INFINITY,0.0))
            assertFalse(ok.report(ratios.dropLast(1)+bad).contains("Gap / width"))
        assertFalse(ok.report(ratios.drop(1)).contains("Gap / width"))
    }
}
