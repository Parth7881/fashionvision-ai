package ai.fashionvision.depthprobe;

import static org.junit.Assert.*;
import org.junit.Test;

public class ProbeChoiceTest {
    @Test public void startRequiresReadyAndExplicitSelection() {
        assertNull(ProbeChoice.from(true, -1));
        assertNull(ProbeChoice.from(true, R.id.check));
        for (int id : new int[]{R.id.near, R.id.far, R.id.unmeasured})
            assertNull(ProbeChoice.from(false, id));
    }

    @Test public void labelAndReferenceUseTheSameChoice() {
        ProbeChoice near = ProbeChoice.from(true, R.id.near);
        assertEquals(1500, near.mm);
        assertEquals(R.string.near, near.label);
        ProbeChoice far = ProbeChoice.from(true, R.id.far);
        assertEquals(2000, far.mm);
        assertEquals(R.string.far, far.label);
        ProbeChoice plain = ProbeChoice.from(true, R.id.unmeasured);
        assertEquals(0, plain.mm);
        assertEquals(R.string.unmeasured, plain.label);
        assertNull(new FullDepthControl(plain.mm).target);
        assertEquals(150, new FullDepthControl(near.mm).target.referenceCm());
        assertEquals(200, new FullDepthControl(far.mm).target.referenceCm());
    }
}
