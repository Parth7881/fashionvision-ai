package ai.fashionvision.depthprobe;

import java.nio.ByteBuffer;

/** Borrow planes only during conversion. No dependence on preview scaling or a device model. */
record SensorImage(int w,int h,int clockwise) {
    record Plane(ByteBuffer data,int row,int pixel) {
        void check(int width,int height) {
            long span=(width-1L)*pixel+1;
            if (pixel<=0 || row<span || (height-1L)*row+span>data.remaining())
                throw new IllegalArgumentException("plane");
        }
        int get(int x,int y) { return data.get(data.position()+y*row+x*pixel)&255; }
    }

    SensorImage {
        if (w<300 || h<300 || w>4096 || h>4096 || w*h>4_194_304
                || clockwise<0 || clockwise>270 || clockwise%90!=0)
            throw new IllegalArgumentException("geometry");
    }
    int width() { return clockwise%180==0?w:h; }
    int height() { return clockwise%180==0?h:w; }

    // VIEW_NORMALIZED origin, right, down in IMAGE_PIXELS. Reject reflections and shear.
    static SensorImage from(int w,int h,float[] axes) {
        double x=axes[2]-axes[0], y=axes[3]-axes[1];
        double u=axes[4]-axes[0], v=axes[5]-axes[1];
        double a=Math.hypot(x,y), b=Math.hypot(u,v);
        if (!(a>1 && b>1 && x*v-y*u>.99999*a*b && Math.min(Math.abs(x),Math.abs(y))<.002*a))
            throw new IllegalArgumentException("orientation");
        return new SensorImage(w,h,Math.abs(x)>Math.abs(y)?(x>0?0:180):(y<0?90:270));
    }

    float rawX(float x,float y) {
        return switch(clockwise) { case 90 -> y; case 180 -> w-1-x; case 270 -> w-1-y; default -> x; };
    }
    float rawY(float x,float y) {
        return switch(clockwise) { case 90 -> h-1-x; case 180 -> h-1-y; case 270 -> x; default -> y; };
    }
    private static byte clip(int n) { return (byte)Math.max(0,Math.min(255,(n+128)>>8)); }

    byte[] convert(Plane luma,Plane cb,Plane cr) {
        luma.check(w,h);
        cb.check((w+1)/2,(h+1)/2);
        cr.check((w+1)/2,(h+1)/2);
        if(luma.pixel!=1 || cb.pixel!=cr.pixel || cb.row!=cr.row)
            throw new IllegalArgumentException("layout");
        byte[] out=new byte[w*h*3];
        int i=0;
        for(int y=0;y<height();y++) for(int x=0;x<width();x++) {
            int sx=(int)rawX(x,y), sy=(int)rawY(x,y);
            int l=298*(luma.get(sx,sy)-16);
            int u=cb.get(sx/2,sy/2)-128, v=cr.get(sx/2,sy/2)-128;
            out[i++]=clip(l+409*v);
            out[i++]=clip(l-100*u-208*v);
            out[i++]=clip(l+516*u);
        }
        return out;
    }
}
