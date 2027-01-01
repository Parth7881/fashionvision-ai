package ai.fashionvision.inferenceprobe;

import org.junit.Test;
import static org.junit.Assert.*;

public class BoardPairTest {
    private static Torso.Profile frame(boolean side, double width) {
        return new Torso.Profile(0,side,false,200,400,264,
                new double[]{width-8,width-6,width-4,width,width,width,width-4,width-6,width-8});
    }
    @Test public void requiresTwoConsistentViewsAndConsumesBoth() {
        BoardPair pair = new BoardPair();
        assertNull(pair.add(frame(false,152),100));
        assertNull(pair.add(frame(false,152),700));
        assertTrue(pair.needsSide());
        assertNull(pair.add(frame(true,104),1300));
        Torso.Result result = pair.add(frame(true,104),1900);
        assertEquals(152,result.width(),0);
        assertEquals(104,result.depth(),0);
        assertThrows(Torso.Refusal.class, () -> pair.add(frame(true,104),2500));
    }
    @Test public void sideCannotStartAndUnstableOrDroppedSamplesCannotAccumulate() {
        BoardPair pair = new BoardPair();
        assertNull(pair.add(frame(true,104),1));
        pair.add(frame(false,152),700);
        pair.add(frame(false,166),1300);
        assertFalse(pair.needsSide());
        pair.miss();
        pair.add(frame(false,166),1900);
        assertFalse(pair.needsSide());
        pair.add(frame(false,166),4500);
        assertFalse(pair.needsSide());
    }
    @Test public void cancelledAndStaleReadingsLoseTheirData() {
        for (boolean cancel : new boolean[]{false,true}) {
            BoardPair pair = new BoardPair();
            pair.add(frame(false,152),1);
            Torso.Profile f = frame(false,152);
            pair.add(f,600);
            if(cancel) pair.close();
            Torso.Profile late = frame(true,104);
            assertThrows(Torso.Refusal.class,() -> pair.add(late,22000));
            assertEquals(0,f.spans()[4],0);
            assertEquals(0,late.spans()[4],0);
        }
    }
    @Test public void repeatedOrReversedTimeInvalidatesThePair() {
        BoardPair pair = new BoardPair();
        pair.add(frame(false,152),100);
        assertThrows(Torso.Refusal.class,() -> pair.add(frame(false,152),100));
        assertThrows(Torso.Refusal.class,() -> pair.add(frame(false,152),200));
    }
}
