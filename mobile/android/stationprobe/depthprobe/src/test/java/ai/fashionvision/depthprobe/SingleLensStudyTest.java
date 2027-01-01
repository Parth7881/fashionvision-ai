package ai.fashionvision.depthprobe;

import static org.junit.Assert.*;
import org.junit.Test;

public class SingleLensStudyTest {
    // Independent renderer, 36,000 projected boundary points. No inverse equation here.
    private static double pixels(int w, int d, int centre) {
        double min=Double.POSITIVE_INFINITY, max=Double.NEGATIVE_INFINITY;
        for (int i=0; i<36000; i++) {
            double t=i*Math.PI/18000;
            double x=1200*(w*0.5*Math.cos(t))/(centre+0.5*d*Math.sin(t));
            min=Math.min(min,x);
            max=Math.max(max,x);
        }
        return Math.round(max-min);
    }
    private final SingleLensStudy.View front = new SingleLensStudy.View(
            new SectionSurface.Reading(10,1683,1718),pixels(360,260,1813),pixels(300,216,1826));
    private final SingleLensStudy.View side = new SingleLensStudy.View(
            new SectionSurface.Reading(20,1647,1666),pixels(260,360,1827),pixels(216,300,1816));

    @Test public void differentCentrePerPoseAndSite() {
        var result=SingleLensStudy.estimate(front,side,1200,0.5,1,2);
        assertNotNull(result);
        assertTrue(result.chest().widthLow()<=360 && result.chest().widthHigh()>=360);
        assertTrue(result.chest().depthLow()<=260 && result.chest().depthHigh()>=260);
        assertTrue(result.waist().widthLow()<=300 && result.waist().widthHigh()>=300);
        assertTrue(result.waist().depthLow()<=216 && result.waist().depthHigh()>=216);
    }
    @Test public void refusesUnboundedOrMissingRange() {
        assertNull(SingleLensStudy.estimate(front,side,1200,0.5,1,40));
        assertNull(SingleLensStudy.estimate(front,side,1200,0.5,1,0));
        assertNull(SingleLensStudy.estimate(front,side,Double.NaN,0.5,1,2));
        assertNull(SingleLensStudy.estimate(front,front,1200,0.5,1,2));
        assertNull(SingleLensStudy.estimate(front,null,1200,0.5,1,2));
    }
    @Test public void systematicRangeBiasCanSurviveInternalChecks() {
        var wrong=new SingleLensStudy.View(new SectionSurface.Reading(10,1733,1768),
                front.chestPx(),front.waistPx());
        var result=SingleLensStudy.estimate(wrong,side,1200,0.5,1,2);
        assertNotNull(result);
        assertTrue(result.chest().widthLow()>360);
    }
    @Test public void rigidSectionSweep() {
        int count=0;
        for(int w:new int[]{300,340,380,420}) for(int d:new int[]{220,260,300})
            for(int z:new int[]{1700,1800,1900}) for(int turn:new int[]{-50,0,50}) {
                int top=z-d/2, sideZ=z+turn-w/2;
                double x=pixels(w,d,z), y=pixels(d,w,z+turn);
                var a=new SingleLensStudy.View(new SectionSurface.Reading(10,top,top),x,x);
                var b=new SingleLensStudy.View(new SectionSurface.Reading(20,sideZ,sideZ),y,y);
                var result=SingleLensStudy.estimate(a,b,1200,0.5,1,2);
                assertNotNull(result);
                var r=result.chest();
                assertTrue(r.widthLow()<=w && r.widthHigh()>=w);
                assertTrue(r.depthLow()<=d && r.depthHigh()>=d);
                count++;
            }
        assertEquals(108,count);
    }
}
