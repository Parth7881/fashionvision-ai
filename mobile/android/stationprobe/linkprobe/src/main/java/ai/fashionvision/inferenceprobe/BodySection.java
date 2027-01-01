package ai.fashionvision.inferenceprobe;

import java.util.Arrays;
import java.util.Locale;
import static ai.fashionvision.inferenceprobe.FieldTrial.need;

/** Experimental apparent contours only. No assumption of a verified underarm or waist site. */
final class BodySection {
    private BodySection() {}
    record Level(double fromMark, double mm) {}
    record View(boolean side, boolean marked, FieldTrial.Scale scale, double x, double shoulder,
                double hip, Level upper, Level waist) {
        boolean stable(View b) {
            return side==b.side && marked==b.marked && scale.same(b.scale)
                    && Math.abs(scale.bodyPitch()/b.scale.bodyPitch()-1)<=.006
                    && Math.abs(x-b.x)<=4 && Math.abs(shoulder-b.shoulder)<=5
                    && Math.abs(hip-b.hip)<=5 && Math.abs(upper.mm-b.upper.mm)<=6
                    && Math.abs(waist.mm-b.waist.mm)<=6
                    && Math.abs(upper.fromMark-b.upper.fromMark)<=12
                    && Math.abs(waist.fromMark-b.waist.fromMark)<=12;
        }
    }

    private static boolean visible(PosePipeline.Observation p,int i) {
        return p.confidence[i][0]>.55 && p.confidence[i][1]>.55;
    }

    // Same upright person evidence as measurement.pose_link. A turned person
    // can hide the far leg. Never stitch a knee to the opposite ankle.
    private static boolean supported(PosePipeline.Observation p,int i,int w,int h) {
        double[] xy=p.xy[i], c=p.confidence[i];
        return xy[0]>0 && xy[0]<w && xy[1]>0 && xy[1]<h
                && c[0]>.5 && c[0]<=1 && c[1]>.5 && c[1]<=1;
    }

    static boolean standingEvidence(PosePipeline.Observation p,int w,int h) {
        if(!supported(p,0,w,h)) return false;
        double nose=p.xy[0][1];
        for(int k=0;k<2;k++) {
            if(!supported(p,11+k,w,h) || !supported(p,23+k,w,h)
                    || !supported(p,25+k,w,h) || !supported(p,27+k,w,h)) continue;
            double shoulder=p.xy[11+k][1],hip=p.xy[23+k][1];
            double knee=p.xy[25+k][1],ankle=p.xy[27+k][1];
            if(nose<shoulder && shoulder<hip && hip<knee && knee<ankle
                    && ankle-nose>=.30*h) return true;
        }
        return false;
    }

    record Axis(double sx,double sy,double hx,double hy,int height,int bottom) {}

    // Follow the torso down through both legs. Each foreground run must touch
    // a reachable run in the preceding row, including diagonal neighbours.
    // Keep only two rows of reachability. Never alter the input mask.
    private static int connectedBottom(float[] mask,int w,int x,int y,int lastRow) {
        need(x>0 && x<w-1 && y>=0 && y<=lastRow && mask[y*w+x]>.65f,"Centre body");
        boolean[] prior=new boolean[w],current=new boolean[w];
        prior[x]=true;
        for(int row=y;row<=lastRow;row++) {
            Arrays.fill(current,false);
            boolean reached=false;
            int offset=row*w;
            for(int i=1;i<w-1;) {
                if(mask[offset+i]<=.5f) { i++; continue; }
                int start=i;
                boolean touches=false;
                while(i<w-1 && mask[offset+i]>.5f) {
                    touches |= prior[i-1] || prior[i] || prior[i+1];
                    i++;
                }
                if(touches) {
                    Arrays.fill(current,start,i,true);
                    reached=true;
                }
            }
            if(!reached) return row-1;
            boolean[] swap=prior; prior=current; current=swap;
        }
        return lastRow;
    }

    static Axis axis(PosePipeline.Observation p,int w,int h,boolean side,boolean outlineOnly) {
        need(p!=null && p.mask!=null && p.mask.length==w*h && p.xy.length==33
                && p.confidence.length==33,"Show full body");
        int top=h,bottom=-1;
        for(int i=0;i<p.mask.length;i++) {
            float v=p.mask[i];
            need(v>=0 && v<=1,"Invalid mask");
            if(v<=.5f) continue;
            need(i%w>4 && i%w<w-5,"Move back slightly");
            top=Math.min(top,i/w); bottom=Math.max(bottom,i/w);
        }
        need(bottom>=0,"Show full body");
        need(top>5,"Keep hands and head below top edge");
        need(bottom<h-6,"Leave space below both feet");
        need(standingEvidence(p,w,h),"Stand upright · show head and feet");
        double[][] a=p.xy;
        for(int i=0;i<33;i++) {
            for(double c:p.confidence[i]) need(c>=0 && c<=1,"Invalid pose");
            if(visible(p,i)) need(a[i][0]>0 && a[i][0]<w && a[i][1]>0 && a[i][1]<h,
                    "Keep limbs in view");
        }
        double sx=(a[11][0]+a[12][0])/2,sy=(a[11][1]+a[12][1])/2;
        double hx=(a[23][0]+a[24][0])/2,hy=(a[23][1]+a[24][1])/2;
        double length=hy-sy;
        if(!side) {
            need(visible(p,11) && visible(p,12),"Show both shoulders · face the lens");
            need(visible(p,23) && visible(p,24),"Show both hips · keep hands clear");
        }
        need(sx>.34*w,"Move toward the centre");
        // The raw edge guards above still reject clipped frames. Only the
        // pixel-only trial uses a torso-connected lower edge for comparisons.
        if(outlineOnly) bottom=connectedBottom(p.mask,w,(int)Math.round((2*sx+hx)/3),
                (int)Math.round((2*sy+hy)/3),bottom);
        int height=bottom-top+1;
        need(height>=.50*h,"Move closer, keep feet in view");
        need(visible(p,0) && a[0][1]>top && a[0][1]<sy && sy<top+.35*height
                && length>.15*height && length<.43*height && Math.abs(hx-sx)<.065*height
                && Math.abs(a[11][1]-a[12][1])<.05*height,"Stand upright");
        // A profile can hide the far leg. Give the turn cue before checking the legs.
        double shoulders=(a[11][0]-a[12][0])/height,hips=(a[23][0]-a[24][0])/height;
        double nose=(a[0][0]-sx)/height;
        if(side) {
            need(Math.abs(shoulders)<.075 && Math.abs(hips)<.045 && Math.abs(nose)>.025,
                    "Turn fully sideways");
        } else {
            need(shoulders>.14 && hips>.07 && Math.abs(nose)<.06,"Face camera first · wait for SIDE");
            need(visible(p,25) && visible(p,26),"Show both knees · stand feet apart");
            need(visible(p,27) && visible(p,28),"Show both ankles · stand feet apart");
        }
        boolean sideLeg=false;
        int arms=0;
        for(int k=0;k<2;k++) {
            boolean kneeBelow=a[25+k][1]>hy+.1*height;
            boolean ankleNearFoot=Math.abs(a[27+k][1]-bottom)<.1*height;
            if(outlineOnly) ankleNearFoot &= a[27+k][1]<=bottom;
            if(side) {
                sideLeg |= visible(p,11+k) && visible(p,23+k) && visible(p,25+k) && visible(p,27+k)
                        && kneeBelow && ankleNearFoot;
            } else {
                need(kneeBelow,"Stand tall · straighten knees");
                need(ankleNearFoot,"Show both feet · leave space below");
            }
            if(side || !outlineOnly) for(int i:new int[]{13+k,15+k}) {
                if(visible(p,i)) need(a[i][1]<sy+.16*length,"Raise elbows and hands to shoulder level");
            }
            if(visible(p,13+k) && visible(p,15+k)) arms++;
        }
        if(side) need(sideLeg,"Show near leg from hip to ankle");
        need(arms>=(side?1:2),"Show elbows and wrists");
        return new Axis(sx,sy,hx,hy,height,bottom);
    }

    // Framing check only. A fixed shoulder-to-hip fraction is not an anatomical site.
    static OutlinePair.Sample outline(PosePipeline.Observation p,int w,int h,boolean side) {
        need(w>=300 && h>w && h<=4096,"Use portrait framing");
        Axis a=axis(p,w,h,side,true);
        int x=(int)Math.round((2*a.sx+a.hx)/3);
        int y=(int)Math.round((2*a.sy+a.hy)/3);
        need(x>0 && x<w-1 && y>=2 && y<h-2,"Centre body");
        int[] spans=new int[5];
        for(int j=0;j<5;j++) {
            int offset=w*(y+j-2);
            need(p.mask[offset+x]>.65f,"Centre body");
            int left=x,right=x;
            while(left>0 && p.mask[offset+left-1]>.5f) left--;
            while(right<w-1 && p.mask[offset+right+1]>.5f) right++;
            for(int k=0;k<2;k++) {
                int dir=k==0?1:-1;
                int edge=dir>0?right:left;
                checkGap(p,a,w,y+j-2,edge,dir,k,side);
            }
            spans[j]=right-left+1;
        }
        Arrays.sort(spans);
        need(spans[0]>.05*a.height && spans[4]<.45*a.height
                && spans[4]-spans[0]<=Math.max(4,.05*spans[2]),"Hold outline still");
        return new OutlinePair.Sample(side,x,y,a.height,spans[2],a.bottom-a.sy);
    }

    // A lowered arm may be discarded only if the pose predicts a crossing
    // outside the torso and a separate mask run corroborates that crossing.
    private static void checkGap(PosePipeline.Observation p,Axis a,int w,int y,int edge,
                                 int dir,int k,boolean side) {
        String raise="Elbows at shoulder level · hands up";
        String overlap="Arm overlaps torso · lift elbows";
        double expected=Double.NaN;
        if(!side) {
            for(int i=11+k;i<=13+k;i+=2) {
                double[] u=p.xy[i],v=p.xy[i+2];
                if(Math.max(u[1],v[1])<y || Math.min(u[1],v[1])>y) continue;
                need(v[1]>u[1] && (Double.isNaN(expected) || u[1]==y),raise);
                expected=u[0]+(v[0]-u[0])*(y-u[1])/(v[1]-u[1]);
                need((expected-edge)*dir>=.02*a.height,overlap);
            }
            if(Double.isNaN(expected))
                need(Math.max(p.xy[13+k][1],p.xy[15+k][1])<a.sy+.16*(a.hy-a.sy),raise);
        }
        int start=-1,end=-1;
        for(int x=edge+dir;x>=0 && x<w;x+=dir) {
            if(p.mask[y*w+x]<=.5f) continue;
            need(!Double.isNaN(expected) && (start<0 || x==end+dir),
                    side?raise:"Extra outline · use a plain background");
            if(start<0) start=x;
            end=x;
        }
        if(!Double.isNaN(expected)) {
            int width=Math.abs(end-start)+1;
            need(start>=0,"Arm outline missing · lift elbows");
            need(Math.abs(start-edge)>=Math.max(4,.012*a.height),overlap);
            need(width>=.015*a.height && width<=.12*a.height
                    && Math.abs(expected-(start+end)*.5)<=.045*a.height,"Unclear arm edge · lift elbows");
        }
    }

    static View read(byte[] rgb,PosePipeline.Observation p,int w,int h,FieldTrial.Scale s,boolean side) {
        need(rgb.length==3*w*h,"Show full body");
        Axis a=axis(p,w,h,side,false);
        double sx=a.sx,sy=a.sy,hx=a.hx,hy=a.hy,length=hy-sy;
        boolean marked=s.spanMm()>0;
        Level upper=level(rgb,p.mask,w,s,sx,sy,hx,length,false,marked);
        Level waist=level(rgb,p.mask,w,s,sx,sy,hx,length,true,marked);
        return new View(side,marked,s,sx,sy,hy,upper,waist);
    }

    // Marked mode anchors the row externally. Otherwise search within the pose bands.
    // A flat band, boundary peak or two competing peaks give no automatic site.
    private static Level level(byte[] rgb,float[] m,int w,FieldTrial.Scale s,double sx,double sy,
                               double hx,double length,boolean waist,boolean marked) {
        int start=(int)Math.ceil(sy+length*(waist?.54:.20));
        int end=(int)Math.floor(sy+length*(waist?.85:.48));
        need(end-start>=12,"Move closer");
        if(marked) {
            int y=(int)Math.round(s.targetY()+(waist?s.spanMm()/s.pitch():0));
            need(y>=start && y<=end,"Check chest and waist marks");
            return span(rgb,m,w,s,sx,sy,hx,length,y,true);
        }
        Level[] profile=new Level[13];
        double sign=waist?-1:1;
        double best=Double.NEGATIVE_INFINITY;
        for(int i=0;i<profile.length;i++) {
            int y=start+(int)Math.round((end-start)*i/12.0);
            profile[i]=span(rgb,m,w,s,sx,sy,hx,length,y,false);
            best=Math.max(best,sign*profile[i].mm);
        }
        int first=-1,last=-1;
        String hint=s.planePitch()>0?"Unclear level. Use manual fitting":"Unclear level. Use two green site marks";
        for(int i=0;i<profile.length;i++) {
            if(best-sign*profile[i].mm>Math.max(2,s.bodyPitch())) continue;
            if(first<0) first=i;
            else need(last+1==i,hint);
            last=i;
        }
        need(first>0 && last<12 && last-first<=4,hint);
        return profile[(first+last)/2];
    }

    private static Level span(byte[] rgb,float[] m,int w,FieldTrial.Scale s,double sx,double sy,
                              double hx,double length,int y,boolean marked) {
        int x=(int)Math.round(sx+(hx-sx)*(y-sy)/length);
        double[] samples=new double[5];
        for(int j=0;j<5;j++) {
            int offset=w*(y+j-2);
            need(x>0 && x<w && offset>=0 && offset+w<=m.length && m[offset+x]>.65f,
                    "Centre silhouette missing");
            int a=x,b=x;
            while(a>0 && m[offset+a-1]>.5f) a--;
            while(b<w-1 && m[offset+b+1]>.5f) b++;
            need(a>3 && b<w-4 && a>s.x()+5,"Separate reference and body");
            if(s.planePitch()>0) need(b+w*.05<s.targetX(),"Keep green reference clear of body");
            for(int i=0;i<w;i++) if(i<a || i>b)
                need(m[offset+i]<=.5f,"Clear arms and background");
            if(marked) {
                double mx=y==s.targetY()?s.targetX():s.lowerX();
                need(mx>a && mx<b && Math.abs(mx-x)<.4*(b-a),"Centre each green mark");
            }
            double mm=(edge(rgb,w,offset,b+1)-edge(rgb,w,offset,a))*s.bodyPitch();
            need(mm>80 && mm<750,"Check scale and outline");
            samples[j]=mm;
        }
        Arrays.sort(samples);
        need(samples[4]-samples[0]<=15,"Outline unstable");
        return new Level((y-s.y())*s.pitch(),samples[2]);
    }

    // Use segmentation to locate each boundary, then require one local image
    // transition. Interpolate a half-contrast crossing in the strongest channel.
    // A second edge (for example a strap or a shadow) invalidates the row.
    static double edge(byte[] rgb,int w,int offset,int guess) {
        need(guess>=8 && guess+8<=w,"Outline clipped");
        int base=3*(offset+guess-8);
        int channel=0;
        double start=0,delta=0;
        for(int c=0;c<3;c++) {
            double left=0,right=0;
            for(int j=0;j<3;j++) {
                left+=(rgb[base+3*j+c]&255)/3.0;
                right+=(rgb[base+3*(15-j)+c]&255)/3.0;
            }
            if(Math.abs(right-left)>Math.abs(delta)) {
                start=left;
                delta=right-left;
                channel=c;
            }
        }
        need(Math.abs(delta)>=32,"Use a contrasting plain background");
        double crossing=-1;
        for(int j=0;j<15;j++) {
            int i=base+3*j+channel;
            double a=((rgb[i]&255)-start)/delta;
            double b=((rgb[i+3]&255)-start)/delta;
            if((a>=.5)==(b>=.5)) continue;
            need(crossing<0 && j>=2 && j<=12 && b-a>=.12,"Unclear outline edge");
            crossing=guess-8+j+(.5-a)/(b-a);
        }
        need(crossing>=0,"No outline edge");
        return crossing;
    }

    static String report(View f,View b) {
        return report(f,b,null);
    }

    static String report(View f,View b,StationScale station) {
        return report(f,b,station,null,null);
    }

    private record Pair(double chest,double waist,int scaleMm) {}

    private static Pair measure(View f,View b,StationScale station) {
        if(station!=null) {
            station.checkPlane(f.scale);
            station.checkPlane(b.scale);
        } else need(f.scale.planePitch()==0 && b.scale.planePitch()==0,"Survey required");
        // The generated RGB fixtures have coplanar marks. Live metric capture
        // always supplies a checked profile before the camera opens.
        double factor=station==null?1:station.convert(1);
        double guard=station==null?1:Math.max(1,factor+station.error(factor));
        need(!f.side && b.side && f.marked==b.marked && f.scale.same(b.scale)
                && guard*Math.abs(f.x-b.x)*f.scale.pitch()<=50
                && guard*Math.abs(f.shoulder-b.shoulder)*f.scale.pitch()<=35
                && guard*Math.abs(f.hip-b.hip)*f.scale.pitch()<=35
                && guard*Math.abs(f.upper.fromMark-b.upper.fromMark)<=20
                && guard*Math.abs(f.waist.fromMark-b.waist.fromMark)<=20,
                "Views disagree. Use manual fitting");
        double chest=Torso.geometry(0,f.upper.mm*factor,b.upper.mm*factor).ellipse();
        double waist=Torso.geometry(0,f.waist.mm*factor,b.waist.mm*factor).ellipse();
        double largest=Math.max(chest,waist);
        if(station!=null) station.requireBudget(largest);
        int scaleMm=station==null?0:(int)Math.ceil(station.error(largest));
        return new Pair(chest,waist,scaleMm);
    }

    static String report(View f,View b,StationScale station,View firstFront,View firstSide) {
        Pair measured=measure(f,b,station);
        double chest=measured.chest,waist=measured.waist;
        double factor=station==null?1:station.convert(1);
        int scaleMm=measured.scaleMm;
        String sizes;
        if(station!=null && firstFront!=null && firstSide!=null) {
            need(f.stable(firstFront) && b.stable(firstSide),"Hold both views still");
            // Do not let a marginal final frame decide the size. Each original
            // sample has its own reference pitch and must survive all pairings.
            Pair[] pairs={measured,measure(firstFront,b,station),measure(f,firstSide,station),
                    measure(firstFront,firstSide,station)};
            for(Pair pair:pairs) scaleMm=Math.max(scaleMm,pair.scaleMm);
            sizes=station.paired()?"":recommend(pairs,scaleMm);
        } else sizes=examples(f.marked,chest,waist,scaleMm);
        return (station==null?"":"Station-")+(f.marked?"Marked":"Auto")+" · unverified mm · width × depth → ellipse"
                +sizes
                +line("Chest",f.upper,b.upper,chest,factor)+line("Waist",f.waist,b.waist,waist,factor)
                +(station==null?"":station.paired()?String.format(Locale.ROOT,
                "\nReference correction F ×%.4f S ×%.4f · alignment unverified",
                f.scale.bodyPitch()/f.scale.pitch(),b.scale.bodyPitch()/b.scale.pitch())
                :String.format(Locale.ROOT,"\nStation ×%.4f · scale error only ≤%d mm",
                factor,scaleMm))
                +"\nTrial only · fit and stock unverified.";
    }

    private static String line(String label, Level a, Level b,double girth,double factor) {
        return String.format(Locale.ROOT,"\n%s %.1f × %.1f → %.1f",label,a.mm*factor,b.mm*factor,girth);
    }

    // A single unmarked pair cannot bypass the two-sample station check.
    static String examples(boolean marked,double chest,double waist) {
        return examples(marked,chest,waist,0);
    }

    static String examples(boolean marked,double chest,double waist,int scaleMm) {
        if(!ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB || !marked ||
                !(chest>0 && chest<3000 && waist>0 && waist<3000)) return "";
        return recommend(new Pair[]{new Pair(chest,waist,scaleMm)},scaleMm);
    }

    private static String recommend(Pair[] pairs,int scaleMm) {
        if(!ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB) return "";
        return match(ai.fashionvision.linkprobe.BuildConfig.LAB_BANDS,pairs,scaleMm);
    }

    private static String match(String chart,Pair[] pairs,int scaleMm) {
        need(scaleMm>=0 && scaleMm<=10 && pairs.length>0,"Check scale uncertainty");
        String[] products=chart.split("~",-1);
        need(products.length==2,"Check chart");
        Product shirt=product(products[0],true,pairs,scaleMm);
        Product pants=product(products[1],false,pairs,scaleMm);
        if(shirt.label==null && pants.label==null) return "\nNo chart match · use manual fitting";
        String source=shirt.source.equals(pants.source)?shirt.source
                :shirt.source.isEmpty()?pants.source:pants.source.isEmpty()?shirt.source
                :shirt.source+" / "+pants.source;
        return "\n"+source+" · trial recommendation · assumed ±10 mm"
                +"\n"+shirt.display("shirt")+" · "+pants.display("trousers")
                +(shirt.label==null || pants.label==null?"\n— No reliable match":"");
    }

    private record Product(String source,String style,String label) {
        String display(String garment) {
            return (style.isEmpty()?"":style+" ")+garment+" "+(label==null?"—":label);
        }
    }

    private static Product product(String encoded,boolean shirt,Pair[] pairs,int scaleMm) {
        if(encoded.equals("_")) return new Product("","",null);
        String[] fields=encoded.split("[|]",-1);
        need(fields.length==6,"Check chart");
        double low=Double.POSITIVE_INFINITY,high=Double.NEGATIVE_INFINITY;
        for(Pair p:pairs) {
            double mm=shirt?p.chest:p.waist;
            need(mm>0 && mm<3000,"Check measurement");
            if(scaleMm>0) mm=Double.parseDouble(String.format(Locale.ROOT,"%.1f",mm));
            low=Math.min(low,mm);
            high=Math.max(high,mm);
        }
        // The compiler already reserved the trial margin. Require the entire
        // envelope of the four combinations plus scale and rounding to fit.
        double extra=scaleMm==0?0:scaleMm+.05;
        String choice=null;
        int prior=0;
        for(String interval:fields[5].split(";",-1)) {
            String[] entry=interval.split(",",-1);
            need(entry.length==3 && !entry[0].isEmpty(),"Check labels");
            int a=Integer.parseInt(entry[1]),b=Integer.parseInt(entry[2]);
            need(a>prior && b>=a && b<30000,"Check chart bounds");
            prior=b;
            if(low-extra>=a/10.0 && high+extra<=b/10.0) choice=entry[0];
        }
        return new Product(fields[0]+" "+fields[2]+" "+fields[3],fields[1],choice);
    }
}
