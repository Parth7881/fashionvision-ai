package ai.fashionvision.depthprobe;

import android.Manifest;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.media.Image;
import android.os.Bundle;
import android.os.SystemClock;
import android.text.method.LinkMovementMethod;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.RadioGroup;
import android.widget.TextView;

import com.google.ar.core.ArCoreApk;
import com.google.ar.core.CameraConfig;
import com.google.ar.core.Config;
import com.google.ar.core.Frame;
import com.google.ar.core.Session;
import com.google.ar.core.TrackingState;
import com.google.ar.core.TrackingFailureReason;
import com.google.ar.core.exceptions.CameraNotAvailableException;
import com.google.ar.core.exceptions.NotYetAvailableException;
import com.google.ar.core.exceptions.UnavailableException;
import com.google.ar.core.exceptions.UnsupportedConfigurationException;

import java.util.concurrent.ExecutorService;
import java.io.FileDescriptor;
import java.io.PrintWriter;
import java.util.concurrent.Executors;

/** Isolated diagnostic. Only an explicit Start can request a resumed AR session. */
public final class DepthActivity extends Activity {
    // Serialize close and creation across rotation and rapid activity replacement.
    private static final ExecutorService CAMERA = Executors.newSingleThreadExecutor();
    private static final int PERMISSION = 42;
    private static final int DURATION = 15000;
    private Button check, action;
    private LivePreview preview;
    private TextView status, reading;
    private boolean ready, foreground;
    private volatile Object active;
    private String counters = "idle";
    private String controlReport;
    private String healthReport;
    private String targetReport;
    private RadioGroup references;

    @Override public void dump(String prefix, FileDescriptor fd, PrintWriter out, String[] args) {
        super.dump(prefix, fd, out, args);
        out.println(prefix + "FV_DEPTH " + counters);
        if (completedReport()) {
            out.println(prefix + "FV_PREVIEW shown=" + preview.displayed());
            out.println(prefix + "FV_CONTROL " + controlReport);
            out.println(prefix + "FV_HEALTH " + healthReport);
            if (targetReport != null) out.println(prefix + "FV_TARGET " + targetReport);
        }
    }

    private boolean completedReport() { return counters.startsWith("v7 total "); }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        setContentView(R.layout.probe);
        View root = findViewById(R.id.root);
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            view.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });
        ((TextView)findViewById(R.id.privacy)).setMovementMethod(LinkMovementMethod.getInstance());
        status = findViewById(R.id.status);
        references = findViewById(R.id.references);
        preview = findViewById(R.id.preview);
        reading = findViewById(R.id.reading);
        check = findViewById(R.id.check);
        action = findViewById(R.id.action);
        references.setOnCheckedChangeListener((group, id) -> refreshStart());
        check.setOnClickListener(v -> begin(false));
        action.setOnClickListener(v -> {
            if (active != null) stop();
            else if (ready) begin(true);
        });
        idle(R.string.idle);
    }

    private static boolean completed(int message) {
        return message == R.string.done || message == R.string.empty
                || message == R.string.no_frames || message == R.string.no_tracking;
    }

    private void idle(int message) {
        preview.end();
        counters = "idle";
        controlReport = null;
        healthReport = null;
        targetReport = null;
        ready = message == R.string.ready;
        references.clearCheck();
        references.setVisibility(ready ? View.VISIBLE : View.GONE);
        status.setText(message);
        check.setEnabled(true);
        refreshStart();
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }

    private ProbeChoice selection() {
        return ProbeChoice.from(ready, references.getCheckedRadioButtonId());
    }

    private void refreshStart() {
        ProbeChoice selected = selection();
        action.setText(selected == null ? getString(R.string.start)
                : getString(R.string.start_selected, getString(selected.label)));
        action.setEnabled(selected != null);
        action.setAlpha(selected == null ? 0.55f : 1f);
    }

    private void begin(boolean start) {
        ProbeChoice selected = selection();
        if (!foreground || active != null || (start && selected == null)) return;
        reading.setText(null);
        idle(R.string.checking);
        ProbeAttempt attempt = new ProbeAttempt();
        if (start) attempt.referenceMm = selected.mm;
        try {
            ArCoreApk apk = ArCoreApk.getInstance();
            ArCoreApk.Availability state = apk.checkAvailability(this);
            if (state != ArCoreApk.Availability.SUPPORTED_INSTALLED) {
                idle(state.isUnknown() ? R.string.busy :
                        state.isUnsupported() ? R.string.unsupported : R.string.service);
                return;
            }
            if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                idle(R.string.permission);
                requestPermissions(new String[]{Manifest.permission.CAMERA}, PERMISSION);
                return;
            }
            if (apk.requestInstall(this, false) != ArCoreApk.InstallStatus.INSTALLED) {
                idle(R.string.service);
                return;
            }
        } catch (UnavailableException | RuntimeException | LinkageError failure) {
            failed(attempt.code(failure));
            return;
        }
        Object token = new Object();
        active = token;
        check.setEnabled(false);
        if (start) {
            preview.begin(token);
            findViewById(R.id.scroll).scrollTo(0, 0);
            status.setText(R.string.starting);
            action.setText(R.string.stop);
            action.setEnabled(true);
            action.setAlpha(1f);
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        }
        CAMERA.execute(() -> execute(token, start, attempt));
    }

    private void failed(String code) {
        reading.setText(null);
        idle(R.string.error);
        reading.setText(code);
        counters = "aborted " + code;
    }

    private void execute(Object token, boolean start, ProbeAttempt attempt) {
        if (active != token) return;
        int result;
        try {
            result = probe(token, start, attempt);
        } catch (DepthRun.LostTracking failure) {
            result = R.string.lost;
        } catch (UnsupportedConfigurationException failure) {
            result = R.string.mode_error;
        } catch (UnavailableException | CameraNotAvailableException | RuntimeException | LinkageError failure) {
            String code = attempt.code(failure);
            runOnUiThread(() -> {
                if (active != token) return;
                active = null;
                failed(code);
            });
            return;
        }
        final int message = result;
        runOnUiThread(() -> {
            if (active != token) return;
            active = null;
            if (!completed(message)) reading.setText(null);
            idle(message);
            if (attempt.completedReport != null && completed(message)) {
                counters = attempt.completedReport;
                controlReport = attempt.controlReport;
                healthReport = attempt.health.report();
                targetReport = attempt.targetReport;
            }
        });
    }

    private int probe(Object token, boolean start, ProbeAttempt attempt)
            throws UnavailableException, CameraNotAvailableException {
        attempt.stage = ProbeAttempt.Stage.OPEN;
        Session session = new Session(getApplicationContext());
        try {
            attempt.stage = ProbeAttempt.Stage.CONFIG;
            if (active != token) return R.string.stopped;
            if (session.getCameraConfig().getFacingDirection() != CameraConfig.FacingDirection.BACK
                    || !session.isDepthModeSupported(Config.DepthMode.AUTOMATIC))
                return R.string.unsupported;
            Config config = session.getConfig();
            config.setDepthMode(Config.DepthMode.AUTOMATIC);
            config.setTextureUpdateMode(Config.TextureUpdateMode.EXPOSE_HARDWARE_BUFFER);
            config.setUpdateMode(Config.UpdateMode.BLOCKING);
            session.configure(config);
            if (!start || active != token) return R.string.ready;
            attempt.stage = ProbeAttempt.Stage.RESUME;
            session.resume();
            try {
                return observe(session, token, attempt);
            } finally {
                var previous = attempt.stage;
                attempt.stage = ProbeAttempt.Stage.PAUSE;
                session.pause();
                attempt.stage = previous;
            }
        } finally {
            var previous = attempt.stage;
            attempt.stage = ProbeAttempt.Stage.CLOSE;
            session.close();
            attempt.stage = previous;
        }
    }

    private int observe(Session session, Object token, ProbeAttempt attempt) throws CameraNotAvailableException {
        DepthRun run = new DepthRun();
        FullDepthControl control = new FullDepthControl(attempt.referenceMm);
        TrackingFailureReason lastFailure = TrackingFailureReason.NONE;
        String firstWindow = "none";
        LivePreview.Feed feed = preview.new Feed();
        long origin = SystemClock.elapsedRealtime();
        long next = origin;
        while (active == token && SystemClock.elapsedRealtime() - origin < DURATION) {
            attempt.stage = ProbeAttempt.Stage.PREVIEW;
            feed.configure(session);
            attempt.stage = ProbeAttempt.Stage.UPDATE;
            Frame frame = session.update();
            long now = SystemClock.elapsedRealtime();
            if (active != token || now - origin >= DURATION) break;
            attempt.stage = ProbeAttempt.Stage.TRACKING;
            TrackingState state = frame.getCamera().getTrackingState();
            if (state == TrackingState.PAUSED) {
                lastFailure = frame.getCamera().getTrackingFailureReason();
            }
            if (state == TrackingState.STOPPED) throw new DepthRun.LostTracking();
            if (now - origin >= 5000 && firstWindow.equals("none")) firstWindow = run.report();
            run.frame(frame.getTimestamp(), state == TrackingState.TRACKING, () -> {
                int second = (int)((now - origin) / 1000);
                DepthRun.Pixel pixel = sample(frame, attempt, run, second);
                if (pixel != null)
                    attempt.health.clock(frame.getTimestamp(), frame.getAndroidCameraTimestamp(),
                            pixel.timestamp());
                // Release both raw images before borrowing the processed plane.
                if (control.due((int)(now - origin))) {
                    attempt.stage = ProbeAttempt.Stage.FULL_DEPTH;
                    try (Image full = frame.acquireDepthImage16Bits()) {
                        DepthPatch.Plane processed = fullFrame(full) ? plane(full, 2) : null;
                        control.accept(frame.getTimestamp(), full.getTimestamp(), processed);
                        if (processed != null) attempt.health.full.inspect(second, processed);
                    } catch (NotYetAvailableException unavailable) {
                        control.missing();
                    }
                }
                attempt.stage = ProbeAttempt.Stage.VALIDATE;
                return pixel;
            });
            attempt.stage = ProbeAttempt.Stage.PREVIEW;
            if (active == token) feed.offer(frame, token, now);
            attempt.stage = ProbeAttempt.Stage.REPORT;
            if (now >= next) {
                show(token, run, control, (int)((now - origin) / 1000));
                next = now + 500;
            }
        }
        if (active == token) {
            runOnUiThread(() -> {
                if (active == token) preview.end();
            });
            show(token, run, control, DURATION / 1000);
            attempt.controlReport = control.report();
            if (control.target != null) attempt.targetReport = control.target.report();
            if (firstWindow.equals("none")) firstWindow = run.report();
            attempt.completedReport = "v7 total " + run.report() + " first5 " + firstWindow
                    + " lastPause=" + lastFailure.name();
        }
        if (run.frames == 0) return R.string.no_frames;
        if (run.frames == run.waiting) return R.string.no_tracking;
        return run.samples == 0 ? R.string.empty : R.string.done;
    }

    private static DepthRun.Pixel sample(Frame frame, ProbeAttempt attempt, DepthRun run, int second) {
        attempt.stage = ProbeAttempt.Stage.DEPTH;
        try (Image depth = frame.acquireRawDepthImage16Bits()) {
            long time = depth.getTimestamp();
            // Compare the pair even when the camera frame is newer. DepthRun
            // isolates delayed diagnostics from strictly aligned distances.
            attempt.stage = ProbeAttempt.Stage.CONFIDENCE;
            try (Image confidence = frame.acquireRawDepthConfidenceImage()) {
                attempt.stage = ProbeAttempt.Stage.PLANES;
                if (!fullFrame(depth) || !fullFrame(confidence))
                    return DepthRun.Pixel.rejected(time, DepthRun.Pair.CROP);
                DepthPatch.Plane raw = plane(depth, 2);
                DepthPatch.Plane scores = plane(confidence, 1);
                DepthRun.Pixel result = run.readPair(time, confidence.getTimestamp(), raw, scores, second);
                attempt.health.raw.inspect(second, raw);
                attempt.health.confidence.inspect(second, scores);
                return result;
            } catch (NotYetAvailableException unavailable) {
                return DepthRun.Pixel.missingConfidence(time);
            }
        } catch (NotYetAvailableException unavailable) {
            return null;
        }
    }

    static boolean fullFrame(Image image) { return DepthImages.fullFrame(image); }
    static DepthPatch.Plane plane(Image image, int bytes) { return DepthImages.plane(image,bytes); }

    private void show(Object token, DepthRun r, FullDepthControl control, int seconds) {
        String distance = r.samples == 0 ? getString(R.string.coverage,
                  r.delayedCentreCount(), r.neighbourOnlyCount(), r.ahead)
                : getString(R.string.range, r.mean(), r.min, r.max);
        String target = "";
        if (control.target != null) {
            int cm = control.target.referenceCm();
            if (seconds < DURATION / 1000) target = getString(R.string.target_active, cm);
            else if (control.target.used() == 0) target = getString(R.string.target_empty, cm);
            else target = getString(R.string.target_result, cm, control.target.used(), control.target.within());
        }
        String snapshot = target + getString(R.string.stats, seconds, r.frames, r.samples,
                r.waiting, r.unavailable, r.lateCount(), r.invalid, distance, r.stale - r.lateCount(),
                control.hits(), control.attempts());
        runOnUiThread(() -> {
            if (active == token) {
                status.setText(control.target == null ? R.string.running
                        : seconds < 5 ? R.string.setup : R.string.still);
                reading.setText(snapshot);
            }
        });
    }

    private void stop() {
        active = null;
        reading.setText(null);
        idle(R.string.stopping);
        check.setEnabled(false);
        CAMERA.execute(() -> runOnUiThread(() -> {
            if (!isDestroyed() && active == null) idle(R.string.stopped);
        }));
    }

    @Override public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(request, permissions, results);
        if (request == PERMISSION) {
            idle(results.length == 1 && results[0] == PackageManager.PERMISSION_GRANTED
                    ? R.string.idle : R.string.denied);
        }
    }

    @Override protected void onResume() {
        super.onResume();
        foreground = true;
    }

    @Override protected void onPause() {
        foreground = false;
        if (active != null) stop();
        else {
            reading.setText(null);
            idle(R.string.idle);
        }
        super.onPause();
    }
}
