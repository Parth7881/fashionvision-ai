package ai.fashionvision.inferenceprobe;

import org.junit.Test;
import static org.junit.Assert.*;

public class OpticsWindowTest {
    private final OpticsWindow w=new OpticsWindow();
    private void result(long ns,Float focus,Integer correction) {
        w.capture(ns,new OpticsWindow.Config(1f,focus,4f,"0,0,100,200",correction,"rear"));
    }
    private void frame(long ns) { w.frame(ns,"960x1280/0"); }
    @Test public void laterCallbackMatchesAndRawStateClears() {
        frame(1);result(1,0f,1);result(2,0f,1);frame(2);frame(3);result(3,0f,1);
        String report=w.finish();
        assertTrue(report.contains("3/3"));
        assertTrue(report.contains("unchanged"));
        result(4,1f,0);frame(4);
        assertEquals("",w.finish());
    }
    @Test public void unmatchedTimestampsCannotPass() {
        for(int i=1;i<=3;i++){frame(i);result(i+1,0f,1);}
        assertTrue(w.finish().contains("incomplete"));
    }
    @Test public void missingCorrectionIsUnknownEvenWithFullCoverage() {
        for(int i=1;i<=3;i++){result(i,1f,null);frame(i);}
        String report=w.finish();
        assertTrue(report.contains("missing correction"));
        assertFalse(report.contains("unchanged"));
    }
    @Test public void transientDriftAndCropBothCount() {
        for(int i=1;i<=3;i++) {
            result(i,i==2?2f:1f,1);
            w.frame(i,i==3?"720x1280/0":"960x1280/0");
        }
        String report=w.finish();
        assertTrue(report.contains("changed focus"));
        assertTrue(report.contains("stream"));
    }
    @Test public void rejectDuplicateInvalidOrTooShort() {
        frame(1);frame(1);result(1,0f,1);
        assertTrue(w.finish().contains("incomplete"));
        var v=new OpticsWindow();
        for(int i=1;i<=3;i++) {
            v.frame(i,"fixed");
            v.capture(i,new OpticsWindow.Config(0f,Float.NaN,4f,null,1,"rear"));
        }
        String report=v.finish();
        assertTrue(report.contains("zoom"));
        assertTrue(report.contains("focus"));
        assertTrue(report.contains("crop"));
    }
}
