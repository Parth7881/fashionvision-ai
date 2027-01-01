package ai.fashionvision.depthprobe;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import com.google.ar.core.exceptions.CameraNotAvailableException;
import com.google.ar.core.exceptions.UnavailableException;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicBoolean;

/** Foreground-only supervised engineering build. Permission callbacks never start capture. */
@SuppressLint("SetTextI18n")
public final class SectionActivity extends Activity {
    private ImageView preview;
    private TextView status;
    private Button wall,body,stop;
    private volatile Object token;
    private boolean busy;
    private final Runnable clear=()->reset("Idle");
    private final Runnable timeout=()->{
        // Preserve just the last rejection hint. Never preserve a preview or late success.
        preview.setImageDrawable(null);
        preview.setKeepScreenOn(false);
        status.setText("Time limit · stopping\n"+status.getText());
    };
    private static final String POLICY="Rear camera · local inference · no saved images or sizes. "
            +"AR services may collect diagnostics. Private setting only.\n"
            +"Body · consenting adult, fitted clothes, elbows up. Turn only on SIDE. 60 s max.\n"
            +"Wall · empty flat wall measured at 204 cm, camera square to wall. 15 s max.";

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad=(int)(16*getResources().getDisplayMetrics().density);
        root.setPadding(pad,pad,pad,pad);
        root.setOnApplyWindowInsetsListener((v,insets)->{
            android.graphics.Rect r=new android.graphics.Rect();
            v.getWindowVisibleDisplayFrame(r);
            v.setPadding(pad,pad+r.top,pad,pad+Math.max(0,v.getRootView().getHeight()-r.bottom));
            return insets;
        });
        TextView policy=new TextView(this);
        policy.setText(POLICY);
        root.addView(policy);
        preview=new ImageView(this);
        preview.setBackgroundColor(Color.BLACK);
        preview.setScaleType(ImageView.ScaleType.FIT_CENTER);
        preview.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        root.addView(preview,new LinearLayout.LayoutParams(-1,0,1));
        status=new TextView(this);
        status.setTextSize(17);
        status.setMinLines(3);
        status.setSaveEnabled(false);
        root.addView(status);
        body=button(root,"I agree · start body check",v->start(false));
        wall=button(root,"Start empty wall check",v->start(true));
        stop=button(root,"Stop and clear",v->reset(busy?"Stopping":"Idle"));
        setContentView(root);
        reset("Idle");
    }

    private Button button(LinearLayout root,String title,View.OnClickListener action) {
        Button b=new Button(this);
        b.setText(title);
        b.setFilterTouchesWhenObscured(true);
        b.setOnClickListener(action);
        root.addView(b);
        return b;
    }

    private void reset(String message) {
        token=null;
        status.removeCallbacks(clear);
        status.removeCallbacks(timeout);
        preview.setImageDrawable(null);
        preview.setKeepScreenOn(false);
        status.setText(message);
        body.setEnabled(!busy);
        wall.setEnabled(!busy);
        stop.setEnabled(!"Idle".equals(message));
    }

    @SuppressWarnings("deprecation")
    private void start(boolean control) {
        if(busy || !hasWindowFocus()) return;
        reset("Idle");
        if(checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.CAMERA},7);
            return;
        }
        int rotation=getWindowManager().getDefaultDisplay().getRotation();
        int width=getWindow().getDecorView().getWidth(),height=getWindow().getDecorView().getHeight();
        Object id=new Object();
        busy=true;
        reset("Starting · hold phone still");
        preview.setKeepScreenOn(true);
        token=id;
        long limit=control?15_000L:60_000L;
        long until=SystemClock.elapsedRealtime()+limit;
        status.postDelayed(timeout,limit);
        var listener=new SectionCapture.Listener() {
            final AtomicBoolean pending=new AtomicBoolean();
            public boolean active() { return token==id; }
            public void show(String text,byte[] rgb,int w,int h) {
                if(!active() || !pending.compareAndSet(false,true)) return;
                int step=Math.max(1,(h+319)/320), cols=w/step, rows=h/step;
                int[] pixels=new int[cols*rows];
                for(int i=0;i<pixels.length;i++) {
                    int k=3*step*((i/cols)*w+i%cols);
                    pixels[i]=Color.rgb(rgb[k]&255,rgb[k+1]&255,rgb[k+2]&255);
                }
                runOnUiThread(()->{
                    try {
                        if(active() && SystemClock.elapsedRealtime()<until) {
                            preview.setImageBitmap(Bitmap.createBitmap(pixels,cols,rows,Bitmap.Config.ARGB_8888));
                            status.setText(text);
                        }
                    } finally { Arrays.fill(pixels,0); pending.set(false); }
                });
            }
        };
        new Thread(()->{
            String result;
            try {
                result=new SectionCapture(listener,control,until)
                        .start(getApplicationContext(),rotation,width,height);
            } catch(UnavailableException | LinkageError unsupported) {
                result="AR services or local model unavailable";
            } catch(CameraNotAvailableException | SecurityException unavailable) {
                result="Camera unavailable";
            } catch(IllegalArgumentException geometry) {
                result="Unsupported image geometry · discarded";
            } catch(Exception failed) {
                result="Stream or model interrupted · discarded";
            }
            String summary=result;
            runOnUiThread(()->{
                busy=false;
                if(isDestroyed()) return;
                if(token!=id) { reset("Idle"); return; }
                reset(SystemClock.elapsedRealtime()>=until?"Timed out · discarded\n"+status.getText():summary);
                status.postDelayed(clear,60_000L);
            });
        },"section-check").start();
    }

    @Override protected void onPause() { reset("Idle"); super.onPause(); }
}
