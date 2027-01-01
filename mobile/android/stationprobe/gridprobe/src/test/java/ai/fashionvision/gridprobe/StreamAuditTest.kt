package ai.fashionvision.gridprobe

import org.junit.Assert.*
import org.junit.Test

class StreamAuditTest {
    private val full = Delivery(1920,1440,0,0,1920,1440,90)
    private val lens = Lens("private-id",listOf(0,0,4000,3000),1f,4f,null)

    private fun series(change: (StreamAudit,Int,Long) -> Unit): StreamAudit {
        val audit = StreamAudit()
        for (i in 1..70) change(audit,i,i*100_000_000L)
        return audit
    }

    @Test fun lateMetadataAndUnrelatedResultsDoNotShiftPairs() {
        val audit = series { a,_,s ->
            a.frame(s,full)
            a.result(s+5,lens.copy(focal=8f))
            a.result(s,lens)
        }
        val report=audit.finish()
        assertNull(report.issue)
        assertEquals(70,report.matched)
        assertEquals(10.0,report.rate,0.0001)
        assertEquals(100L,report.maxGapMs)
        assertTrue(report.text().contains("1440"))
        assertTrue(report.text().contains("unknown"))
        assertFalse(report.text().contains(lens.camera))
    }

    @Test fun fallbackClippingAndRotationCannotPass() {
        for (bad in listOf(full.copy(width=640,height=480,right=640,bottom=480),
                full.copy(left=1),full.copy(bottom=1439),full.copy(rotation=0),
                full.copy(rotation=270))) {
            val audit=series { a,i,s ->
                a.result(s,lens)
                a.frame(s,if(i==35) bad else full)
            }
            assertNotNull(audit.finish().issue)
        }
        assertNull(series { a,_,s -> a.result(s,lens); a.frame(s,full.copy(rotation=270)) }.finish().issue)
    }

    @Test fun lensChangesAndInvalidNumbersAreVisible() {
        for (bad in listOf(lens.copy(camera="other"),lens.copy(focal=5f),
                lens.copy(zoom=1.1f),lens.copy(mode=0),lens.copy(zoom=Float.NaN),
                lens.copy(crop=listOf(1,1,2,2)))) {
            assertNotNull(series { a,i,s ->
                a.result(s,if (i==22) bad else lens)
                a.frame(s,full)
            }.finish().issue)
        }
    }

    @Test fun missingAndDuplicateEvidenceCannotBeACompleteRun() {
        assertNotNull(StreamAudit().finish().issue)
        assertNotNull(series { a,_,s -> a.frame(s,full) }.finish().issue)
        val missing=series { a,i,s -> a.frame(s,full); if(i!=42) a.result(s,lens) }.finish()
        assertEquals(69,missing.matched)
        assertNotNull(missing.issue)
        assertNotNull(series { a,i,s ->
            a.frame(s,full); a.result(s,lens); if(i==20) a.frame(s,full)
        }.finish().issue)
        assertNotNull(series { a,i,s ->
            a.frame(s,full); a.result(s,lens); if(i==20) a.result(s,lens)
        }.finish().issue)
    }

    @Test fun shortOrInterruptedStreamIsIncomplete() {
        assertNotNull(series { a,i,s ->
            if(i<5 || i>60) { a.frame(s,full); a.result(s,lens) }
        }.finish().issue)
        assertNotNull(series { a,i,s ->
            if(i<10) { a.frame(s,full); a.result(s,lens) }
        }.finish().issue)
    }

    @Test fun cancellationDiscardsMetadataAndIgnoresLateCallbacks() {
        val audit=series { a,_,s -> a.frame(s,full); a.result(s,lens) }
        audit.cancel()
        audit.frame(99,full)
        audit.result(99,lens)
        assertEquals(0,audit.finish().frames)
        assertNotNull(audit.finish().issue)
    }

    @Test fun healthyHistoryCannotHideATerminalStallOrOverflow() {
        val stalled=series { a,_,s -> a.frame(s,full); a.result(s,lens) }
        assertNotNull(stalled.finish(stalled=true).issue)
        val overflow=series { a,_,s -> a.frame(s,full); a.result(s,lens) }
        repeat(1100) { overflow.result(it.toLong(),lens) }
        assertNotNull(overflow.finish().issue)
    }

    @Test fun reportsTheActualFallbackSizeAndNeverReturnsASecondSuccess() {
        val wrong=series { a,_,s ->
            a.frame(s,Delivery(640,480,0,0,640,480,90))
            a.result(s,lens)
        }.finish()
        assertNotNull(wrong.issue)
        assertTrue(wrong.text().contains("640"))
        val good=series { a,_,s -> a.frame(s,full); a.result(s,lens) }
        assertNull(good.finish().issue)
        assertNotNull(good.finish().issue)
    }
}
