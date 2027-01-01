package ai.fashionvision.inferenceprobe;

/** One bundled raw flatbuffer, pinned by SHA-256. */
final class ModelAsset {

    private final String label;
    private final String assetPath;
    private final String sha256;

    ModelAsset(String label, String assetPath, String sha256) {
        this.label = label;
        this.assetPath = assetPath;
        this.sha256 = sha256;
    }

    /** Stable stage/report label; never a file path. */
    String label() {
        return label;
    }

    String assetPath() {
        return assetPath;
    }

    String sha256() {
        return sha256;
    }
}
