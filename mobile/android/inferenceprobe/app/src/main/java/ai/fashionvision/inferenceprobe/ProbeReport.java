package ai.fashionvision.inferenceprobe;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

/**
 * Aggregate-only report: counts, booleans, latency and a bounded failure stage.
 * It never carries tensor values, logits, file paths or identifiers.
 */
final class ProbeReport {

    static final int MAX_DETAIL = 200;
    static final int MAX_STAGE = 64;

    private final Map<String, String> values = new LinkedHashMap<>();
    private final StringBuilder summary = new StringBuilder();

    private ProbeReport() {
    }

    static ProbeReport success() {
        ProbeReport report = new ProbeReport();
        report.put("fv_probe_status", "pass");
        return report;
    }

    static ProbeReport failure(String stage, String detail) {
        ProbeReport report = new ProbeReport();
        String boundedStage = TensorValidation.bounded(stage, MAX_STAGE);
        String boundedDetail = TensorValidation.bounded(detail, MAX_DETAIL);
        report.put("fv_probe_status", "fail");
        report.put("fv_failure_stage", boundedStage);
        report.put("fv_failure_detail", boundedDetail);
        report.line("G3 debug probe FAILED at stage " + boundedStage + ": " + boundedDetail);
        return report;
    }

    ProbeReport put(String key, String value) {
        values.put(key, value);
        return this;
    }

    ProbeReport put(String key, long value) {
        return put(key, Long.toString(value));
    }

    ProbeReport put(String key, boolean value) {
        return put(key, Boolean.toString(value));
    }

    ProbeReport put(String key, double value) {
        return put(key, String.format(Locale.ROOT, "%.3f", value));
    }

    void line(String text) {
        summary.append(text).append('\n');
    }

    Map<String, String> values() {
        return Collections.unmodifiableMap(values);
    }

    String summary() {
        return summary.toString();
    }
}
