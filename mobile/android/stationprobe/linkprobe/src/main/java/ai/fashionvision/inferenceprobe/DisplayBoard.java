package ai.fashionvision.inferenceprobe;

import org.opencv.core.*;
import org.opencv.imgproc.Imgproc;
import org.opencv.objdetect.*;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.BooleanSupplier;

/** Diagnostic for the synthetic laptop display. Marker checks aren't a privacy guarantee.
 * No full scene is passed to the pose model. A missing board returns immediately. */
final class DisplayBoard implements AutoCloseable {
    private final ArucoDetector detector = new ArucoDetector(
            Objdetect.getPredefinedDictionary(Objdetect.DICT_4X4_50),parameters());
    private final BoardPair pair = new BoardPair();
    private final PosePipeline.Net det,landmarks;
    String hint = "Show front and all 7 markers";
    private int width,height,angle;

    private static DetectorParameters parameters() {
        DetectorParameters p = new DetectorParameters();
        p.set_cornerRefinementMethod(Objdetect.CORNER_REFINE_SUBPIX);
        return p;
    }

    DisplayBoard(PosePipeline.Net det,PosePipeline.Net landmarks) {
        this.det=det;
        this.landmarks=landmarks;
    }

    private static final class Retry extends RuntimeException {
        Retry(String message) { super(message); }
    }
    private static double distance(Point a,Point b) { return Math.hypot(a.x-b.x,a.y-b.y); }
    private static void erase(Mat mat) {
        try {
            if (!mat.empty()) mat.setTo(Scalar.all(0)).release();
        } finally { mat.release(); }
    }

    private Point[] markers(Mat rgb) {
        Mat gray=new Mat(), ids=new Mat();
        List<Mat> corners=new ArrayList<>();
        Point[] found=new Point[24];
        try {
            Imgproc.cvtColor(rgb,gray,Imgproc.COLOR_RGB2GRAY);
            detector.detectMarkers(gray,corners,ids);
            for(int i=0;i<corners.size();i++) {
                int id=(int)ids.get(i,0)[0];
                if (!(id>=10 && id<=12 || id>=20 && id<=23)) continue;
                if(found[id]!=null) throw new Retry("Show only one board");
                Point[] q=new Point[4];
                double min=Double.POSITIVE_INFINITY,max=0;
                Point c=new Point();
                for(int j=0;j<4;j++) {
                    q[j]=new Point(corners.get(i).get(0,j));
                    c.x+=q[j].x/4;
                    c.y+=q[j].y/4;
                }
                for(int j=0;j<4;j++) {
                    double edge=distance(q[j],q[(j+1)%4]);
                    min=Math.min(min,edge);
                    max=Math.max(max,edge);
                }
                if(min<16 || max>1.2*min) throw new Retry("Move closer and keep phone parallel");
                found[id]=c;
            }
            return found;
        } finally {
            corners.forEach(Mat::release);
            ids.release();
            erase(gray);
        }
    }

    private static Point border(Mat image,int y) {
        Mat roi=image.submat(y-24,y+25,16,65), mask=new Mat(), hierarchy=new Mat();
        List<MatOfPoint> contours=new ArrayList<>();
        try {
            Imgproc.cvtColor(roi,mask,Imgproc.COLOR_RGB2GRAY);
            Imgproc.threshold(mask,mask,0,255,Imgproc.THRESH_BINARY_INV|Imgproc.THRESH_OTSU);
            Imgproc.findContours(mask,contours,hierarchy,Imgproc.RETR_EXTERNAL,Imgproc.CHAIN_APPROX_SIMPLE);
            Point result=null;
            for (MatOfPoint contour:contours) {
                Rect b=Imgproc.boundingRect(contour);
                if (b.x<=0 || b.y<=0 || b.x+b.width>=49 || b.y+b.height>=49 ||
                        b.width<30 || b.width>36 || b.height<30 || b.height>36) continue;
                var m=Imgproc.moments(contour);
                if(m.get_m00()<.9*(b.width-1)*(b.height-1)) continue;
                if(result!=null) throw new Retry("Check marker borders");
                result=new Point(16+m.get_m10()/m.get_m00(),y-24+m.get_m01()/m.get_m00());
            }
            if(result==null) throw new Retry("Focus on the left markers");
            return result;
        } finally {
            contours.forEach(Mat::release);
            hierarchy.release();
            roi.release();
            erase(mask);
        }
    }

    private static Point project(Point p,double[] h) {
        double w=h[6]*p.x+h[7]*p.y+h[8];
        if (!(Math.abs(w)>1e-9)) throw new Retry("Check perspective");
        return new Point((h[0]*p.x+h[1]*p.y+h[2])/w,(h[3]*p.x+h[4]*p.y+h[5])/w);
    }

    private void register(Mat frame,Mat square) {
        Point[] tags=markers(frame);
        for(int i=20;i<24;i++) if(tags[i]==null) throw new Retry("Show all four outer squares");
        for(int i=0;i<4;i++) {
            Point a=tags[20+i],b=tags[20+(i+1)%4],c=tags[20+(i+2)%4];
            if(distance(a,b)<500 || (b.x-a.x)*(c.y-b.y)<=(b.y-a.y)*(c.x-b.x))
                throw new Retry("Fill the preview with the upright board");
        }
        MatOfPoint2f src=new MatOfPoint2f(tags[20],tags[21],tags[22],tags[23]);
        MatOfPoint2f dst=new MatOfPoint2f(new Point(-40,-40),new Point(840,-40),
                new Point(840,840),new Point(-40,840));
        Mat transform=null;
        try {
            transform=Imgproc.getPerspectiveTransform(src,dst);
            Imgproc.warpPerspective(frame,square,transform,new Size(800,800));
            Point[] check=markers(square);
            double[] h=new double[9];
            transform.get(0,0,h);
            for(int i=10;i<=12;i++) {
                int y=640-240*(i-10);
                Point centre=border(square,y);
                if((tags[i]==null && check[i]==null) || !(distance(centre,new Point(40,y))<=2)
                        || (tags[i]!=null && !(distance(centre,project(tags[i],h))<=2))
                        || (check[i]!=null && !(distance(centre,check[i])<=2)))
                    throw new Retry("Keep left markers sharp and parallel");
            }
        } finally {
            src.release();
            dst.release();
            if(transform!=null) transform.release();
        }
    }

    // Screen colours and outstretched arms are layout cues, never length references.
    private static boolean side(Mat square) {
        double[] shirt=square.get(260,420),left=square.get(197,210),right=square.get(197,635);
        double white=square.get(390,700)[1];
        if (!(white>100 && shirt[2]>shirt[0]+25 && shirt[1]<.8*white &&
                right[0]>right[2]+12 && square.get(115,420)[1]<.9*white &&
                square.get(418,420)[1]<.65*white)) throw new Retry("Use the synthetic display only");
        if(left[0]>left[2]+12) return false;
        if(left[1]>.85*white) return true;
        throw new Retry("Check the figure and lighting");
    }

    Torso.Result sample(byte[] rgb,int w,int h,int rotation,long time,BooleanSupplier active) {
        if(width!=0 && (width!=w || height!=h || angle!=rotation)) throw new Torso.Refusal("stream");
        width=w; height=h; angle=rotation;
        Mat frame=new Mat(h,w,CvType.CV_8UC3), square=new Mat();
        byte[] packed=null;
        PosePipeline.Observation obs=null;
        try {
            if(rgb.length!=w*h*3 || frame.put(0,0,rgb)!=rgb.length) throw new Torso.Refusal("frame");
            register(frame,square);
            boolean side = side(square);
            if(side!=pair.needsSide()) throw new Retry(pair.needsSide()?"Front held. Show side":"Show front first");
            if(!active.getAsBoolean()) return null;
            packed=new byte[800*800*3];
            square.get(0,0,packed);
            obs=PosePipeline.observe(packed,800,800,0,det,landmarks);
            if(!active.getAsBoolean()) return null;
            Torso.Profile p;
            try { p=Torso.profile(packed,obs,0,side,false); }
            catch(Torso.Refusal refused) { throw new Retry("Outline unclear. Keep board still"); }
            Torso.Result result=pair.add(p,time);
            hint=pair.needsSide()?"Front held. Show side and hold":"Hold front steady";
            return result;
        } catch(Retry retry) {
            pair.miss();
            hint=retry.getMessage();
            return null;
        } finally {
            if(packed!=null) Arrays.fill(packed,(byte)0);
            if(obs!=null) {
                if(obs.mask!=null) Arrays.fill(obs.mask,0f);
                for(double[] xy:obs.xy) Arrays.fill(xy,0);
                for(double[] c:obs.confidence) Arrays.fill(c,0);
            }
            erase(square);
            erase(frame);
        }
    }

    @Override public void close() { pair.close(); }
}
