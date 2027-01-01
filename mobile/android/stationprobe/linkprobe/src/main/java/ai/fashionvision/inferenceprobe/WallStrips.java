package ai.fashionvision.inferenceprobe;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;

/** Optional visual check on the left of a portrait image. Never sets the body scale. */
final class WallStrips {
    record Strip(int x,int y,int width,int height) {}
    private Strip[] last;
    private long at;
    private boolean seen;

    boolean seen() { return seen; }
    void clear() { last=null; seen=false; at=0; }

    void check(byte[] rgb,int w,int h,long now) {
        if(seen) return;
        Strip[] next=detect(rgb,w,h);
        if(next!=null && last!=null && now>at && now-at<=2500) {
            seen=true;
            for(int i=0;i<3;i++) {
                if(Math.abs(last[i].x-next[i].x)>3 || Math.abs(last[i].y-next[i].y)>3)
                    seen=false;
            }
        }
        last=seen?null:next;
        at=now;
    }

    private static boolean aligned(Strip a,Strip b,Strip c) {
        int min=Math.min(a.width,Math.min(b.width,c.width));
        int max=Math.max(a.width,Math.max(b.width,c.width));
        int dy=c.y-a.y;
        if(max>1.6*min || dy<8*min || Math.abs(c.x-a.x)>.07*dy
                || b.y-a.y<2*min || c.y-b.y<2*min) return false;
        return Math.abs((b.x-a.x)-(c.x-a.x)*(b.y-a.y)/(double)dy)<=.35*min;
    }

    static Strip[] detect(byte[] rgb,int w,int h) {
        if(w<300 || h<=w || h>4096 || rgb.length!=3*w*h) return null;
        int cols=w*46/100;
        byte[] mask=new byte[cols*h];
        int[] queue=new int[Math.max(1000,w*h/40)];
        ArrayList<Strip> strips=new ArrayList<>();
        try {
            for(int y=0;y<h;y++) for(int x=0;x<cols;x++) {
                int i=(y*w+x)*3;
                int r=rgb[i]&255,g=rgb[i+1]&255,b=rgb[i+2]&255;
                if(Math.min(r,g)-b>=14 && Math.max(r,g)-b>=32) mask[y*cols+x]=1;
            }
            for(int i=0;i<mask.length;i++) {
                if(mask[i]==0) continue;
                int l=cols,r=0,t=h,b=0,n=1;
                queue[0]=i;
                mask[i]=0;
                for(int j=0;j<n;j++) {
                    int x=queue[j]%cols,y=queue[j]/cols;
                    l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);b=Math.max(b,y);
                    // Connect small specular gaps without adding to the colour count.
                    for(int yy=Math.max(0,y-1);yy<=Math.min(h-1,y+1);yy++) {
                        for(int xx=Math.max(0,x-2);xx<=Math.min(cols-1,x+2);xx++) {
                            int k=yy*cols+xx;
                            if(mask[k]==0) continue;
                            if(n==queue.length) return null;
                            queue[n++]=k;mask[k]=0;
                        }
                    }
                }
                int dx=r-l+1,dy=b-t+1;
                if(dx<9 || dx>w*.095 || dy<3 || dx<2*dy || dx>8*dy
                        || n<.42*dx*dy || l<2 || r>=cols-2 || t<dy || b+dy>=h) continue;
                int above=0,below=0,band=0;
                for(int x=l;x<=r;x++) {
                    above+=rgb[3*((t-dy)*w+x)+2]&255;
                    below+=rgb[3*((b+dy)*w+x)+2]&255;
                    band+=rgb[3*(((t+b)/2)*w+x)+2]&255;
                }
                if(Math.abs(above-below)>30*dx || Math.min(above,below)-band<35*dx) continue;
                if(strips.size()>=24) return null;
                strips.add(new Strip(l,t,dx,dy));
            }
            strips.sort(Comparator.comparingInt(Strip::y));
            Strip[] found=null;
            for(int i=0;i<strips.size();i++) for(int j=i+1;j<strips.size();j++)
                for(int k=j+1;k<strips.size();k++) {
                    Strip a=strips.get(i),b=strips.get(j),c=strips.get(k);
                    if(!aligned(a,b,c)) continue;
                    if(found!=null) return null;
                    found=new Strip[]{a,b,c};
                }
            return found;
        } finally {
            Arrays.fill(mask,(byte)0);
            Arrays.fill(queue,0);
        }
    }
}
