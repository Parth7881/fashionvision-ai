package ai.fashionvision.inferenceprobe;

import org.junit.Test;
import java.util.Arrays;
import static org.junit.Assert.*;

/** Generated silhouettes, explicit synthetic network outputs, no human images. */
public final class SurfacePoseTest {
    private static final int W=480,H=640;
    private final byte[] rgb=new byte[W*H*3];
    private final float[] mask=new float[W*H];
    private final double[][] xy=new double[33][2], confidence=new double[33][2];
    private final PosePipeline.Observation p=new PosePipeline.Observation(xy,confidence,mask);

    private void mark(int i,int x,int y) {
        xy[i]=new double[]{x,y};
        confidence[i]=new double[]{.98,.98};
    }
    private void render(boolean side,boolean flat) {
        mark(0,side?276:240,92);
        for(int k=0;k<2;k++) {
            int s=k==0?1:-1;
            mark(11+k,240+s*(side?6:57),150);
            mark(13+k,240+s*105,142);
            mark(15+k,240+s*105,45);
            mark(23+k,240+s*(side?4:34),330);
            mark(25+k,240+s*20,455);
            mark(27+k,240+s*20,580);
        }
        for(int y=40;y<=603;y++) {
            int half=flat?55:y<240?72-Math.abs(y-211)/2:47+Math.abs(y-275)/2;
            half=Math.max(20,Math.min(72,half))-(side?10:0);
            int l=y*W+240-half,r=y*W+240+half;
            Arrays.fill(mask,l,r,1);
            Arrays.fill(rgb,l*3,r*3,(byte)225);
        }
    }

    @Test public void knownBandsAndPoseDirection() {
        for(boolean side:new boolean[]{false,true}) {
            Arrays.fill(mask,0); Arrays.fill(rgb,(byte)0);
            render(side,false);
            var result=SurfacePose.select(rgb,p,W,H,side);
            assertEquals(239.5,result.upper().x(),.01);
            assertEquals(211,result.upper().y(),3);
            assertEquals(275,result.waist().y(),3);
            assertEquals(side?124:144,result.upper().span(),3);
            assertEquals(side?74:94,result.waist().span(),3);
            assertThrows(FieldTrial.Retry.class,()->SurfacePose.select(rgb,p,W,H,!side));
        }
    }

    @Test public void flatProfileRefuses() {
        render(false,true);
        assertThrows(FieldTrial.Retry.class,()->SurfacePose.select(rgb,p,W,H,false));
    }

    @Test public void extraObjectOrLowContrastRefuses() {
        render(false,false);
        mask[186*W+80]=1;
        assertThrows(FieldTrial.Retry.class,()->SurfacePose.select(rgb,p,W,H,false));
        mask[186*W+80]=0;
        Arrays.fill(rgb,(byte)0);
        assertThrows(FieldTrial.Retry.class,()->SurfacePose.select(rgb,p,W,H,false));
    }
}
