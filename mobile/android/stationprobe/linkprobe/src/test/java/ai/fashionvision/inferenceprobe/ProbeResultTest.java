package ai.fashionvision.inferenceprobe;

import org.junit.Test;
import static org.junit.Assert.*;
import static ai.fashionvision.inferenceprobe.ProbeActivity.Mode.*;

public class ProbeResultTest {
    @Test public void lensChoiceIsExplicitAndIndependentOfPose() {
        assertTrue(REAR.outline());
        assertTrue(OUTLINE.outline());
        assertFalse(REAR.frontLens());
        assertTrue(OUTLINE.frontLens());
        for (var mode : new ProbeActivity.Mode[]{WALL,BOARD,OBJECT,BODY}) {
            assertFalse(mode.outline());
            assertFalse(mode.frontLens());
        }
        assertEquals("Both views detected",REAR.title("Check ended","Result"));
        assertEquals("No complete pair",REAR.title("Camera off","Timeout"));
        assertEquals("Check cleared",REAR.title("Camera off","Stop"));
        assertEquals("Check cleared",OUTLINE.title("Camera off","Pause"));
    }
    @Test public void objectOutcomeIsExplicit() {
        assertEquals("Object length (mm)", OBJECT.title("Check ended", "Result"));
        assertEquals("Object · no reading", OBJECT.title("Camera off", "Timeout"));
        assertEquals("Object · no reading", OBJECT.title("Stopped", "End"));
        assertEquals("Object · no reading", OBJECT.title("Camera off", "Pause"));
        assertEquals("Object · no reading", OBJECT.title("Camera off", "Stop"));
    }

    @Test public void otherChecksCannotLookLikeObjectLengths() {
        assertEquals("Both views detected",OUTLINE.title("Check ended","Result"));
        assertEquals("No complete pair",OUTLINE.title("Camera off","Timeout"));
        assertEquals("Board · no pair", BOARD.title("Camera off", "Timeout"));
        assertEquals("Board · pixel check", BOARD.title("Camera off", "End"));
        assertEquals("Wall · check ended", WALL.title("Camera off", "Timeout"));
        assertEquals("Stopped", WALL.title("Stopped", "End"));
        assertEquals("Estimate only", BODY.title("Check ended", "Result"));
        assertEquals("No measurement", BODY.title("Camera off", "Timeout"));
        for (ProbeActivity.Mode mode : ProbeActivity.Mode.values()) {
            assertEquals("Idle", mode.title("Idle", "End"));
            assertFalse(mode.title("Camera off", "Stop").contains("mm"));
        }
    }
}
