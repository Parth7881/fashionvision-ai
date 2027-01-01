package ai.fashionvision.inferenceprobe;

import org.junit.Test;
import static org.junit.Assert.*;

public class StationScaleTest {
    @Test public void samePixelsCanHaveDifferentPhysicalWidths() {
        var atWall=StationScale.parse("2000,2000,1,1,1000");
        var ahead=StationScale.parse("2000,1900,1,1,1000");
        assertEquals(400,atWall.convert(400),1e-9);
        assertEquals(380,ahead.convert(400),1e-9);
    }

    @Test public void independentForwardProjectionAtThreeRangesAndTwoPlanes() {
        for(int z:new int[]{1750,1900,2050}) for(int gap:new int[]{-50,150}) {
            double px=1450.0*320/(z-gap);
            double referencePixels=1450.0*1000/z;
            var s=StationScale.parse(z+","+(z-gap)+",2,3,1000");
            assertEquals(320,s.convert(px*1000/referencePixels),1e-8);
            for(int dz:new int[]{-2,2}) for(int db:new int[]{-3,3})
                for(double scale:new double[]{.999,1.001}) {
                    double trueSize=320.0*z/(z-gap)*(z-gap+db)/(z+dz)*scale;
                    assertTrue(Math.abs(trueSize-320)<=s.error(320)+1e-9);
                }
        }
    }

    @Test public void unknownOrImplausibleSurveyCannotIssueLiveNumbers() {
        for(String v:new String[]{"","2000,1900","2000,1900,0,1,100","2000,1900,1,-1,500",
                "2000,1900,1,1,0","20,19,1,1,10","2000,1000,1,1,500","2000,1900,10,20,1000"})
            assertThrows(FieldTrial.Retry.class,()->StationScale.parse(v));
    }

    @Test public void excessiveGirthErrorRefusesEvenWhenRelativeCheckPasses() {
        var s=StationScale.parse("2000,2000,5,6,2000");
        assertTrue(s.error(1500)>10);
        assertThrows(FieldTrial.Retry.class,()->s.requireBudget(1500));
        s.requireBudget(900);
    }
}
