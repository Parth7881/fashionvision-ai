package ai.fashionvision.depthprobe;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** JVM-only signal generator. Outputs fictional numbers only. Never packaged with the app. */
public final class SectionReplay {
    private static SectionSurface.Reading sample(SectionSurface filter, long ns, int top, int bottom) {
        ByteBuffer z=ByteBuffer.allocate(32*16*2).order(ByteOrder.LITTLE_ENDIAN);
        ByteBuffer score=ByteBuffer.allocate(32*16);
        for(int y=0;y<16;y++) for(int x=0;x<32;x++){
            z.putShort((short)((x<16?top:bottom)+(y-8)%3));
            score.put((byte)225);
        }
        z.flip();
        score.flip();
        return filter.take(ns,ns,ns,
                new DepthPatch.Plane(z,32,16,64,2,2),
                new DepthPatch.Plane(score,32,16,32,1,1),
                new float[]{.25f,.5f,.75f,.5f});
    }

    public static void main(String[] args) {
        int[][] centres={{1813,1825},{1814,1826},{1827,1816},{1826,1815}};
        try(SectionSurface a=new SectionSurface(); SectionSurface b=new SectionSurface()) {
            SectionSurface.Reading first=null;
            for(int i=0;i<4;i++){
                int x=centres[i][0],y=centres[i][1];
                int w=i<2?360:260, d=i<2?260:360;
                int u=i<2?300:216, v=i<2?216:300;
                long ns=(i+1)*100000000L;
                var near=sample(a,ns,x-d/2,y-v/2);
                var reverse=sample(b,ns,3400-x-d/2,3400-y-v/2);
                if (i==0) first=near;
                System.out.println(ns+" "+near.chestMm()+" "+near.waistMm()+" "
                        +reverse.chestMm()+" "+reverse.waistMm()+" "
                        +Math.round(w*20400.0/x)+" "+Math.round(u*20400.0/y));
                if (i==2) {
                    var f=new SingleLensStudy.View(first,239,197);
                    var s=new SingleLensStudy.View(near,172,143);
                    System.err.println("Nominal "+SingleLensStudy.estimate(f,s,1200,0.5,1,2));
                    System.err.println("Wide uncertainty "+SingleLensStudy.estimate(f,s,1200,0.5,1,40));
                    var biased=new SingleLensStudy.View(new SectionSurface.Reading(first.sensorNs(),
                            first.chestMm()+50,first.waistMm()+50),239,197);
                    System.err.println("Undeclared bias "+SingleLensStudy.estimate(biased,s,1200,0.5,1,2));
                }
            }
        }
    }
    private SectionReplay() {}
}
