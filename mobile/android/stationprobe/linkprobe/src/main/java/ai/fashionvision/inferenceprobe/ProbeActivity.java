package ai.fashionvision.inferenceprobe;

import android.Manifest;
import android.content.pm.PackageManager;
import android.content.res.AssetManager;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.CaptureResult;
import android.hardware.camera2.TotalCaptureResult;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Size;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import androidx.activity.ComponentActivity;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.camera.core.CameraSelector;
import androidx.camera.core.ImageAnalysis;
import androidx.camera.core.ImageProxy;
import androidx.camera.core.Preview;
import androidx.camera.core.resolutionselector.AspectRatioStrategy;
import androidx.camera.core.resolutionselector.ResolutionSelector;
import androidx.camera.core.resolutionselector.ResolutionStrategy;
import androidx.camera.lifecycle.ProcessCameraProvider;
import androidx.camera.view.PreviewView;
import androidx.core.content.ContextCompat;

import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

/**
 * Empty-scene and synthetic display diagnostics.
 *
 * Step 1: EmptySession.open runs the fixed bundled fixture through FrameRgb and both networks
 * (known positive). Step 2: rear-camera frames go through the detector only; the landmark stage
 * is guarded inside EmptySession and must never run. Only "no detection" may return.
 * In board mode only, registered synthetic views can produce pixel spans.
 * No storage, network, real camera sizing or store output.
 */
public final class ProbeActivity extends ComponentActivity {
    private static final boolean METRIC=ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB;
    private static final boolean PAIRED=METRIC && ai.fashionvision.linkprobe.BuildConfig.STATION.startsWith("P");
    private static final boolean TRIAL=ai.fashionvision.linkprobe.BuildConfig.SUPERVISED_TRIAL;
    private static final long RESULT_MS=60_000L;

    private static final int BG = 0xFFFFFFFF;
    private static final int INK = 0xFF101010;
    private static final int PAPER = 0xFFEAE7E3;
    private static final int ON_DARK = 0xFFFFFFFF;
    private static final int CONTROL_ON = 0xFF101010;
    private static final int CONTROL_OFF = 0xFF6A6A6A;

    private static final long DEADLINE_MS = 60_000L;
    private static final long STALL_MS = 5_000L;
    private static final long WATCH_MS = 1_000L;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private final RunGate gate = new RunGate();
    private final AtomicReference<EmptySession> session = new AtomicReference<>();
    private final AtomicLong lastFrameAt = new AtomicLong();
    private final AtomicLong seen = new AtomicLong();
    private final AtomicLong done = new AtomicLong();

    private TextView stateView;
    private TextView messageView;
    private TextView readingsView;
    private Button startButton;
    private Button boardButton;
    enum Mode {
        WALL, BOARD, OBJECT, BODY, OUTLINE, REAR;

        boolean outline() { return this==OUTLINE || this==REAR; }
        boolean frontLens() { return this==OUTLINE; }
        boolean allowed(boolean trial,boolean metric) {
            if(metric) return trial && this==BODY;
            return trial ? outline() : !outline() && this!=BODY;
        }

        String title(String state, String cause) {
            if ("Idle".equals(state)) return state;
            if(this==BODY) return "Result".equals(cause) ? "Estimate only" : "No measurement";
            if(outline() && ("Stop".equals(cause) || "Pause".equals(cause))) return "Check cleared";
            if(outline()) return "Result".equals(cause) ? "Both views detected" : "No complete pair";
            if (this == OBJECT)
                return "Result".equals(cause) ? "Object length (mm)" : "Object · no reading";
            if (!"Camera off".equals(state)) return state;
            if (this == BOARD)
                return "Timeout".equals(cause) ? "Board · no pair" : "Board · pixel check";
            return this == WALL ? "Wall · check ended" : "Check ended";
        }
    }
    private ScrollView scroll;
    private Mode mode;
    private Button objectButton,bodyButton,rearButton;
    private TextView closureView;
    private Closure closure;
    private boolean boardMode;
    private Button stopButton;
    private FrameLayout previewHolder;

    private ExecutorService worker;
    private ProcessCameraProvider provider;
    private Preview preview;
    private ImageAnalysis analysis;
    private OpticsWindow optics;
    private boolean running;
    private final Runnable expireResult=()->{
        if(!running) setState("Idle","Result cleared automatically.");
    };
    private long startedAt;

    private final ActivityResultLauncher<String> permission =
            registerForActivityResult(new ActivityResultContracts.RequestPermission(), granted -> {
                if (granted) {
                    setState("Camera off", "Choose a check again when ready.");
                } else {
                    setState("Camera off", "Access denied. Use manual fitting in the store app.");
                }
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE,
                WindowManager.LayoutParams.FLAG_SECURE);
        setContentView(buildUi());
        setState("Camera off", "Choose a check or skip and use manual fitting.");
        updateControls();
    }

    // ---------------------------------------------------------------- user interface

    private View buildUi() {
        int pad = dp(20);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);

        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(pad, pad, pad, 0);

        content.addView(label(METRIC ? "Measurement lab" : TRIAL
                ? "Outline check" : "Link Probe", 22f, true, false));
        // Keep the live preview anchored as the guidance changes length.
        previewHolder = new FrameLayout(this);
        previewHolder.setBackgroundColor(PAPER);
        previewHolder.setVisibility(View.GONE);
        LinearLayout.LayoutParams holderParams = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(180));
        holderParams.topMargin = dp(12);
        content.addView(previewHolder, holderParams);
        stateView = label("", 17f, true, false);
        content.addView(stateView);
        messageView = label("", 18f, true, false);
        content.addView(messageView);
        closureView=label("",14f,false,false);
        content.addView(closureView);
        boolean trial=ai.fashionvision.linkprobe.BuildConfig.SUPERVISED_TRIAL;
        content.addView(label(PAIRED
                ? "Two references · Pink on the wall, green at torso depth. Hold elbows up. Estimates only. No sizes."
                : METRIC
                ? "FRONT then SIDE · Stay on the surveyed line. Hold elbows up. Trial sizes appear automatically after both views. No verified fit or stock."
                : trial
                ? "FRONT · Feet apart, elbows at shoulder level, hands up.\nOn SIDE turn 90° in place. Keep elbows level and fingers in frame.\nGold strips left · fixed phone · pixels only · 60 s max"
                : "No people or private items. On device only. No images saved. Leave to clear results.",
                15f,false,false));
        if(!trial) content.addView(label("Object = 3 pink + 4 green squares. Board = front then side (40 s). Wall = empty scene (8 s).",14f,false,false));

        objectButton=button("Object · 30 s",v->confirm(Mode.OBJECT));
        objectButton.setBackgroundColor(0xff155c62);
        content.addView(objectButton);
        if(METRIC) {
            bodyButton=button(PAIRED?"Check reference correction":"Measure & suggest sizes",v->confirm(Mode.BODY));
            content.addView(bodyButton);
        } else if(trial) {
            rearButton=button("Rear camera · Wall + body",v->confirm(Mode.REAR));
            rearButton.setBackgroundColor(0xff155c62);
            content.addView(rearButton);
            bodyButton=button("Front camera · Body only",v->confirm(Mode.OUTLINE));
            bodyButton.setBackgroundColor(0xff623570);
            content.addView(bodyButton);
        }
        readingsView = label("", 15f, false, true);
        content.addView(readingsView);

        scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.addView(content, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        root.addView(scroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(pad, dp(12), pad, pad);
        boardButton = button("Board test", v -> start(Mode.BOARD));
        boardButton.setBackgroundColor(0xff155c62);
        row.addView(boardButton,new LinearLayout.LayoutParams(0,dp(54),1.3f));
        startButton = button("Wall", v -> start(Mode.WALL));
        stopButton = button("Skip", v -> stop("Camera off",
                "Readings cleared. Use manual fitting in the store app.","Stop"));
        LinearLayout.LayoutParams left = new LinearLayout.LayoutParams(0, dp(54), 1f);
        left.rightMargin = dp(10);
        row.addView(startButton, left);
        row.addView(stopButton, new LinearLayout.LayoutParams(0, dp(54), 1f));
        root.addView(row, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        // Edge-to-edge: pad the root once for system bars plus cutout, with absolute padding so
        // repeat dispatches cannot accumulate, then stop dispatch so no child pads a second time.
        // Where the decor already fits system windows (older devices) these insets arrive as zero.
        androidx.core.view.ViewCompat.setOnApplyWindowInsetsListener(root, (view, windowInsets) -> {
            androidx.core.graphics.Insets bars = windowInsets.getInsets(
                    androidx.core.view.WindowInsetsCompat.Type.systemBars()
                            | androidx.core.view.WindowInsetsCompat.Type.displayCutout());
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return androidx.core.view.WindowInsetsCompat.CONSUMED;
        });
        return root;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private TextView label(String text, float sizeSp, boolean bold, boolean mono) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextColor(INK);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, sizeSp);
        if (bold) {
            view.setTypeface(mono ? Typeface.MONOSPACE : null, Typeface.BOLD);
        } else if (mono) {
            view.setTypeface(Typeface.MONOSPACE);
        }
        view.setPadding(0, dp(6), 0, 0);
        return view;
    }

    private Button button(String text, View.OnClickListener listener) {
        Button view = new Button(this);
        view.setText(text);
        view.setAllCaps(false);
        view.setGravity(Gravity.CENTER);
        view.setMinHeight(dp(48));
        view.setTextColor(ON_DARK);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17f);
        view.setOnClickListener(listener);
        return view;
    }

    private void updateControls() {
        boolean trial=ai.fashionvision.linkprobe.BuildConfig.SUPERVISED_TRIAL;
        objectButton.setVisibility(running || trial?View.GONE:View.VISIBLE);
        if(bodyButton!=null) bodyButton.setVisibility(running?View.GONE:View.VISIBLE);
        if(rearButton!=null) rearButton.setVisibility(running?View.GONE:View.VISIBLE);
        for (Button b : new Button[]{objectButton,bodyButton,rearButton,boardButton,startButton}) {
            if(b!=null) b.setEnabled(closure==null || !closure.stopping);
        }
        boardButton.setVisibility(running || trial ? View.GONE : View.VISIBLE);
        startButton.setVisibility(running || trial ? View.GONE : View.VISIBLE);
        startButton.setBackgroundColor(CONTROL_ON);
        stopButton.setText(trial ? (running ? "Cancel and clear" : "Clear") : (running ? "Stop now" : "Skip"));
        stopButton.setBackgroundColor(running ? CONTROL_ON : CONTROL_OFF);
    }

    private void setState(String state, String message) {
        stateView.setText(state);
        messageView.setText(message);
    }

    private void render(long frames, long checks, int clockwise, long latencyMs) {
        readingsView.setText(String.format(Locale.ROOT,
                "frames seen  %d\nchecks done  %d\nrotation     %d deg clockwise\n"
                        + "last check   %d ms\nelapsed      %d s",
                frames, checks, clockwise, latencyMs,
                (SystemClock.elapsedRealtime() - startedAt) / 1000L));
    }

    // ---------------------------------------------------------------- session control

    private android.app.AlertDialog prompt;
    private void confirm(Mode requested) {
        if(running || prompt!=null || !requested.allowed(TRIAL,METRIC)) return;
        if(TRIAL) clearResult();
        boolean body=requested==Mode.BODY || requested.outline();
        String instructions="Portrait, fixed phone. Left: 3 pink marks 50 cm apart, "
                +(requested==Mode.BODY?"at the surveyed reference plane. ":"same depth as target. ")
                +(body ? "Approved adult trial only. One consenting adult, fully clothed. "
                +"Front then side, arms clear. "+(PAIRED?"No marks on clothing. Keep bystanders out. Estimates only, no size recommendation. ":"Optional green chest and waist marks. ")
                +"Pose, outline and estimated measurements processed here. No recording or upload. "
                +"Cancel or leave to clear. Manual fitting is available. 60 s maximum."
                :"Right: flat upright object. Mark both ends in green, at least 65 cm apart. Add two green marks, each 28 cm inward from its nearest end. Measure centre to centre. No people. 30 s maximum.");
        if(requested.outline()) instructions="Voluntary check for one adult (18+) only. Stay fully clothed. "
                +"Keep others and mirrors outside the frame. "
                +(requested.frontLens()?"The front camera processes pose and outline ":"The rear camera checks wall marks, pose and outline ")
                +"on this phone for up to 60 seconds. No recording or upload. Results show pixels only. "
                +"Cancel or leave to clear. You can use manual fitting.";
        if(body) instructions+=" Results clear after 60 seconds.";
        boolean available=true;
        if(requested==Mode.BODY) {
            try {
                var station=StationScale.parseLab(ai.fashionvision.linkprobe.BuildConfig.STATION);
                if(station.paired()) {
                    instructions=station.setup+" "+instructions;
                } else instructions=station.setup+" Check both levels, fixed optics and alignment. "+instructions
                        +" Keep bystanders out of frame. Raise both elbows to shoulder level. This phone automatically compares chest and waist estimates with the installed charts. Trial suggestions only. No verified fit or stock.";
            } catch(FieldTrial.Retry invalid) {
                available=false;
                instructions=invalid.getMessage()+". Camera off. Use manual fitting.";
            }
        }
        prompt=new android.app.AlertDialog.Builder(this)
                .setTitle(!available?"Station unavailable":body?"Consent for this trial":"Object setup")
                .setMessage(instructions)
                .setNegativeButton("Cancel",null)
                .setPositiveButton(!available?null:body?"I consent and start":"Start object check",(d,which)->{
                    if(prompt==d) { prompt=null; start(requested); }
                })
                .setOnDismissListener(d->{ if(prompt==d) prompt=null; }).create();
        prompt.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        prompt.show();
    }

    private void start(Mode requested) {
        if(closure!=null && closure.stopping) return;
        if(!requested.allowed(TRIAL,METRIC)) return;
        if(requested==Mode.BODY) {
            try { StationScale.parseLab(ai.fashionvision.linkprobe.BuildConfig.STATION); }
            catch(FieldTrial.Retry invalid) {
                setState("Camera off",invalid.getMessage()+". Use manual fitting.");
                return;
            }
        }
        boolean boardOnly=requested==Mode.BOARD;
        if (running || !getLifecycle().getCurrentState().isAtLeast(androidx.lifecycle.Lifecycle.State.RESUMED)) {
            return;
        }
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA)
                != PackageManager.PERMISSION_GRANTED) {
            setState("Idle", "Camera permission is needed for the live step. Answer the system prompt,"
                    + " then press Start again.");
            permission.launch(Manifest.permission.CAMERA);
            return;
        }

        final long id = gate.start();
        scroll.scrollTo(0, 0);
        mode=requested;
        ui.removeCallbacks(expireResult);
        if(TRIAL) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        closureView.setText("");
        boardMode = boardOnly;
        running = true;
        startedAt = SystemClock.elapsedRealtime();
        lastFrameAt.set(startedAt);
        seen.set(0L);
        done.set(0L);
        readingsView.setText("no frames yet");
        setState("Self-test", "Step 1 of 2: checking the bundled fixture through both networks."
                + " The camera is not open yet.");
        updateControls();

        final AssetManager assets = getAssets();
        worker().execute(() -> openSession(id, assets, requested));
        ui.postDelayed(() -> {
            if (gate.active(id)) {
                stop("Camera off", requested.outline() ? "Time up · "+stateView.getText()+" · "+messageView.getText()
                        : boardOnly ? "No stable pair. " + messageView.getText()
                        + "\nUse manual fitting." : requested==Mode.WALL ? "Wall check ended." :
                        "No stable measurement. " + messageView.getText(),"Timeout");
            }
        }, boardOnly ? 40000L : requested==Mode.WALL ? 8000L : requested==Mode.OBJECT ? 30000L : DEADLINE_MS);
    }

    /** Runs on the single worker thread. Fails closed and never leaves a session open. */
    private void openSession(final long id, AssetManager assets, Mode requested) {
        EmptySession opened=null;
        if (!gate.active(id)) {
            return;
        }
        try {
            opened = EmptySession.open(assets,requested==Mode.BOARD,requested==Mode.OBJECT,
                    requested==Mode.BODY || requested.outline(),requested.outline());
            if(requested==Mode.REAR) opened.field().checkWall();
            if(requested==Mode.BODY)
                opened.field().useStation(StationScale.parseLab(ai.fashionvision.linkprobe.BuildConfig.STATION));
        } catch (Throwable t) {
            if(opened!=null) closeQuietly(opened);
            final String name = t.getClass().getSimpleName();
            ui.post(() -> {
                if (gate.active(id)) {
                    stop("Stopped", "Self-test failed (" + name + "). The camera was not opened."
                            + " Press Start to try again.");
                }
            });
            return;
        }
        if (!gate.active(id)) {
            closeQuietly(opened);
            return;
        }
        session.set(opened);
        if (!gate.active(id)) {
            closeQuietly(session.getAndSet(null));
            return;
        }
        ui.post(() -> {
            if (gate.active(id)) {
                setState("Self-test passed", requested.frontLens()?"Opening front camera":"Step 1 of 2 passed on the fixture. Opening the rear camera.");
                openCamera(id);
            }
        });
    }

    private void openCamera(final long id) {
        final var future = ProcessCameraProvider.getInstance(this);
        future.addListener(() -> {
            if (!gate.active(id) || isFinishing() || isDestroyed()) {
                return;
            }
            ProcessCameraProvider cameraProvider;
            try {
                cameraProvider = future.get();
            } catch (Throwable t) {
                stop("Stopped", "Camera service unavailable (" + t.getClass().getSimpleName()
                        + "). Press Start to retry.");
                return;
            }
            bind(cameraProvider, id);
        }, ContextCompat.getMainExecutor(this));
    }

    @androidx.annotation.OptIn(markerClass=androidx.camera.camera2.interop.ExperimentalCamera2Interop.class)
    private void observeOptics(ImageAnalysis.Builder builder,OpticsWindow window) {
        new androidx.camera.camera2.interop.Camera2Interop.Extender<>(builder)
                .setSessionCaptureCallback(new CameraCaptureSession.CaptureCallback() {
            @Override public void onCaptureCompleted(CameraCaptureSession session,CaptureRequest request,
                                                     TotalCaptureResult result) {
                Long timestamp=result.get(CaptureResult.SENSOR_TIMESTAMP);
                Rect crop=result.get(CaptureResult.SCALER_CROP_REGION);
                window.capture(timestamp==null?0:timestamp,new OpticsWindow.Config(
                        Build.VERSION.SDK_INT>=30?result.get(CaptureResult.CONTROL_ZOOM_RATIO):null,
                        result.get(CaptureResult.LENS_FOCUS_DISTANCE),
                        result.get(CaptureResult.LENS_FOCAL_LENGTH),
                        crop==null || crop.isEmpty()?null:crop.flattenToString(),
                        Build.VERSION.SDK_INT>=28?result.get(CaptureResult.DISTORTION_CORRECTION_MODE):null,
                        Build.VERSION.SDK_INT>=29?result.get(CaptureResult.LOGICAL_MULTI_CAMERA_ACTIVE_PHYSICAL_ID):null));
            }
        });
    }

    private void bind(ProcessCameraProvider cameraProvider, final long id) {
        if (!gate.active(id)) {
            return;
        }
        PreviewView previewView = new PreviewView(this);
        previewView.setScaleType(PreviewView.ScaleType.FIT_CENTER);
        previewHolder.removeAllViews();
        previewHolder.addView(previewView, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        previewHolder.setVisibility(View.VISIBLE);

        Preview previewCase = new Preview.Builder().build();
        previewCase.setSurfaceProvider(previewView.getSurfaceProvider());

        ResolutionSelector selector = new ResolutionSelector.Builder()
                .setAspectRatioStrategy(AspectRatioStrategy.RATIO_4_3_FALLBACK_AUTO_STRATEGY)
                .setResolutionStrategy(new ResolutionStrategy(boardMode ? new Size(1920,1440) : new Size(1280,960),
                        boardMode ? ResolutionStrategy.FALLBACK_RULE_NONE :
                            ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER))
                .build();
        ImageAnalysis.Builder builder = new ImageAnalysis.Builder()
                .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
                .setResolutionSelector(selector);
        if(mode==Mode.WALL) {
            optics=new OpticsWindow();
            observeOptics(builder,optics);
        }
        ImageAnalysis analysisCase=builder.build();
        analysisCase.setAnalyzer(worker(), new ProbeAnalyzer(id,mode,optics));

        try {
            // Only this probe's own use cases are ever bound or unbound.
            androidx.camera.core.Camera camera=cameraProvider.bindToLifecycle(this,
                    mode.frontLens() ? CameraSelector.DEFAULT_FRONT_CAMERA : CameraSelector.DEFAULT_BACK_CAMERA,
                    previewCase, analysisCase);
            provider=cameraProvider;
            preview=previewCase;
            analysis=analysisCase;
            closure=new Closure(camera.getCameraInfo().getCameraState());
            closure.observe();
        } catch (Throwable t) {
            analysisCase.clearAnalyzer();
            previewCase.setSurfaceProvider(null);
            stop("Stopped", "Could not bind the camera (" + t.getClass().getSimpleName()
                    + "). Press Start to retry.");
            return;
        }

        lastFrameAt.set(SystemClock.elapsedRealtime());
        setState("Running", mode==Mode.OBJECT ? "Hold 3 pink and 4 green marks still" :
                mode==Mode.BODY ? "Face camera with arms clear" : boardMode ? "Show front and all 7 squares" : "Rear camera, detector only, empty scene."
                + " This is not a readiness, pose, depth or fit signal.");
        if(TRIAL) {
            stateView.setTextSize(TypedValue.COMPLEX_UNIT_SP,34f);
            setState("FRONT 0/2","Face camera · elbows at shoulder level, hands up");
        }
        scheduleWatchdog(id);
    }

    private void scheduleWatchdog(final long id) {
        ui.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (!gate.active(id)) {
                    return;
                }
                if (SystemClock.elapsedRealtime() - lastFrameAt.get() > STALL_MS) {
                    stop("Stopped", seen.get() == 0L
                            ? "No camera frames arrived within 5 s. Check the lens cover or another app"
                                    + " holding the camera, then press Start."
                            : "Camera frames stopped for more than 5 s. Press Start to run again.");
                    return;
                }
                ui.postDelayed(this, WATCH_MS);
            }
        }, WATCH_MS);
    }

    // Lifecycle observers would be suspended during Home. Remove this temporary
    // observer on closure, on timeout, and on destruction. Never store a frame.
    private final class Closure implements androidx.lifecycle.Observer<androidx.camera.core.CameraState> {
        final androidx.lifecycle.LiveData<androidx.camera.core.CameraState> source;
        final ReleaseCheck check=new ReleaseCheck();
        final Handler timeout=new Handler(Looper.getMainLooper());
        boolean stopping;
        Closure(androidx.lifecycle.LiveData<androidx.camera.core.CameraState> source) {
            this.source=source;
        }
        void observe() { source.observeForever(this); }
        @Override public void onChanged(androidx.camera.core.CameraState state) {
            if(closure!=this || state==null) return;
            switch(state.getType()) {
                case OPEN -> check.opened();
                case CLOSED -> {
                    String result=check.closed(SystemClock.elapsedRealtime());
                    if(result!=null) finish(result);
                }
                default -> { }
            }
        }
        void stopping(String cause) {
            if(stopping) return;
            stopping=true;
            check.stop(cause,SystemClock.elapsedRealtime());
            closureView.setText("Waiting for camera closure");
            timeout.postDelayed(()->finish("Closure unconfirmed. Check camera indicator."),5000);
        }
        void finish(String result) {
            timeout.removeCallbacksAndMessages(null);
            source.removeObserver(this);
            if(closure!=this) return;
            closure=null;
            closureView.setText("Camera timing only · " + result);
            updateControls();
        }
    }

    /** Main thread only. Invalidates the token first, so stale callbacks can do nothing. */
    private void stop(String state, String message) {
        stop(state,message,"End");
    }

    private void stop(String state,String message,String cause) {
        gate.stop();
        if(optics!=null) {
            String summary=optics.finish();
            if("Timeout".equals(cause)) message=summary;
            optics=null;
        }
        if(closure!=null) closure.stopping(cause);
        running = false;
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        stateView.setTextSize(TypedValue.COMPLEX_UNIT_SP,17f);
        ui.removeCallbacksAndMessages(null);
        releaseCamera();
        previewHolder.removeAllViews();
        previewHolder.setVisibility(View.GONE);
        final EmptySession open = session.getAndSet(null);
        if (open != null) {
            ExecutorService current = worker;
            if (current != null && !current.isShutdown()) {
                current.execute(() -> closeQuietly(open));
            } else {
                closeQuietly(open);
            }
        }
        readingsView.setText("");
        if(mode!=null && mode.outline() && "Result".equals(cause)) {
            setState(mode.title(state,cause),"Front ✓   Side ✓\n"+message+"\nAuto-stop · clears in 60 s or on leaving.");
        } else setState(mode == null ? state : mode.title(state, cause), message);
        if(TRIAL && "Result".equals(cause) && !ui.postDelayed(expireResult,RESULT_MS))
            clearResult();
        scroll.scrollTo(0, 0);
        updateControls();
    }

    private void releaseCamera() {
        if (analysis != null) {
            analysis.clearAnalyzer();
        }
        if (preview != null) {
            preview.setSurfaceProvider(null);
        }
        if (provider != null && preview != null && analysis != null) {
            try {
                provider.unbind(preview, analysis);
            } catch (Throwable ignored) {
                // Teardown is best effort; the lifecycle owner releases anything left.
            }
        }
        preview = null;
        analysis = null;
        provider = null;
    }

    private ExecutorService worker() {
        if (worker == null || worker.isShutdown()) {
            worker = Executors.newSingleThreadExecutor();
        }
        return worker;
    }

    private static void closeQuietly(EmptySession open) {
        if (open == null) {
            return;
        }
        try {
            open.close();
        } catch (Throwable ignored) {
            // Nothing useful to report and nothing to log.
        }
    }

    private void clearResult() {
        ui.removeCallbacks(expireResult);
        readingsView.setText("");
        setState("Idle","Choose a check or use manual fitting.");
    }

    @Override
    protected void onPause() {
        if(prompt!=null) {
            android.app.AlertDialog old=prompt;
            prompt=null;
            old.dismiss();
        }
        if (running) {
            stop("Camera off", "Interrupted. Readings cleared. Use manual fitting.","Pause");
        } else clearResult();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        stop("Idle", "Session closed.");
        if(closure!=null) closure.finish("");
        super.onDestroy();
        ExecutorService current = worker;
        worker = null;
        if (current != null) {
            current.shutdown();
        }
    }

    // ---------------------------------------------------------------- frame path

    /** Runs only on the single worker thread, serialized with session open and close. */
    private final class ProbeAnalyzer implements ImageAnalysis.Analyzer {

        private final long id;
        private boolean halted;

        private final boolean boardOnly;
        private final boolean field;
        private final boolean outline;
        private final OpticsWindow window;
        ProbeAnalyzer(long id,Mode requested,OpticsWindow window) {
            this.window=window;
            this.id = id;
            this.boardOnly = requested==Mode.BOARD;
            outline=requested.outline();
            field=requested==Mode.OBJECT || requested==Mode.BODY || outline;
        }

        @Override
        public void analyze(ImageProxy image) {
            boolean closed = false;
            try {
                if (halted) {
                    return;
                }
                final long now = SystemClock.elapsedRealtime();
                final long frames;
                // Short critical section: start and stop hold the same monitor, so a stale
                // token can never touch the counters or consume the current run's window.
                synchronized (gate) {
                    if (!gate.active(id)) {
                        return;
                    }
                    lastFrameAt.set(now);
                    frames = seen.incrementAndGet();
                    if (!gate.take(id, now)) {
                        return;
                    }
                }
                final EmptySession active;
                synchronized (gate) {
                    if (!gate.active(id)) return;
                    active = session.get();
                }
                if (active == null) {
                    return;
                }
                if (image.getFormat() != android.graphics.PixelFormat.RGBA_8888
                        || image.getPlanes().length != 1) {
                    throw new StopReason.Stop(StopReason.FRAME_FORMAT);
                }
                Rect crop = image.getCropRect();
                ImageProxy.PlaneProxy plane = image.getPlanes()[0];
                final int clockwise = image.getImageInfo().getRotationDegrees();
                int width = crop.width();
                int height = crop.height();
                if(window!=null) window.frame(image.getImageInfo().getTimestamp(),
                        image.getWidth()+"x"+image.getHeight()+"/"+crop.flattenToString()+"/"+clockwise);
                final byte[] rgb;
                try {
                    rgb = FrameRgb.pack(plane.getBuffer(), image.getWidth(), image.getHeight(),
                            plane.getRowStride(), plane.getPixelStride(),
                            crop.left, crop.top, crop.right, crop.bottom, clockwise);
                } catch (RuntimeException e) {
                    // Conversion of a frame that passed the format check; type only.
                    throw new StopReason.Stop(StopReason.FRAME_FORMAT);
                }
                final long before;
                final long checks;
                try {
                    // Marked closed before the call, so the outer finally never closes twice
                    // even if this throws; the rgb wipe below still runs.
                    closed = true;
                    try {
                        image.close();
                    } catch (Throwable release) {
                        // Release of a frame we own; type only, nothing from the throwable.
                        throw new StopReason.Stop(StopReason.FRAME_RELEASE);
                    }
                    before = SystemClock.elapsedRealtime();
                    // Cancelled work must not start inference; rgb is wiped on every exit.
                    if (!gate.active(id)) {
                        return;
                    }
                    if (field) {
                        FieldTrial trial=active.field();
                        String result=trial.sample(rgb,width,height,clockwise,now,()->gate.active(id));
                        if(result!=null) {
                            halted=true;
                            ui.post(()->{if(gate.active(id)) stop("Check ended",result,"Result");});
                            return;
                        }
                        String hint=trial.hint+(trial.wallStatus().isEmpty()?"":"\n"+trial.wallStatus());
                        String progress=trial.progress();
                        long deadline=trial.deadline(startedAt+DEADLINE_MS);
                        ui.post(()->{if(gate.active(id)) {
                            if(TRIAL && progress.startsWith("SIDE")) {
                                long seconds=Math.max(0,deadline-SystemClock.elapsedRealtime()+999)/1000;
                                setState(progress+" · "+seconds+" s","Front complete · "+hint);
                            } else if(TRIAL) setState(progress,hint);
                            else messageView.setText(hint);
                        }});
                    } else if (boardOnly) {
                        DisplayBoard board=active.display();
                        Torso.Result r=board.sample(rgb,width,height,clockwise,now,()->gate.active(id));
                        if (r!=null) {
                            halted=true;
                            String result=String.format(Locale.ROOT,
                                    "Board only · front %.1f px · side %.1f px · row %d\nNo body size. Use manual fitting.",
                                    r.width(),r.depth(),r.row());
                            ui.post(()->{ if(gate.active(id)) stop("Camera off",result); });
                            return;
                        }
                        String hint=board.hint;
                        ui.post(()->{ if(gate.active(id)) messageView.setText(hint); });
                    } else active.checkEmpty(rgb, width, height, clockwise);
                    synchronized (gate) {
                        if (!gate.active(id)) {
                            return;
                        }
                        checks = done.incrementAndGet();
                    }
                } finally {
                    Arrays.fill(rgb, (byte) 0);
                }
                final long latency = SystemClock.elapsedRealtime() - before;
                ui.post(() -> {
                    if (gate.active(id)) {
                        render(frames, checks, clockwise, latency);
                    }
                });
            } catch (Throwable t) {
                halted = true;
                final StopReason reason = StopReason.of(t);
                final boolean sideTimedOut = outline && t instanceof OutlinePair.SideTimeout;
                ui.post(() -> {
                    if (gate.active(id)) {
                        if(sideTimedOut) stop("Camera off","SIDE time up · "+messageView.getText(),"Timeout");
                        else if(outline) stop("Stopped","Processing stopped · "+stateView.getText()
                                +"\nLast hint · "+messageView.getText());
                        else if(field) stop("Stopped","Trial interrupted. Use manual fitting.");
                        else if (boardOnly) stop("Camera off","Board check interrupted. Use manual fitting.");
                        else stop(reason.title(), reason.message());
                    }
                });
            } finally {
                if (!closed) {
                    try {
                        image.close();
                    } catch (Throwable t2) {
                        halted = true;
                        ui.post(() -> {
                            if (gate.active(id)) {
                                stop(StopReason.FRAME_RELEASE.title(),
                                        StopReason.FRAME_RELEASE.message());
                            }
                        });
                    }
                }
            }
        }
    }
}
