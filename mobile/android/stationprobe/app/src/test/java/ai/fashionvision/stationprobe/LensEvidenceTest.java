package ai.fashionvision.stationprobe;

import static org.junit.Assert.assertEquals;
import org.junit.Test;

public final class LensEvidenceTest {
    private final float[] k = {900,900,360,640,0};
    private final float[] d = {-.2f,.1f,0,0,0};

    @Test public void missingModesMustNotMaskBadIntrinsics() {
        LensCounts counts = new LensCounts();
        counts.add(new float[5], d, 720, 1280, false, true);
        assertEquals(1, counts.total(LensEvidence.INVALID));
        assertEquals(0, counts.numericPair);
        assertEquals(1, counts.noModes);
    }

    @Test public void nonzeroTermsDoNotEstablishStreamCorrection() {
        LensCounts counts = new LensCounts();
        counts.add(k,d,720,1280,false,true);
        assertEquals(1, counts.numericPair);
        assertEquals(1, counts.nonzeroDistortion);
        assertEquals(1, counts.total(LensEvidence.INCOMPLETE));
        assertEquals(0, counts.total(LensEvidence.CANDIDATE));
    }

    @Test public void identityCoefficientsNeedIndependentChecking() {
        LensCounts counts = new LensCounts();
        counts.add(k,new float[5],720,1280,false,true);
        assertEquals(1, counts.numericPair);
        assertEquals(0, counts.nonzeroDistortion);
        assertEquals(0, counts.nonzeroSkew);
    }

    @Test public void allMissingFieldsAreReported() {
        LensCounts counts = new LensCounts();
        counts.add(null, null, 720, 1280, false, true);
        assertEquals(1, counts.total(LensEvidence.INCOMPLETE));
        assertEquals(1, counts.noIntrinsics);
        assertEquals(1, counts.noDistortion);
        assertEquals(1, counts.noModes);
        assertEquals(0, counts.noArea);
    }

    @Test public void partialLensesCannotCombineIntoACandidate() {
        LensCounts counts = new LensCounts();
        counts.add(null, d, 720, 1280, true, true);
        counts.add(k, null, 720, 1280, true, true);
        assertEquals(2, counts.total(LensEvidence.INCOMPLETE));
        assertEquals(0, counts.total(LensEvidence.CANDIDATE));
    }

    @Test public void distinguishHiddenFromAbsentAndMalformed() {
        LensCounts counts = new LensCounts();
        counts.add(null, d, 0, 0, true, false);
        counts.add(k, new float[2], 720, 1280, true, true);
        counts.add(k, d, 720, 1280, true, true);
        assertEquals(1, counts.total(LensEvidence.RESTRICTED));
        assertEquals(1, counts.total(LensEvidence.INVALID));
        assertEquals(1, counts.total(LensEvidence.CANDIDATE));
        assertEquals(0, counts.noDistortion);
        assertEquals(1, counts.noArea);
    }

    @Test public void completeMetadataIsOnlyACandidate() {
        assertEquals(LensEvidence.CANDIDATE, LensEvidence.classify(k,d,720,1280,true,false));
    }

    @Test public void hiddenKeysAreInconclusive() {
        assertEquals(LensEvidence.RESTRICTED, LensEvidence.classify(null,d,720,1280,true,true));
        assertEquals(LensEvidence.INCOMPLETE, LensEvidence.classify(null,d,720,1280,true,false));
        assertEquals(LensEvidence.INCOMPLETE, LensEvidence.classify(k,null,720,1280,true,false));
    }

    @Test public void geometryAndCorrectionModesAreRequired() {
        assertEquals(LensEvidence.INCOMPLETE, LensEvidence.classify(k,d,0,1280,true,false));
        assertEquals(LensEvidence.INCOMPLETE, LensEvidence.classify(k,d,720,1280,false,false));
    }

    @Test public void rejectInvalidCalibration() {
        for(float[] bad : new float[][]{{1}, {0,1,1,1,0}, {1,1,720,1,0}, {1,1,1,1,Float.NaN}}) {
            assertEquals(LensEvidence.INVALID, LensEvidence.classify(bad,d,720,1280,true,false));
        }
        d[3] = Float.POSITIVE_INFINITY;
        assertEquals(LensEvidence.INVALID, LensEvidence.classify(k,d,720,1280,true,false));
    }
}
