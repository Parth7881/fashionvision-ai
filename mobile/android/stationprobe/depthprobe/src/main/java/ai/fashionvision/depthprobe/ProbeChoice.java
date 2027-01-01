package ai.fashionvision.depthprobe;

/** A blank radio group never implies a no-tape run. */
enum ProbeChoice {
    NEAR(1500, R.string.near), FAR(2000, R.string.far), NO_TAPE(0, R.string.unmeasured);

    final int mm;
    final int label;

    ProbeChoice(int mm, int label) {
        this.mm = mm;
        this.label = label;
    }

    static ProbeChoice from(boolean ready, int id) {
        if (!ready) return null;
        if (id == R.id.near) return NEAR;
        if (id == R.id.far) return FAR;
        if (id == R.id.unmeasured) return NO_TAPE;
        return null;
    }
}
