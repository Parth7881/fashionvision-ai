package ai.fashionvision.inferenceprobe;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.graphics.PixelFormat;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Size;
import android.view.View;

import androidx.camera.core.CameraSelector;
import androidx.camera.core.ImageAnalysis;
import androidx.camera.core.ImageProxy;
import androidx.camera.core.Preview;
import androidx.camera.core.resolutionselector.AspectRatioStrategy;
import androidx.camera.core.resolutionselector.ResolutionSelector;
import androidx.camera.core.resolutionselector.ResolutionStrategy;
import androidx.camera.lifecycle.ProcessCameraProvider;
import androidx.camera.view.PreviewView;
import androidx.lifecycle.DefaultLifecycleObserver;
import androidx.lifecycle.Lifecycle;
import androidx.lifecycle.LifecycleOwner;

import java.util.Arrays;
import java.util.HashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import ai.fashionvision.store.BuildConfig;
import io.flutter.embedding.android.FlutterActivity;
import io.flutter.embedding.engine.FlutterEngine;
import io.flutter.plugin.common.MethodChannel;
import io.flutter.plugin.common.StandardMessageCodec;
import io.flutter.plugin.platform.PlatformView;
import io.flutter.plugin.platform.PlatformViewFactory;

/** One preview per fitting attempt. Only stable raw spans cross the channel. */
public final class StoreCamera implements PlatformView, DefaultLifecycleObserver {
    private static final String NAME = "fashionvision/store-camera";
    private final FlutterActivity host;
    private final MethodChannel channel;
    private final PreviewView view;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Runnable timeout = () -> end(null);
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private MethodChannel.Result pending;
    private ProcessCameraProvider provider;
    private Preview preview;
    private ImageAnalysis analyzer;
    private volatile boolean ended;
    private long deadline;
    // Confined to worker.
    private EmptySession pipeline;
    private int[] sections;
    private long[] frames;

    public static void register(FlutterActivity activity, FlutterEngine engine) {
        var messenger = engine.getDartExecutor().getBinaryMessenger();
        new MethodChannel(messenger, NAME).setMethodCallHandler((call, reply) -> {
            if (!"prepare".equals(call.method)) { reply.notImplemented(); return; }
            try {
                String setup = StationScale.parse(BuildConfig.SURVEY).setup;
                if (activity.checkSelfPermission(Manifest.permission.CAMERA)
                        != PackageManager.PERMISSION_GRANTED) {
                    activity.requestPermissions(new String[]{Manifest.permission.CAMERA}, 4910);
                    reply.error("permission", "Allow camera, then select the garment again.", null);
                } else reply.success(setup);
            } catch (RuntimeException invalid) {
                reply.error("station", "A surveyed station is required.", null);
            }
        });
        engine.getPlatformViewsController().getRegistry().registerViewFactory(NAME,
            new PlatformViewFactory(StandardMessageCodec.INSTANCE) {
                @Override public PlatformView create(Context context, int id, Object args) {
                    return new StoreCamera(activity, context, new MethodChannel(messenger, NAME+"/"+id));
                }
            });
    }

    private StoreCamera(FlutterActivity activity, Context context, MethodChannel method) {
        host = activity;
        channel = method;
        view = new PreviewView(context);
        view.setImplementationMode(PreviewView.ImplementationMode.COMPATIBLE);
        view.setScaleType(PreviewView.ScaleType.FIT_CENTER);
        channel.setMethodCallHandler((call, reply) -> {
            if ("cancel".equals(call.method)) { end(null); reply.success(null); return; }
            if (!"capture".equals(call.method)) { reply.notImplemented(); return; }
            if (ended || pending != null) { reply.error("busy", "Closed or busy", null); return; }
            pending = reply;
            deadline = SystemClock.elapsedRealtime()+60000;
            main.postDelayed(timeout, 60000);
            worker.execute(() -> {
                try {
                    var station = StationScale.parse(BuildConfig.SURVEY);
                    if (ended) return;
                    pipeline = EmptySession.open(host.getAssets(), false, false, true);
                    pipeline.field().useStation(station);
                    pipeline.field().onSections(data -> sections = data);
                    if (BuildConfig.STORE_DEPTH) pipeline.field().onFrames(ids -> frames = ids);
                    main.post(this::bind);
                } catch (Exception | LinkageError failure) { main.post(() -> end(null)); }
            });
        });
        host.getLifecycle().addObserver(this);
    }

    private boolean active() {
        return !ended && SystemClock.elapsedRealtime()<deadline
                && host.getLifecycle().getCurrentState()==Lifecycle.State.RESUMED
                && host.checkSelfPermission(Manifest.permission.CAMERA)==PackageManager.PERMISSION_GRANTED;
    }

    private void bind() {
        if (!active()) { end(null); return; }
        try {
            var future = ProcessCameraProvider.getInstance(host);
            future.addListener(() -> {
                if (!active()) { end(null); return; }
                try {
                    provider = future.get();
                    preview = new Preview.Builder().build();
                    preview.setSurfaceProvider(view.getSurfaceProvider());
                    var selector = new ResolutionSelector.Builder()
                        .setAspectRatioStrategy(AspectRatioStrategy.RATIO_4_3_FALLBACK_AUTO_STRATEGY)
                        .setResolutionStrategy(new ResolutionStrategy(new Size(1280,960),
                            ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER)).build();
                    analyzer = new ImageAnalysis.Builder().setResolutionSelector(selector)
                        .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                        .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888).build();
                    analyzer.setAnalyzer(worker, this::analyze);
                    provider.bindToLifecycle(host, CameraSelector.DEFAULT_BACK_CAMERA, preview, analyzer);
                } catch (Exception | LinkageError failure) { end(null); }
            }, host::runOnUiThread);
        } catch (RuntimeException failure) { end(null); }
    }

    private void analyze(ImageProxy image) {
        byte[] rgb = null;
        try {
            int width, height, angle;
            long exposure;
            try (image) {
                if (ended) return;
                exposure = image.getImageInfo().getTimestamp();
                if (image.getFormat()!=PixelFormat.RGBA_8888 || image.getPlanes().length!=1)
                    throw new IllegalStateException();
                var crop = image.getCropRect();
                var plane = image.getPlanes()[0];
                width = crop.width(); height = crop.height();
                angle = image.getImageInfo().getRotationDegrees();
                rgb = FrameRgb.pack(plane.getBuffer(), image.getWidth(), image.getHeight(),
                    plane.getRowStride(), plane.getPixelStride(), crop.left, crop.top,
                    crop.right, crop.bottom, angle);
            }
            if (ended) return;
            var trial = pipeline.field();
            if (BuildConfig.STORE_DEPTH) trial.exposure(exposure);
            var result = trial.sample(rgb,width,height,angle,SystemClock.elapsedRealtime(),
                    () -> !ended && SystemClock.elapsedRealtime()<deadline);
            if (result!=null) {
                int[] spans = sections;
                sections = null;
                long[] ids=frames;
                frames=null;
                if(!main.post(() -> end(spans,ids))) {
                    if(spans!=null) Arrays.fill(spans,0);
                    if(ids!=null) Arrays.fill(ids,0);
                }
            } else {
                String hint = trial.progress()+" · "+trial.hint;
                main.post(() -> { if (active()) channel.invokeMethod("hint", hint); });
            }
        } catch (RuntimeException | LinkageError failure) {
            main.post(() -> end(null));
        } finally {
            if (rgb!=null) Arrays.fill(rgb,(byte)0);
        }
    }

    private void end(int[] spans) {
        end(spans,null);
    }

    private void end(int[] spans,long[] ids) {
        try { finish(spans,ids); }
        finally {
            if (spans!=null) Arrays.fill(spans,0);
            if (ids!=null) Arrays.fill(ids,0);
        }
    }

    private void finish(int[] spans,long[] ids) {
        if (ended) return;
        boolean success = spans!=null && active() && (!BuildConfig.STORE_DEPTH || (ids!=null && ids.length==4));
        ended = true;
        host.getLifecycle().removeObserver(this);
        try {
            if (analyzer!=null) analyzer.clearAnalyzer();
            if (preview!=null) preview.setSurfaceProvider(null);
            if (provider!=null && analyzer!=null) provider.unbind(preview,analyzer);
        } catch (RuntimeException failedClose) { success = false; }
        worker.execute(() -> {
            if (sections!=null) Arrays.fill(sections,0);
            if (frames!=null) Arrays.fill(frames,0);
            if (pipeline!=null) pipeline.close();
        });
        worker.shutdown();
        // Let queued completions execute their finally blocks even after cancellation.
        main.removeCallbacks(timeout);
        if (pending!=null) {
            if (success) {
                var payload = new HashMap<String,Object>();
                payload.put("station", BuildConfig.SURVEY);
                payload.put("spans", spans);
                if(ids!=null) payload.put("exposures_ns",ids);
                pending.success(payload);
            } else pending.error("stopped","Capture stopped or timed out.",null);
            pending = null;
        }
    }

    @Override public void onPause(LifecycleOwner owner) { end(null); }
    @Override public View getView() { return view; }
    @Override public void dispose() { end(null); channel.setMethodCallHandler(null); }
}
