package ai.fashionvision.depthprobe;

import ai.fashionvision.inferenceprobe.SurfacePose;
import android.content.Context;
import android.graphics.ImageFormat;
import android.media.Image;
import android.os.SystemClock;
import com.google.ar.core.*;
import com.google.ar.core.exceptions.NotYetAvailableException;
import java.util.Arrays;

/** One worker, one ARCore session. No CameraX, storage, measurements or network bridge. */
final class SectionCapture {
    interface Listener {
        boolean active();
        void show(String status,byte[] rgb,int width,int height);
    }
    private final Listener listener;
    private final boolean wall;
    private final long deadline;

    SectionCapture(Listener listener,boolean wall,long deadline) {
        this.listener=listener;
        this.wall=wall;
        this.deadline=deadline;
    }

    private boolean active() {
        return listener.active() && SystemClock.elapsedRealtime()<deadline;
    }

    String start(Context context,int rotation,int width,int height) throws Exception {
        if(height<=width) return "Use a fixed portrait phone";
        if(ArCoreApk.getInstance().checkAvailability(context)!=ArCoreApk.Availability.SUPPORTED_INSTALLED)
            return "AR services unavailable or still checking";
        try (SurfacePose model=wall?null:new SurfacePose(context.getAssets());
             SectionRun run=new SectionRun(); ArCoreSections reader=new ArCoreSections()) {
            if (!active()) return "Stopped";
            Session session=new Session(context);
            try {
                if(session.getCameraConfig().getFacingDirection()!=CameraConfig.FacingDirection.BACK
                        || !session.isDepthModeSupported(Config.DepthMode.AUTOMATIC))
                    return "Rear depth unsupported";
                Config config=session.getConfig();
                config.setDepthMode(Config.DepthMode.AUTOMATIC);
                config.setTextureUpdateMode(Config.TextureUpdateMode.EXPOSE_HARDWARE_BUFFER);
                config.setUpdateMode(Config.UpdateMode.BLOCKING);
                session.configure(config);
                session.setDisplayGeometry(rotation,width,height);
                if(!active()) return "Stopped";
                session.resume();
                try { return loop(session,model,run,reader); }
                finally { session.pause(); }
            } finally { session.close(); }
        }
    }

    private String loop(Session session,SurfacePose model,SectionRun run,ArCoreSections reader)
            throws Exception {
        SectionRun.Control control=new SectionRun.Control();
        long previous=0, origin=SystemClock.elapsedRealtime();
        int slot=-1;
        boolean tracked=false;
        while(active()) {
            Frame frame=session.update();
            if(!active()) break;
            long ns=frame.getTimestamp();
            long elapsed=SystemClock.elapsedRealtime()-origin;
            if(wall && elapsed>=10_000) break;
            TrackingState state=frame.getCamera().getTrackingState();
            boolean tracking=state==TrackingState.TRACKING;
            if(!run.tracking(tracking,tracking?mount(frame.getCamera().getPose()):null)) {
                if(run.stopped() || state==TrackingState.STOPPED)
                    return tracking?"Camera moved or tracking drifted · discarded":"Tracking lost · discarded";
                continue;
            }
            tracked=true;
            if(ns==0 || ns==previous) continue;
            if(ns<previous) return "Camera clock changed · discarded";
            previous=ns;
            if(wall) {
                if(elapsed/1000==slot) continue;
                slot=(int)(elapsed/1000);
            }
            try(Image cpu=frame.acquireCameraImage()) {
                if(!active()) break;
                if(!DepthImages.fullFrame(cpu) || cpu.getFormat()!=ImageFormat.YUV_420_888)
                    return "Unsupported camera crop or format";
                CameraIntrinsics k=frame.getCamera().getImageIntrinsics();
                int[] dim=k.getImageDimensions();
                if(cpu.getWidth()!=dim[0] || cpu.getHeight()!=dim[1]) return "Image geometry mismatch";
                float[] focal=k.getFocalLength(), centre=k.getPrincipalPoint(), axes=new float[6];
                frame.transformCoordinates2d(Coordinates2d.VIEW_NORMALIZED,
                        new float[]{0,0,1,0,0,1},Coordinates2d.IMAGE_PIXELS,axes);
                SensorImage image=SensorImage.from(dim[0],dim[1],axes);
                run.begin(new SectionRun.Lens(image,focal[0],focal[1],centre[0],centre[1]),
                        ns,frame.getAndroidCameraTimestamp(),cpu.getTimestamp());
                int w=image.width(),h=image.height();
                Image.Plane[] p=cpu.getPlanes();
                if(p.length!=3) return "Unsupported planes";
                byte[] rgb=image.convert(plane(p[0]),plane(p[1]),plane(p[2]));
                try {
                    if(!active()) break;
                    if(wall) {
                        float x=(w-1)/2f, a=.40f*(h-1), b=.60f*(h-1);
                        control.put(ns,reader.read(frame,ns,image.rawX(x,a),image.rawY(x,a),
                                image.rawX(x,b),image.rawY(x,b)));
                        run.rejection(reader.outcome());
                        run.miss("Control");
                    } else {
                        SurfacePose.Result result=model.locate(rgb,w,h,run.side());
                        if(!active()) break;
                        var sites=result.sites();
                        if(sites==null) run.miss(result.hint());
                        else {
                            var a=sites.upper();
                            var b=sites.waist();
                            run.accept(sites,reader.read(frame,ns,image.rawX(a.x(),a.y()),image.rawY(a.x(),a.y()),
                                    image.rawX(b.x(),b.y()),image.rawY(b.x(),b.y())));
                            run.rejection(reader.outcome());
                        }
                    }
                    if(reader.stopped()) return "Depth stream interrupted · discarded";
                    if(!active()) break;
                    if(run.done()) return run.status();
                    listener.show(wall?control.summary()+run.evidence():run.status(),rgb,w,h);
                } finally { Arrays.fill(rgb,(byte)0); }
            } catch(NotYetAvailableException missing) {
                run.miss("Waiting for camera image");
            }
        }
        if(!tracked) return "No stable tracking";
        return wall?control.summary()+run.evidence():"Incomplete · "+run.status();
    }

    private static SectionRun.Mount mount(Pose pose) {
        return new SectionRun.Mount(pose.tx(),pose.ty(),pose.tz(),pose.qx(),pose.qy(),pose.qz(),pose.qw());
    }

    private static SensorImage.Plane plane(Image.Plane p) {
        return new SensorImage.Plane(p.getBuffer(),p.getRowStride(),p.getPixelStride());
    }
}
