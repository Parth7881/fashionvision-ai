package ai.fashionvision.gridprobe

import org.junit.Assert.*
import org.junit.Test

class StationWindowTest {
    @Test fun distinguishPartialBoardFromInvalidSquares() {
        assertTrue(stationIssue(tags-12)!!.contains("top"))
        assertTrue(stationIssue(tags-10)!!.contains("bottom"))
        assertTrue(stationIssue(tags-10-11-12)!!.contains("left"))
        assertTrue(stationIssue(tags-21-22)!!.contains("right"))
        assertTrue(stationIssue(emptyMap())!!.contains("0/7"))
        assertTrue(stationIssue(tags-10-12)!!.contains("5/7"))
        for (reason in MarkerFault.entries) {
            val report = audit { r,i,s ->
                r.result(s,lens)
                r.markers(s,tags,20,if (i==70) reason else null)
            }.finish().station!!
            assertEquals(reason.hint,report.reason)
            assertEquals(69,report.complete)
            assertEquals(69,report.detected)
            assertNull(report.points)
        }
    }

    @Test fun separateMotionFromVisibilityAndDiscardStaleHint() {
        val window = StationWindow()
        for (i in 1..9) {
            window.sample(i*60_000_000L,tags.mapValues { Dot(it.value.x+i*3,it.value.y) },22)
        }
        val moving = window.report(null)
        assertEquals(9,moving.detected)
        assertEquals(9,moving.complete)
        assertTrue(moving.reason!!.contains("support"))
        assertNull(moving.points)
        window.sample(640_000_000L,tags-11,18)
        assertTrue(window.report(null).reason!!.contains("middle"))
        assertEquals(9,window.report(null).detected)
    }
    private val frame = Delivery(1920,1440,0,0,1920,1440,90)
    private val lens = Lens("id",listOf(0,0,4000,3000),1f,4f,null)
    private val tags = mapOf(10 to Dot(100.0,1200.0),11 to Dot(100.0,900.0),
        12 to Dot(100.0,600.0),20 to Dot(400.0,700.0),21 to Dot(500.0,700.0),
        22 to Dot(500.0,1100.0),23 to Dot(400.0,1100.0))

    private fun audit(change:(StreamAudit,Int,Long)->Unit):StreamAudit {
        val run = StreamAudit(true)
        for (i in 1..70) {
            val s = i*100_000_000L
            run.frame(s,frame)
            change(run,i,s)
            run.result(s+1,lens)
        }
        return run
    }

    @Test fun exactPairingAndIndependentRatio() {
        val report = audit { r,_,s -> r.markers(s,tags,47); r.result(s,lens) }.finish()
        assertNull(report.issue)
        assertEquals(tags,report.station?.points)
        assertEquals(70,report.station?.complete)
        assertEquals(69,report.unpairedResults)
        assertTrue(report.text().contains("0.66667"))
        assertFalse(report.text().contains(" cm"))
    }

    @Test fun wrongStampOrMissingMetadataSuppressesCoordinates() {
        for (mode in 0..1) {
            val report = audit { r,i,s ->
                if (i != 12 || mode != 0) r.result(s,lens)
                r.markers(if (mode==1 && i==5) s-1 else s,tags,10)
            }.finish()
            assertNotNull(report.issue)
            assertNull(report.station?.points)
        }
    }

    @Test fun noEarlierSuccessWhenEndDisappears() {
        val report = audit { r,i,s ->
            r.result(s,lens)
            r.markers(s,if (i==70) tags-23 else tags,24)
        }.finish()
        assertNull(report.station?.points)
        assertEquals(69,report.station?.complete)
        assertFalse(report.text().contains("Ratio"))
    }

    @Test fun badOrderPerspectiveDriftAndNonfiniteAreRefused() {
        for (bad in listOf(tags+(12 to tags.getValue(10)),tags+(21 to Dot(510.0,700.0)),
            tags+(20 to Dot(Double.NaN,700.0)),tags+(11 to Dot(100.0,916.0)),
            tags+(11 to Dot(116.0,900.0)),tags+(22 to Dot(500.0,2000.0)))) {
            assertNotNull(stationIssue(bad))
        }
        val report = audit { r,i,s ->
            r.result(s,lens)
            r.markers(s,tags.mapValues { Dot(it.value.x+i*4,it.value.y) },14)
        }.finish()
        assertNull(report.station?.points)
    }

    @Test fun duplicateCancellationAndStallDiscardEvidence() {
        for (mode in 0..2) {
            val run = audit { r,i,s ->
                r.result(s,lens)
                r.markers(s,tags,17)
                if (i==25 && mode==0) r.markers(s,tags,17)
            }
            if (mode==1) run.cancel()
            assertNull(run.finish(stalled=mode==2).station?.points)
        }
    }

    @Test fun levelSpacingAndBentReferenceHaveDifferentGuidance() {
        assertNull(stationIssue(tags+(12 to Dot(110.0,600.0))))
        assertTrue(stationIssue(tags+(12 to Dot(111.0,600.0)))!!.contains("clockwise"))
        assertTrue(stationIssue(tags+(12 to Dot(89.0,600.0)))!!.contains("counterclockwise"))
        assertTrue(stationIssue(tags+(11 to Dot(100.0,910.0)))!!.contains("Top gap"))
        assertTrue(stationIssue(tags+(11 to Dot(100.0,890.0)))!!.contains("Bottom gap"))
        assertTrue(stationIssue(tags+(11 to Dot(119.0,900.0)))!!.contains("middle"))
        assertTrue(stationIssue(tags+(10 to tags.getValue(12))+(12 to tags.getValue(10)))!!.contains("upright"))
    }

    @Test fun slowDriftDoesNotResetAnAlreadyStableFinalWindow() {
        // The very last sample crosses the initial 6 px radius.
        val report = audit { r,i,s ->
            r.result(s,lens)
            val dx = if (i<=65) 0.0 else (i-65)*1.25
            r.markers(s,tags.mapValues { Dot(it.value.x+dx,it.value.y) },22)
        }.finish()
        assertEquals(106.25,report.station!!.points!!.getValue(10).x,0.00001)
    }

    @Test fun excursionsOnOppositeSidesAndShortHistoryFail() {
        for (mode in 0..1) {
            val window = StationWindow()
            for (i in 1..5) {
                val dx = if(mode==0) listOf(0,4,0,-4,0)[i-1] else 0
                window.sample(i*(if(mode==0) 100_000_000L else 20_000_000L),
                    tags.mapValues { Dot(it.value.x+dx,it.value.y) },15)
            }
            assertNull(window.report(null).points)
        }
    }

    @Test fun missingLastDetectionCannotPassOrReturnLate() {
        val run = audit { r,i,s ->
            r.result(s,lens)
            if (i<70) r.markers(s,tags,50)
        }
        assertNull(run.finish().station?.points)
        run.markers(7_000_000_000L,tags,50)
        assertNull(run.finish().station?.points)
    }

    @Test fun identicalTimingAndAlignmentCanGiveDifferentMotionOutcomes() {
        // Generated intervals matching the rounded live summary, not a recording.
        // Reference span 600 px. Translate the entire board without changing either ratio.
        for (dx in listOf(0.0,6.0,6.01)) {
            val run = StreamAudit(true)
            var stamp = 1L
            for (i in 0 until 162) {
                if (i>0) stamp += if (i==161) 133_333_333L else 42_540_000L
                run.result(stamp,lens)
                run.frame(stamp,frame)
                val view = if (i<161) tags else tags.mapValues { Dot(it.value.x+dx,it.value.y) }
                run.markers(stamp,view,20)
            }
            val report = run.finish()
            assertNull(report.issue)
            assertEquals(133L,report.maxGapMs)
            assertEquals(23.2,report.rate,0.05)
            val observed = checkNotNull(report.station)
            assertEquals(162,observed.complete)
            assertEquals(dx<=6.0,observed.points!=null)
            if (dx>6.0) assertEquals("null",observed.centresJson())
        }
    }
}
