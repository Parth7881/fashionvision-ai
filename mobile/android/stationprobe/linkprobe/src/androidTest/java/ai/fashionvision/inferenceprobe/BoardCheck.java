package ai.fashionvision.inferenceprobe;

import android.app.Activity;
import android.app.Instrumentation;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.Bundle;
import android.os.SystemClock;
import java.io.InputStream;
import java.util.Arrays;

/** No camera or screen capture. The privacy suite opens just the idle trial activity. */
public final class BoardCheck extends Instrumentation {
    private boolean privacy;
    private boolean timedPrivacy;
    private boolean sections;
    private boolean metricFrames,autoFrames;
    private boolean objects;
    private boolean outline;
    private boolean update;
    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        privacy=args!=null && "privacy".equals(args.getString("suite"));
        timedPrivacy=args!=null && "privacy-timer".equals(args.getString("suite"));
        sections=args!=null && "sections".equals(args.getString("suite"));
        autoFrames=args!=null && "auto-frames".equals(args.getString("suite"));
        metricFrames=autoFrames || (args!=null && "metric-frames".equals(args.getString("suite")));
        objects=args!=null && "object".equals(args.getString("suite"));
        update=args!=null && "outline-update".equals(args.getString("suite"));
        outline=update || (args!=null && "outline".equals(args.getString("suite")));
        start();
    }

    private byte[] pixels(String file, int height) throws Exception {
        try (InputStream in=getContext().getAssets().open(file)) {
            Bitmap img=BitmapFactory.decodeStream(in);
            check(img!=null && img.getWidth()==960 && img.getHeight()==height);
            int[] colors=new int[960*height];
            img.getPixels(colors,0,960,0,0,960,height);
            img.recycle();
            byte[] rgb=new byte[colors.length*3];
            for(int i=0;i<colors.length;i++) {
                rgb[3*i]=(byte)(colors[i]>>16);
                rgb[3*i+1]=(byte)(colors[i]>>8);
                rgb[3*i+2]=(byte)colors[i];
            }
            return rgb;
        }
    }

    private static void check(boolean accepted) { if(!accepted) throw new AssertionError(); }

    // Only pixels enter the installed detector. Compare against the independently
    // retained lengths on the host, including refusals and the depth mismatch.
    private void replayObjects() {
        Bundle out=new Bundle();
        int index=0;
        long start=SystemClock.elapsedRealtime();
        try (EmptySession session=EmptySession.open(getTargetContext().getAssets(),false,true,false)) {
            for(;index<20;index++) {
                String key=String.format(java.util.Locale.ROOT,"obj%02d",index);
                byte[] rgb=pixels(key+".jpg",1280);
                // Each image represents a distinct cold pair. Reuse the actual
                // session for the first one and fresh Object state thereafter.
                try(FieldTrial t=index==0?session.field():new FieldTrial(true,null,null)) {
                    check(t.sample(rgb,960,1280,0,100,()->true)==null);
                    String result=t.sample(rgb,960,1280,0,700,()->true);
                    out.putString(key,result==null?"refused "+t.hint:result);
                } finally { Arrays.fill(rgb,(byte)0); }
            }
            out.putLong("elapsed_ms",SystemClock.elapsedRealtime()-start);
        } catch(Throwable e) {
            out.putInt("failed_at",index);
            out.putString("error",e.getClass().getSimpleName());
            finish(Activity.RESULT_CANCELED,out);
            return;
        }
        finish(Activity.RESULT_OK,out);
    }

    private static PosePipeline.Observation syntheticPose(boolean side) {
        double[][] xy=new double[33][2],confidence=new double[33][2];
        for(int i=0;i<33;i++) {
            xy[i]=new double[]{300,150};
            confidence[i]=new double[]{.95,.95};
        }
        xy[0]=new double[]{side?335:300,100};
        for(int k=0;k<2;k++) {
            int sign=k==0?1:-1;
            xy[11+k]=new double[]{300+sign*(side?8:80),190};
            xy[23+k]=new double[]{300+sign*(side?5:48),400};
            xy[25+k][1]=570;
            xy[27+k][1]=710;
        }
        float[] mask=new float[600*800];
        int half=side?59:91;
        for(int y=60;y<740;y++) Arrays.fill(mask,600*y+300-half,600*y+300+half,1f);
        return new PosePipeline.Observation(xy,confidence,mask);
    }

    private void replayOutline() {
        Bundle out=new Bundle();
        String stage="trial";
        try(EmptySession open=EmptySession.open(getTargetContext().getAssets(),false,false,true,true);
            OutlinePair pair=new OutlinePair()) {
            stage="no camera";
            boolean granted=getTargetContext().checkSelfPermission(android.Manifest.permission.CAMERA)
                    ==android.content.pm.PackageManager.PERMISSION_GRANTED;
            check(update==granted);
            out.putString("camera_permission",granted?"existing, check appops delta":"denied");
            stage="empty";
            FieldTrial t=open.field();
            t.checkWall();
            byte[] blank=new byte[600*800*3];
            check(t.sample(blank,600,800,0,100,()->true)==null && !t.turning());
            check("Show full body".equals(t.hint));
            stage="rear wall without person";
            check("Wall unconfirmed".equals(t.wallStatus()));
            Arrays.fill(blank,(byte)180);
            for(int top:new int[]{100,350,600}) for(int y=top;y<top+6;y++)
                for(int x=120;x<144;x++) {
                    int i=(y*600+x)*3;
                    blank[i]=(byte)210;blank[i+1]=(byte)150;blank[i+2]=10;
                }
            check(t.sample(blank,600,800,0,700,()->true)==null);
            check(t.sample(blank,600,800,0,1300,()->true)==null && !t.turning());
            check("Wall 3/3".equals(t.wallStatus()));
            check("FRONT 0/2".equals(t.progress()));
            stage="synthetic";
            var f=BodySection.outline(syntheticPose(false),600,800,false);
            var s=BodySection.outline(syntheticPose(true),600,800,true);
            var spread=syntheticPose(false);
            for(int k=0;k<2;k++) {
                int dir=k==0?1:-1;
                spread.xy[13+k]=new double[]{300+dir*165,300};
                spread.xy[15+k]=new double[]{300+dir*198,400};
                for(int y=258;y<=262;y++)
                    Arrays.fill(spread.mask,y*600+300+dir*134-15,y*600+300+dir*134+16,1f);
            }
            check(BodySection.outline(spread,600,800,false).equals(f));
            Arrays.fill(spread.mask,260*600+391,260*600+435,1f);
            try {
                BodySection.outline(spread,600,800,false);
                throw new AssertionError("merged arm");
            } catch(FieldTrial.Retry expected) { check(expected.getMessage().startsWith("Arm overlaps")); }
            var early=syntheticPose(true);
            early.confidence[27][0]=0;
            try {
                BodySection.outline(early,600,800,false);
                throw new AssertionError("profile accepted as front");
            } catch(FieldTrial.Retry expected) { check(expected.getMessage().startsWith("Face camera first")); }
            check(BodySection.outline(early,600,800,true).equals(s));
            check(pair.accept(f,100)==null && !pair.side());
            check("FRONT 1/2".equals(pair.progress()));
            check(pair.accept(f,700)==null && pair.side());
            check("SIDE 0/2".equals(pair.progress()));
            pair.miss();
            check(pair.side());
            check(pair.accept(s,1300)==null);
            check("SIDE 1/2".equals(pair.progress()));
            check("Front 182 px · Side 118 px".equals(pair.accept(s,1900)));
            check(pair.progress().isEmpty());
            stage="raised hands and timeout";
            var low=syntheticPose(false);
            Arrays.fill(low.mask,0,90*600,0f);
            var high=syntheticPose(true);
            for(int y=10;y<60;y++) Arrays.fill(high.mask,y*600+298,y*600+311,1f);
            high.xy[15][1]=30;
            var first=BodySection.outline(low,600,800,false);
            var second=BodySection.outline(high,600,800,true);
            stage="floor noise";
            high.mask[783*600+300]=1;
            check(second.equals(BodySection.outline(high,600,800,true)));
            Arrays.fill(high.mask,500*600,525*600,0f);
            try {
                BodySection.outline(high,600,800,true);
                throw new AssertionError("broken leg mask accepted");
            } catch(FieldTrial.Retry expected) { /* No connected foot. */ }
            stage="side deadline";
            try(var lifted=new OutlinePair()) {
                lifted.accept(first,100);
                lifted.accept(first,700);
                check(lifted.deadline(60000)==25700);
                try {
                    lifted.checkTime(25701);
                    throw new AssertionError("late side");
                } catch(OutlinePair.SideTimeout expected) { /* distinct from processing failure */ }
            }
            try(var lifted=new OutlinePair()) {
                lifted.accept(first,100);
                lifted.accept(first,700);
                lifted.accept(second,1300);
                check("Front 182 px · Side 118 px".equals(lifted.accept(second,1900)));
            }
            stage="cancel";
            t.close();
            check("Wall unconfirmed".equals(t.wallStatus()));
            check(t.progress().isEmpty());
            check(t.sample(blank,600,800,0,700,()->true)==null && !t.turning());
            out.putString("offline","models, blank, wall, separated/merged arms, front locked, floor noise, raised hands, side deadline, side auto-finish, cancel passed");
        } catch(Throwable failure) {
            out.putString("failure",stage);
            out.putString("type",failure.getClass().getSimpleName());
            finish(Activity.RESULT_CANCELED,out);
            return;
        }
        finish(Activity.RESULT_OK,out);
    }

    private static Object field(ProbeActivity a,String name) throws ReflectiveOperationException {
        var f=ProbeActivity.class.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(a);
    }

    private static void verifyCleanup(ProbeActivity a) throws ReflectiveOperationException {
        check(!(Boolean)field(a,"running") && field(a,"provider")==null && field(a,"prompt")==null);
        check(((android.widget.TextView)field(a,"messageView")).getText().toString().indexOf("TEST_ONLY")<0);
        check(((android.widget.TextView)field(a,"readingsView")).length()==0);
        check(((android.widget.FrameLayout)field(a,"previewHolder")).getChildCount()==0);
    }

    private void timerStage(String stage) {
        Bundle progress=new Bundle();
        progress.putString("timer_stage",stage);
        sendStatus(1,progress);
    }

    // Exercise the actual result path, without starting a camera or calling the expiry
    // callback. A pause, manual clear or recreation cannot satisfy the expiry signal.
    private void verifyTimer() {
        Bundle out=new Bundle();
        var expired=new java.util.concurrent.CountDownLatch(1);
        long[] start=new long[1], elapsed=new long[1];
        try {
            boolean metric=ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB;
            String pkg=metric?"ai.fashionvision.linkprobe.debug.metriclab":"ai.fashionvision.linkprobe.debug.trial";
            check(pkg.equals(getTargetContext().getPackageName()));
            timerStage("fixture");
            String dummy=metric?BodySection.report(section(false),section(true)):"TEST_ONLY";
            var intent=new android.content.Intent(getTargetContext(),ProbeActivity.class)
                    .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK);
            timerStage("launch");
            var a=(ProbeActivity)startActivitySync(intent);
            try {
                timerStage("activity started");
                waitForIdleSync();
                // Idle can precede the first focus callback on a cold start.
                // Wait only before the clock starts. A lost focus at expiry fails.
                var focused=new java.util.concurrent.atomic.AtomicBoolean();
                for(int attempt=0;attempt<30 && !focused.get();attempt++) {
                    runOnMainSync(()->focused.set(a.hasWindowFocus()));
                    if(!focused.get()) SystemClock.sleep(100);
                }
                runOnMainSync(()->{
                    try {
                        verifyCleanup(a);
                        check(a.hasWindowFocus());
                        var msg=(android.widget.TextView)field(a,"messageView");
                        var mode=ProbeActivity.class.getDeclaredField("mode");
                        mode.setAccessible(true);
                        mode.set(a,metric?ProbeActivity.Mode.BODY:ProbeActivity.Mode.REAR);
                        var stop=ProbeActivity.class.getDeclaredMethod("stop",String.class,String.class,String.class);
                        stop.setAccessible(true);
                        msg.addTextChangedListener(new android.text.TextWatcher(){
                            public void beforeTextChanged(CharSequence s,int p,int n,int m) {}
                            public void afterTextChanged(android.text.Editable s) {}
                            public void onTextChanged(CharSequence s,int p,int n,int m) {
                                if("Result cleared automatically.".contentEquals(s)) {
                                    elapsed[0]=SystemClock.uptimeMillis()-start[0];
                                    expired.countDown();
                                }
                            }
                        });
                        start[0]=SystemClock.uptimeMillis();
                        stop.invoke(a,"Camera off",dummy,"Result");
                        check(msg.getText().toString().contains(dummy));
                        // Hold only this synthetic test window awake. No system setting change.
                        a.getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                    } catch(Throwable e) { out.putString("failure","setup "+e.getClass().getSimpleName()); }
                });
                if(!out.containsKey("failure")) {
                    timerStage("result visible");
                    check(expired.await(65,java.util.concurrent.TimeUnit.SECONDS));
                    timerStage("automatic expiry observed");
                    runOnMainSync(()->{
                        try {
                            verifyCleanup(a);
                            check(a.hasWindowFocus());
                            check("Idle".contentEquals(((android.widget.TextView)field(a,"stateView")).getText()));
                            check("Result cleared automatically.".contentEquals(
                                    ((android.widget.TextView)field(a,"messageView")).getText()));
                            out.putLong("timer_ms",elapsed[0]);
                            check(elapsed[0]>=60000 && elapsed[0]<=61000);
                            out.putString("privacy","automatic synthetic expiry passed");
                        } catch(Throwable e) { out.putString("failure","expiry "+e.getClass().getSimpleName()); }
                    });
                }
            } finally { runOnMainSync(a::finish); }
        } catch(Throwable e) { out.putString("failure",e.getClass().getSimpleName()); }
        finish(out.containsKey("privacy") && !out.containsKey("failure")?
                Activity.RESULT_OK:Activity.RESULT_CANCELED,out);
    }

    private void verifyPrivacy() {
        Bundle out=new Bundle();
        try {
            var intent=new android.content.Intent(getTargetContext(),ProbeActivity.class)
                    .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK);
            var a=(ProbeActivity)startActivitySync(intent);
            waitForIdleSync();
            runOnMainSync(()->{
                try {
                    check((a.getWindow().getAttributes().flags & android.view.WindowManager.LayoutParams.FLAG_SECURE)!=0);
                    verifyCleanup(a);
                    var message=(android.widget.TextView)field(a,"messageView");
                    var readings=(android.widget.TextView)field(a,"readingsView");
                    var button=(android.widget.Button)field(a,
                            ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB?"bodyButton":"rearButton");
                    button.performClick();
                    var prompt=(android.app.AlertDialog)field(a,"prompt");
                    check(prompt.isShowing() && !(Boolean)field(a,"running"));
                    if(ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB
                            && ai.fashionvision.linkprobe.BuildConfig.STATION.isEmpty()) {
                        var positive=prompt.getButton(android.content.DialogInterface.BUTTON_POSITIVE);
                        check(positive==null || positive.getVisibility()!=android.view.View.VISIBLE);
                        check(a.checkSelfPermission(android.Manifest.permission.CAMERA)
                                ==android.content.pm.PackageManager.PERMISSION_DENIED);
                        out.putString("station","no camera permission or start action");
                    }
                    callActivityOnPause(a);
                    check(!prompt.isShowing());
                    callActivityOnResume(a);
                    verifyCleanup(a);
                    message.setText("TEST_ONLY");
                    readings.setText("TEST_ONLY");
                    callActivityOnPause(a);
                    callActivityOnResume(a);
                    verifyCleanup(a);
                    message.setText("TEST_ONLY");
                    ((Runnable)field(a,"expireResult")).run();
                    verifyCleanup(a);
                    message.setText("TEST_ONLY");
                    ((android.widget.Button)field(a,"stopButton")).performClick();
                    verifyCleanup(a);
                    out.putString("privacy","secure, prompt pause, resume idle, clear and expiry callback passed");
                } catch(Throwable e) {
                    out.putString("failure",e.getClass().getSimpleName());
                } finally { a.finish(); }
            });
            waitForIdleSync();
        } catch(Throwable e) { out.putString("failure",e.getClass().getSimpleName()); }
        finish(out.containsKey("privacy")?Activity.RESULT_OK:Activity.RESULT_CANCELED,out);
    }

    // Known metric cross-sections in a generated mask. No activity, sensor or user inputs.
    private static BodySection.View section(boolean side) {
        var p=syntheticPose(side);
        byte[] rgb=new byte[600*800*3];
        try {
            for(int y=60;y<740;y++) {
                int width=y<305 ? (side?125:166) : (side?110:150);
                int start=y*600+300-width/2;
                Arrays.fill(p.mask,y*600,(y+1)*600,0f);
                Arrays.fill(p.mask,start,start+width,1f);
                Arrays.fill(rgb,3*start,3*(start+width),(byte)200);
            }
            for(int row:new int[]{100,350,600,270,340}) {
                boolean ref=row==100 || row==350 || row==600;
                int centre=ref?60:300;
                for(int y=row-6;y<=row+6;y++) for(int x=centre-6;x<=centre+6;x++) {
                    int offset=3*(600*y+x);
                    rgb[offset]=rgb[offset+2]=(byte)(ref?230:10);
                    rgb[offset+1]=(byte)(ref?10:230);
                }
            }
            var s=FieldTrial.readScale(rgb,600,800,false);
            var v=BodySection.read(rgb,p,600,800,s,side);
            check(v.marked() && Math.abs(v.upper().mm()-(side?250:332))<.01
                    && Math.abs(v.waist().mm()-(side?220:300))<.01);
            return v;
        } finally { Arrays.fill(rgb,(byte)0); Arrays.fill(p.mask,0f); }
    }

    private void verifySections() {
        Bundle out=new Bundle();
        try(FieldTrial t=new FieldTrial(false,null,null)) {
            var f=section(false); var s=section(true);
            check(t.acceptView(f,100)==null && t.acceptView(f,700)==null && t.turning());
            check(t.acceptView(s,1400)==null);
            String result=t.acceptView(s,2100);
            check(result.startsWith("Marked") && !t.turning() && t.progress().isEmpty());
            if(ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB)
                check(result.contains("IM33 shirt M") && result.contains("IM26 trousers M"));
            out.putString("synthetic_sections",result);
        } catch(Throwable e) {out.putString("failure",e.getClass().getSimpleName());}
        finish(out.containsKey("synthetic_sections")?Activity.RESULT_OK:Activity.RESULT_CANCELED,out);
    }

    // Keep only the generated torso artwork, with a portrait border. All
    // landmarks and masks must come from the installed models, not fixtures.
    private byte[] metricFrame(boolean side) throws Exception {
        byte[] src=pixels(side?"side.png":"front.png",960);
        byte[] frame=new byte[800*960*3];
        Arrays.fill(frame,(byte)238);
        for(int y=80;y<880;y++)
            System.arraycopy(src,(y*960+160)*3,frame,(y*800+80)*3,720*3);
        Arrays.fill(src,(byte)0);
        if(autoFrames) {
            // Generate a smooth waist minimum on the otherwise flat test
            // torso. No row number or pose data is supplied to the detector.
            for(int dy=-22;dy<=22;dy++) {
                int cut=Math.max(0,6-(int)Math.round(dy*dy/81.0));
                int radius=side?44:68;
                int i=(430+dy)*800+420;
                Arrays.fill(frame,3*(i-radius),3*(i-radius+cut),(byte)238);
                Arrays.fill(frame,3*(i+radius-cut),3*(i+radius),(byte)238);
            }
        }
        for(int row:new int[]{180,400,620,360,430}) {
            boolean ref=row==180 || row==400 || row==620;
            if(!ref && autoFrames) continue;
            int centre=ref?50:420;
            for(int y=row-6;y<=row+6;y++) for(int x=centre-6;x<=centre+6;x++) {
                int offset=3*(800*y+x);
                frame[offset]=frame[offset+2]=(byte)(ref?230:10);
                frame[offset+1]=(byte)(ref?10:230);
            }
        }
        return frame;
    }

    private void verifyMetricFrames() {
        Bundle out=new Bundle();
        long start=SystemClock.elapsedRealtime();
        String stage="open";
        try(EmptySession open=EmptySession.open(getTargetContext().getAssets(),false,false,true)) {
            check(ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB);
            FieldTrial t=open.field();
            // Synthetic co-planar geometry for this generated-input test only.
            if(autoFrames) t.useStation(StationScale.parse("2000,2000,1,1,500"));
            stage="missing reference";
            byte[] missing=metricFrame(false);
            Arrays.fill(missing,3*170*800,3*190*800,(byte)238);
            try {
                check(t.sample(missing,800,960,0,10,()->true)==null);
                check(t.hint.startsWith("Show three pink") && "FRONT 0/2".equals(t.progress()));
            } finally { Arrays.fill(missing,(byte)0); }
            for(int i=0;i<4;i++) {
                byte[] frame=metricFrame(i>=2);
                try {
                    stage="frame "+i;
                    String result=t.sample(frame,800,960,0,100+i*600L,()->true);
                    stage+=" "+t.hint;
                    if(i<3) check(result==null && t.turning()==(i>0));
                    else {
                        check(result!=null && result.startsWith(autoFrames?"Station-Auto":"Marked") && t.progress().isEmpty());
                        out.putString("generated_pair",result);
                        if(autoFrames) check(result.contains("IM33 shirt M") && result.contains("IM26 trousers S"));
                        else check(result.contains("IM33 shirt M") && result.contains("IM26 trousers —"));
                    }
                } finally { Arrays.fill(frame,(byte)0); }
            }
            out.putLong("elapsed_ms",SystemClock.elapsedRealtime()-start);
        } catch(Throwable e) {
            out.putString("failure",stage+" "+e.getClass().getSimpleName());
        }
        finish(out.containsKey("failure")?Activity.RESULT_CANCELED:Activity.RESULT_OK,out);
    }

    @Override public void onStart() {
        if(metricFrames) { verifyMetricFrames(); return; }
        if(timedPrivacy) { verifyTimer(); return; }
        if(sections) { verifySections(); return; }
        if(privacy) { verifyPrivacy(); return; }
        if(outline) { replayOutline(); return; }
        if(objects) { replayObjects(); return; }
        Bundle out=new Bundle();
        String stage="session";
        try(EmptySession open=EmptySession.open(getTargetContext().getAssets(),true)) {
            stage="boards";
            byte[] front=pixels("front.png",960), side=pixels("side.png",960);
            DisplayBoard display=open.display();
            stage="negative";
            byte[] missing=front.clone();
            Arrays.fill(missing,0,960*3*75,(byte)255);
            check(display.sample(missing,960,960,0,100,()->true)==null);
            check(display.hint.startsWith("Show all four"));
            check(display.sample(side,960,960,0,700,()->true)==null);
            check(display.hint.startsWith("Show front first"));
            check(display.sample(front,960,960,0,1300,()->false)==null);
            stage="first front";
            long t=SystemClock.elapsedRealtime();
            check(display.sample(front,960,960,0,1900,()->true)==null);
            stage=display.hint;
            check(display.hint.startsWith("Hold front"));
            stage="second front";
            check(display.sample(front,960,960,0,2500,()->true)==null);
            stage=display.hint;
            check(display.hint.startsWith("Front held"));
            stage="side";
            check(display.sample(side,960,960,0,3100,()->true)==null);
            Torso.Result r=display.sample(side,960,960,0,3700,()->true);
            stage=display.hint;
            check(r!=null);
            out.putLong("four_frames_ms",SystemClock.elapsedRealtime()-t);
            out.putDouble("front",r.width());
            out.putDouble("side",r.depth());
            out.putInt("row",r.row());
            stage="parity";
            check(Math.abs(r.width()-152)<=.4 && Math.abs(r.depth()-104)<=.4 && r.row()==280);
            out.putString("synthetic","pass");
        } catch(Throwable failure) {
            out.putString("failure",stage);
            out.putString("type",failure.getClass().getSimpleName());
            if (failure.getStackTrace().length>0) out.putInt("line",failure.getStackTrace()[0].getLineNumber());
            finish(Activity.RESULT_CANCELED,out);
            return;
        }
        finish(Activity.RESULT_OK,out);
    }
}
