package ai.fashionvision.inferenceprobe;

import android.app.Activity;
import android.app.Instrumentation;
import android.os.Bundle;

import java.util.Map;

/**
 * Debug-only Gap G3 smoke probe entry point.
 *
 * <p>Run with:
 * {@code adb shell am instrument -w ai.fashionvision.inferenceprobe.debug/ai.fashionvision.inferenceprobe.ProbeInstrumentation}
 *
 * <p>No Activity is started, no camera is opened, no permission is requested,
 * no file is written and no network call is possible. RESULT_OK is reported
 * only after every assertion in {@link ProbeRunner} has passed.
 */
public final class ProbeInstrumentation extends Instrumentation {

    @Override
    public void onCreate(Bundle arguments) {
        // Instrumentation arguments are deliberately ignored: no extra is ever
        // used as a probe input, so the run is identical on every invocation.
        super.onCreate(arguments);
        start();
    }

    @Override
    public void onStart() {
        super.onStart();

        Bundle results = new Bundle();
        int resultCode;
        try {
            ProbeReport report = ProbeRunner.run(getContext());
            publish(results, report);
            // RESULT_OK only when every assertion passed, including the wall
            // replay, which reports its verdict instead of throwing.
            resultCode = "pass".equals(report.values().get("fv_probe_status"))
                    ? Activity.RESULT_OK
                    : Activity.RESULT_CANCELED;
        } catch (ProbeException failure) {
            publish(results, ProbeReport.failure(failure.stage(), failure.getMessage()));
            resultCode = Activity.RESULT_CANCELED;
        } catch (Throwable unexpected) {
            publish(results, ProbeReport.failure("unexpected", String.valueOf(unexpected)));
            resultCode = Activity.RESULT_CANCELED;
        }

        finish(resultCode, results);
    }

    private static void publish(Bundle bundle, ProbeReport report) {
        for (Map.Entry<String, String> entry : report.values().entrySet()) {
            bundle.putString(entry.getKey(), entry.getValue());
        }
        bundle.putString(Instrumentation.REPORT_KEY_STREAMRESULT, report.summary());
    }
}
