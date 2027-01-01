package ai.fashionvision.inferenceprobe;

import android.content.res.AssetManager;
import java.util.Arrays;
import static ai.fashionvision.inferenceprobe.FieldTrial.need;

/** Only unscaled observations cross into the AR worker. No marker or station is implied. */
public final class SurfacePose implements AutoCloseable {
    public record Row(float x, int y, double span) {}
    public record Sites(Row upper, Row waist) {}
    public record Result(Sites sites, String hint) {}
    private final EmptySession models;

    public SurfacePose(AssetManager assets) throws Exception {
        models=EmptySession.open(assets,false,false,true);
    }

    public Result locate(byte[] rgb, int w, int h, boolean side) {
        PosePipeline.Observation p=null;
        try {
            p=models.field().observePixels(rgb,w,h);
            return new Result(select(rgb,p,w,h,side),"");
        } catch(FieldTrial.Retry retry) {
            return new Result(null,retry.getMessage());
        } catch(IllegalStateException failure) {
            if (failure.getMessage()!=null && failure.getMessage().startsWith("weak landmark presence:"))
                return new Result(null,"Show full body");
            throw failure;
        } finally {
            if (p!=null) {
                if(p.mask!=null) Arrays.fill(p.mask,0);
                for(double[] row:p.xy) Arrays.fill(row,0);
                for(double[] row:p.confidence) Arrays.fill(row,0);
            }
        }
    }

    static Sites select(byte[] rgb,PosePipeline.Observation p,int w,int h,boolean side) {
        need(w>=300 && h>w && h<=4096 && rgb.length==3*w*h,"Use portrait framing");
        BodySection.Axis a=BodySection.axis(p,w,h,side,false);
        return new Sites(band(rgb,p.mask,w,a,false),band(rgb,p.mask,w,a,true));
    }

    // Same pose bands as BodySection. Thresholds here are in image pixels only.
    private static Row band(byte[] rgb,float[] mask,int w,BodySection.Axis a,boolean waist) {
        double len=a.hy()-a.sy();
        int start=(int)Math.ceil(a.sy()+len*(waist?.54:.20));
        int end=(int)Math.floor(a.sy()+len*(waist?.85:.48));
        need(end-start>=12,"Move closer");
        Row[] rows=new Row[13];
        double sign=waist?-1:1, best=Double.NEGATIVE_INFINITY;
        for(int i=0;i<rows.length;i++) {
            int y=start+(int)Math.round((end-start)*i/12.0);
            int x=(int)Math.round(a.sx()+(a.hx()-a.sx())*(y-a.sy())/len);
            double[] widths=new double[5];
            float centre=0;
            for(int j=0;j<5;j++) {
                int offset=(y+j-2)*w;
                need(x>0 && x<w-1 && offset>=0 && offset+w<=mask.length
                        && mask[offset+x]>.65f,"Centre silhouette missing");
                int l=x,r=x;
                while(l>0 && mask[offset+l-1]>.5f) l--;
                while(r<w-1 && mask[offset+r+1]>.5f) r++;
                for(int k=0;k<w;k++) if(k<l || k>r)
                    need(mask[offset+k]<=.5f,"Clear arms and background");
                double left=BodySection.edge(rgb,w,offset,l);
                double right=BodySection.edge(rgb,w,offset,r+1);
                widths[j]=right-left;
                if(j==2) centre=(float)((left+right)/2);
                need(Math.abs((left+right)/2-x)<.25*widths[j],"Centre body");
            }
            Arrays.sort(widths);
            need(widths[0]>.05*a.height() && widths[4]<.45*a.height()
                    && widths[4]-widths[0]<=Math.max(4,.05*widths[2]),"Hold outline still");
            rows[i]=new Row(centre,y,widths[2]);
            best=Math.max(best,sign*widths[2]);
        }
        String unclear=waist?"Waist row unclear":"Upper row unclear";
        int first=-1,last=-1;
        for(int i=0;i<rows.length;i++) {
            if(best-sign*rows[i].span()>1) continue;
            if(first<0) first=i;
            else need(last+1==i,unclear);
            last=i;
        }
        need(first>0 && last<12 && last-first<=4,unclear);
        return rows[(first+last)/2];
    }

    @Override public void close() { models.close(); }
}
