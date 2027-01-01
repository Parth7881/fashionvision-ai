package ai.fashionvision.linkprobe;

/** Reuse only the measurement pipeline. The store never loads lab charts. */
public final class BuildConfig {
    public static final boolean SUPERVISED_TRIAL = true;
    public static final boolean METRIC_LAB = false;
    public static final String LAB_BANDS = "";
}
