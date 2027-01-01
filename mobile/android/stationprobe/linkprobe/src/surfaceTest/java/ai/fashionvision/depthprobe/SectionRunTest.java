package ai.fashionvision.depthprobe;

import ai.fashionvision.inferenceprobe.SurfacePose.Row;
import ai.fashionvision.inferenceprobe.SurfacePose.Sites;
import java.nio.ByteBuffer;
import java.util.Arrays;
import org.junit.Test;
import static org.junit.Assert.*;

public class SectionRunTest {
    private final SensorImage image=new SensorImage(640,480,90);
    private final SectionRun.Lens lens=new SectionRun.Lens(image,510,510,320,240);
    private final SectionRun run=new SectionRun();
    private static final SectionRun.Mount ORIGIN=new SectionRun.Mount(0,0,0,0,0,0,1);
    @org.junit.Before public void track() { assertTrue(run.tracking(true,ORIGIN)); }

    @Test public void trackingLossCancelsBothViews() {
        send(1,1700,255); send(2,1700,255);
        assertTrue(run.side());
        assertFalse(run.tracking(false,null));
        assertTrue(run.stopped()); assertFalse(run.side());
        assertFalse(run.tracking(true,ORIGIN));
        assertThrows(IllegalStateException.class,()->send(3,1700,255));
    }

    @Test public void motionComparedWithOriginalMountAndQuaternionSign() {
        assertTrue(run.tracking(true,new SectionRun.Mount(.012f,0,0,0,0,0,-1)));
        assertFalse(run.tracking(true,new SectionRun.Mount(.024f,0,0,0,0,0,1)));
        assertTrue(run.stopped());
        assertFalse(ORIGIN.stable(new SectionRun.Mount(0,0,0,0,.017452f,0,.999848f)));
        assertFalse(ORIGIN.stable(new SectionRun.Mount(Float.NaN,0,0,0,0,0,1)));
    }
    private static final Sites FRONT=new Sites(new Row(236,210,140),new Row(239,274,98));
    private static final Sites SIDE=new Sites(new Row(242,209,97),new Row(241,275,80));

    @Test public void fourRotationsAndBorrowedStrides() {
        float[][] a={{0,0,640,0,0,480},{0,480,0,0,640,480},
                {640,480,0,480,640,0},{640,0,640,480,0,0}};
        // Independent cv2.rotate on a grid of (x,y) pairs, read at [30,20].
        int[][] expected={{20,30},{30,459},{619,449},{609,20}};
        ByteBuffer y=ByteBuffer.allocate(644*480+1);
        y.position(1);
        byte[] uv=new byte[644*240+2];
        Arrays.fill(uv,(byte)128);
        ByteBuffer cb=ByteBuffer.wrap(uv),cr=ByteBuffer.wrap(uv);
        cr.position(1);
        for(int i=0;i<4;i++) {
            SensorImage img=SensorImage.from(640,480,a[i]);
            assertEquals(i*90,img.clockwise());
            int x=expected[i][0],r=expected[i][1];
            assertEquals(x,img.rawX(20,30),0);
            assertEquals(r,img.rawY(20,30),0);
            y.put(1+r*644+x,(byte)81);
            uv[(r/2)*644+(x/2)*2]=90;
            uv[(r/2)*644+(x/2)*2+1]=(byte)240;
            byte[] rgb=img.convert(new SensorImage.Plane(y,644,1),
                    new SensorImage.Plane(cb,644,2),new SensorImage.Plane(cr,644,2));
            int k=(30*img.width()+20)*3;
            // cv2.COLOR_YUV2RGB_NV12 gives 254. Integer BT.601 rounds within one code.
            assertEquals(254,rgb[k]&255,1);
            assertEquals(0,rgb[k+1]&255);
            assertEquals(0,rgb[k+2]&255);
            assertEquals(1,y.position());
        }
    }

    @Test public void mirrorShearAndTruncation() {
        assertThrows(IllegalArgumentException.class,()->SensorImage.from(640,480,new float[]{0,0,0,480,640,0}));
        assertThrows(IllegalArgumentException.class,()->SensorImage.from(640,480,new float[]{0,0,640,12,0,480}));
        var p=new SensorImage.Plane(ByteBuffer.allocate(640*480-1),640,1);
        assertThrows(IllegalArgumentException.class,()->image.convert(p,p,p));
    }

    private final SectionSurface filter=new SectionSurface();
    private void send(long t,int range,int confidence) {
        Sites sites=run.side()?SIDE:FRONT;
        run.begin(lens,t,t+10,t+10);
        ByteBuffer z=ByteBuffer.allocate(160*120*2).order(java.nio.ByteOrder.LITTLE_ENDIAN);
        byte[] c=new byte[160*120];
        Arrays.fill(c,(byte)confidence);
        for(int i=0;i<c.length;i++) z.putShort(2*i,(short)range);
        SectionSurface.Reading pair=filter.take(t,t,t,new DepthPatch.Plane(z,160,120,320,2,2),
                new DepthPatch.Plane(ByteBuffer.wrap(c),160,120,160,1,1),
                new float[]{.33f,.5f,.43f,.5f});
        run.accept(sites,pair);
    }

    @Test public void generatedDepthSequenceStopAndClear() {
        send(1,1800,255); send(2,1803,255);
        assertTrue(run.side()); assertFalse(run.done());
        send(3,1720,255); send(4,1721,255);
        assertTrue(run.done());
        assertTrue(run.status().contains("accuracy unverified"));
        assertFalse(run.status().contains("1721"));
        run.close();
        assertFalse(run.side()); assertFalse(run.done());
        assertThrows(IllegalStateException.class,()->send(5,1700,255));
    }

    @Test public void missingDepthJumpAndWrongTimeCannotCompletePair() {
        send(1,1800,255); send(2,1800,0); send(3,1800,255); send(4,1810,255);
        assertFalse(run.side());
        run.begin(lens,5,15,15);
        run.accept(FRONT,new SectionSurface.Reading(4,1810,1810));
        send(6,1810,255); assertFalse(run.side());
        send(7,1810,255); assertTrue(run.side());
        assertThrows(IllegalStateException.class,()->send(26_000_000_007L,1800,255));
        assertFalse(run.side());
    }

    @Test public void cameraClockAndFocalDriftTerminate() {
        send(1,1800,255);
        assertThrows(IllegalStateException.class,()->run.begin(lens,2,12,11));
        assertThrows(IllegalStateException.class,()->run.begin(lens,3,13,13));
        SectionRun b=new SectionRun();
        assertFalse(b.tracking(false,null)); assertTrue(b.tracking(true,ORIGIN));
        b.begin(lens,100,100,100);
        b.miss("no pose");
        var other=new SectionRun.Lens(image,515,515,320,240);
        assertThrows(IllegalStateException.class,()->b.begin(other,101,101,101));
        assertThrows(IllegalArgumentException.class,()->new SectionRun.Lens(image,Float.NaN,510,320,240));
    }

    @Test public void controlReportsNoEstimateOrWorstAbsoluteDeviation() {
        var c=new SectionRun.Control();
        c.put(1,null); c.put(2,new SectionSurface.Reading(1,2040,2040));
        assertTrue(c.summary().contains("no error estimate"));
        c.put(3,new SectionSurface.Reading(3,2021,2050));
        c.put(4,new SectionSurface.Reading(4,2040,2040));
        assertTrue(c.summary().contains("2/10"));
        assertTrue(c.summary().contains("19 mm"));
        assertThrows(IllegalStateException.class,()->c.put(4,null));
    }

    @Test public void missedDepthReasonsStaySeparateAndClear() {
        for(var state:ArCoreSections.Outcome.values()) run.rejection(state);
        run.rejection(ArCoreSections.Outcome.CLOCK);
        assertTrue(run.status().contains("absent 1 · time 2 · crop 1 · filter 1"));
        run.close();
        assertEquals("",run.evidence());
    }
}
