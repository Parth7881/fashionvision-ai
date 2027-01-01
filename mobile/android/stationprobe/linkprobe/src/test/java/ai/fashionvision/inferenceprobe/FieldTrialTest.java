package ai.fashionvision.inferenceprobe;

import org.junit.Test;
import static org.junit.Assert.*;

public class FieldTrialTest {
    private static final String PAIRED="P2040,1750,1990,2,1000";

    @Test public void sameSectionAtDifferentDepths() {
        // A 400 mm section projects to 192 or 204 px. Keep the wall fixed.
        for(int span:new int[]{480,510}) {
            byte[] rgb=twoReferences(false,span);
            var p=pose(false,false);
            int half=span/5;
            for(int y=60;y<740;y++) {
                int radius=85+Math.max(0,14-Math.abs(y-270)/2)-Math.max(0,11-Math.abs(y-340)/2);
                int scaled=(int)Math.round(radius*half/99.0);
                int a=y*600+340-scaled,b=y*600+340+scaled;
                java.util.Arrays.fill(p.mask,y*600+220,y*600+460,0f);
                java.util.Arrays.fill(p.mask,a,b,1f);
                java.util.Arrays.fill(rgb,3*(y*600+220),3*(y*600+460),(byte)0);
                java.util.Arrays.fill(rgb,3*a,3*b,(byte)200);
            }
            var scale=FieldTrial.readScale(rgb,600,800,false,true);
            StationScale.parseLab(PAIRED).checkPlane(scale);
            var section=BodySection.read(rgb,p,600,800,scale,false);
            assertEquals(400,section.upper().mm(),5);
            assertTrue(2*half*scale.pitch()>420);
        }
    }

    private byte[] twoReferences(boolean side,int span) {
        byte[] rgb=outline(side,false);
        for(int i=-1;i<=1;i++) {
            dot(rgb,60,380+i*225,true);
            dot(rgb,535,380+i*span/2,false);
        }
        return rgb;
    }

    private BodySection.View pairedView(boolean side,int span) {
        byte[] rgb=twoReferences(side,span);
        var scale=FieldTrial.readScale(rgb,600,800,false,true);
        StationScale.parseLab(PAIRED).checkPlane(scale);
        return BodySection.read(rgb,pose(side,false),600,800,scale,side);
    }

    @Test public void automaticPerFrameDepthWithoutStoreExport() {
        var f=pairedView(false,500);
        var b=pairedView(true,510);
        assertEquals(396,f.upper().mm(),5);
        assertEquals(138*1000.0/510,b.upper().mm(),5);
        assertEquals(296,f.waist().mm(),5);
        assertEquals(88*1000.0/510,b.waist().mm(),5);
        assertFalse(f.stable(pairedView(false,480)));
        try(var trial=new FieldTrial(false,null,null)) {
            trial.useStation(StationScale.parseLab(PAIRED));
            assertThrows(IllegalStateException.class,()->trial.onSections(x->fail()));
            assertNull(trial.acceptView(f,100));
            assertNull(trial.acceptView(f,600));
            assertNull(trial.acceptView(b,1100));
            String result=trial.acceptView(b,1600);
            assertTrue(result,result.contains("F ×0.9000 S ×0.8824"));
            assertFalse(result.contains("IM33"));
        }
    }

    @Test public void refuseMissingAmbiguousOrUnsuitableReference() {
        byte[] missing=twoReferences(false,500);
        for(int y=374;y<=386;y++)
            java.util.Arrays.fill(missing,3*(y*600+529),3*(y*600+542),(byte)0);
        assertThrows(FieldTrial.Retry.class,()->FieldTrial.readScale(missing,600,800,false,true));
        byte[] extra=twoReferences(false,500);
        dot(extra,530,200,false);
        assertThrows(FieldTrial.Retry.class,()->FieldTrial.readScale(extra,600,800,false,true));
        assertThrows(FieldTrial.Retry.class,()->pairedView(false,450));
        assertThrows(FieldTrial.Retry.class,()->pairedView(false,540));
        assertThrows(FieldTrial.Retry.class,()->StationScale.parse(PAIRED));
        assertThrows(FieldTrial.Retry.class,()->StationScale.parseLab("P2040,1750,1990,20,1000"));
        assertThrows(FieldTrial.Retry.class,()->StationScale.parseLab(PAIRED).checkPlane(scale(false)));
        assertThrows(FieldTrial.Retry.class,()->FieldTrial.readScale(twoReferences(true,500),600,800,false));
    }

    private BodySection.View circle(boolean side,double chest,double waist) {
        return new BodySection.View(side,false,scale(false),340,200,400,
                new BodySection.Level(-160,chest/Math.PI),new BodySection.Level(-20,waist/Math.PI));
    }

    private String automaticPair(double first) {
        try(var trial=new FieldTrial(false,null,null)) {
            trial.useStation(StationScale.parse("2000,2000,2,3,1000"));
            assertNull(trial.acceptView(circle(false,first,821),100));
            assertNull(trial.acceptView(circle(false,920,821),600));
            assertNull(trial.acceptView(circle(true,920,821),1100));
            String result=trial.acceptView(circle(true,920,821),1600);
            assertThrows(IllegalStateException.class,()->trial.acceptView(circle(true,920,821),2000));
            return result;
        }
    }

    @Test public void depthCarriesOnlyTheFourAcceptedExposures() {
        try(var trial=new FieldTrial(false,null,null)) {
            trial.useStation(StationScale.parse("2000,2000,2,3,1000"));
            var ids=new long[1][];
            var spans=new int[1][];
            trial.onSections(x->spans[0]=x);
            trial.onFrames(x->ids[0]=x);
            for (int i=0;i<5;i++) {
                trial.exposure(5000000001L+i*500000000L);
                String result=trial.acceptView(circle(i>=3,i==0?1060:920,821),100+i*500);
                if (i<4) { assertNull(result); assertNull(ids[0]); }
                else assertNotNull(result);
            }
            assertArrayEquals(new long[]{5500000001L,6000000001L,6500000001L,7000000001L},ids[0]);
            assertEquals(8,spans[0].length);
            assertThrows(IllegalStateException.class,()->trial.exposure(8000000001L));
        }
    }

    @Test public void repeatedExposureTerminatesDepth() {
        try(var trial=new FieldTrial(false,null,null)) {
            trial.useStation(StationScale.parse("2000,2000,2,3,1000"));
            trial.onSections(x->fail());
            trial.onFrames(x->fail());
            trial.exposure(7);
            trial.acceptView(circle(false,920,821),100);
            assertThrows(IllegalStateException.class,()->trial.exposure(7));
            assertThrows(IllegalStateException.class,()->trial.exposure(8));
        }
    }

    @Test public void automaticSizesRequireSurveyAndAgreementAcrossSamples() {
        String result=automaticPair(920);
        assertTrue(result,result.contains("Station-Auto"));
        assertFalse(BodySection.report(circle(false,920,821),circle(true,920,821)).contains("IM33"));
        if(!ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB) {
            assertFalse(result.contains("IM33"));
            return;
        }
        assertTrue(result,result.contains("IM33 shirt M") && result.contains("IM26 trousers M"));
        // A 5.1 mm span change is stable for pose but moves one pair beyond the shirt interval.
        String unstable=automaticPair(936);
        assertTrue(unstable,unstable.contains("IM33 shirt —") && unstable.contains("IM26 trousers M"));
    }
    @Test public void noSurveyChangeDuringPairOrFallbackAfterRefusal() {
        var f=view(false,true);
        var b=view(true,true);
        var s=StationScale.parse("2000,2000,6,6,3000");
        try(var trial=new FieldTrial(false,null,null)) {
            trial.acceptView(f,10);
            assertThrows(IllegalStateException.class,()->trial.useStation(s));
        }
        var large=new BodySection.Level(0,440);
        var front=new BodySection.View(false,true,f.scale(),340,200,400,large,large);
        var side=new BodySection.View(true,true,b.scale(),340,200,400,large,large);
        try(var trial=new FieldTrial(false,null,null)) {
            trial.useStation(s);
            for(int i=0;i<2;i++) {
                long t=i*2000L+10;
                trial.acceptView(front,t); trial.acceptView(front,t+500);
                trial.acceptView(side,t+1000);
                assertNull(trial.acceptView(side,t+1500));
                assertTrue(trial.hint.contains("10 mm"));
                assertFalse(trial.turning());
            }
        }
    }
    @Test public void surveyedChartAgreesWithOfflineRoundingGuard() {
        if(!ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB) {
            assertEquals("",BodySection.examples(true,920,821,4));
            return;
        }
        for(double chest:new double[]{914,925.8,929})
            assertTrue(BodySection.examples(true,chest,821.7,4).contains("shirt —"));
        for(double chest:new double[]{914.1,920,925.7})
            assertTrue(BodySection.examples(true,chest,827,4).contains("shirt M · IM26 trousers —"));
        assertThrows(FieldTrial.Retry.class,()->BodySection.examples(true,920,821,11));
    }
    @Test public void correctionReachesBothSitesAndChartBeforeRounding() {
        var front=view(false,true);
        var side=view(true,true);
        var station=StationScale.parse("2000,1900,1,1,500");
        try(var trial=new FieldTrial(false,null,null)) {
            trial.useStation(station);
            assertThrows(IllegalStateException.class,()->trial.useStation(station));
            trial.acceptView(front,10); trial.acceptView(front,510);
            trial.acceptView(side,1010);
            String result=trial.acceptView(side,1510);
            assertTrue(result,result.contains("Chest 323.0 × 209.0"));
            assertTrue(result,result.contains("Waist 323.0 × 209.0"));
            assertTrue(result,result.contains("Station ×0.9500"));
        }
        // Independent circle perimeter, both view diameters identical.
        var level=new BodySection.Level(0,920/(Math.PI*.95));
        var f=new BodySection.View(false,true,front.scale(),340,200,400,level,level);
        var b=new BodySection.View(true,true,side.scale(),340,200,400,level,level);
        String corrected=BodySection.report(f,b,station);
        assertTrue(corrected,corrected.contains("→ 920.0"));
        if(ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB) {
            assertFalse(BodySection.report(f,b).contains("shirt M"));
            assertTrue(corrected,corrected.contains("IM33 shirt M"));
        }
    }

    @Test public void scaleIntervalCanRemoveOtherwiseValidSize() {
        var s=StationScale.parse("2000,2000,2,3,1000");
        var l=new BodySection.Level(0,929/Math.PI);
        var f=new BodySection.View(false,true,scale(true),340,200,400,l,l);
        var b=new BodySection.View(true,true,scale(true),340,200,400,l,l);
        if(ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB)
            assertTrue(BodySection.report(f,b).contains("shirt M"));
        assertFalse(BodySection.report(f,b,s).contains("shirt M"));
        assertFalse(BodySection.report(view(false,false),view(true,false),s).contains("IM33"));
    }
    @Test public void chartExamplesOnlyInLabForMarkedPairs() {
        boolean lab=ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB;
        assertEquals("",BodySection.examples(false,918.7,821.7));
        String pair=BodySection.examples(true,918.7,821.7);
        if(!lab) {
            assertEquals("",pair);
            assertEquals("",ai.fashionvision.linkprobe.BuildConfig.LAB_BANDS);
            return;
        }
        assertTrue(pair.contains("IM33 shirt M") && pair.contains("IM26 trousers M"));
        assertTrue(BodySection.examples(true,935,835).contains("No chart match"));
        assertTrue(BodySection.examples(true,935,821.7).contains("shirt —"));
        assertTrue(BodySection.examples(true,918.7,835).contains("trousers —"));
        assertTrue(BodySection.examples(true,929.8,828.2).contains("shirt M"));
        assertTrue(BodySection.examples(true,929.801,828.201).contains("No chart match"));
        assertTrue(BodySection.examples(true,909.999,810).contains("shirt —"));
        assertEquals("",BodySection.examples(true,Double.NaN,810));
    }
    @Test public void onlyDedicatedBuildCanRequestMetric() {
        for(var mode:ProbeActivity.Mode.values()) {
            assertEquals(mode==ProbeActivity.Mode.BODY,mode.allowed(true,true));
            assertEquals(mode.outline(),mode.allowed(true,false));
            assertEquals(!(mode.outline() || mode==ProbeActivity.Mode.BODY),mode.allowed(false,false));
            assertFalse(mode.allowed(false,true));
        }
    }
    @Test public void noStaleOrShiftedMetricPair() {
        var f=view(false,true);
        var b=view(true,true);
        var shifted=new BodySection.View(true,true,b.scale(),b.x()+90,b.shoulder(),b.hip(),b.upper(),b.waist());
        assertThrows(FieldTrial.Retry.class,()->BodySection.report(f,shifted));
        try(var t=new FieldTrial(false,null,null)) {
            t.acceptView(f,100);
            t.acceptView(f,600);
            assertTrue(t.turning());
            assertThrows(IllegalStateException.class,()->t.acceptView(b,25601));
            assertFalse(t.turning());
            assertThrows(IllegalStateException.class,()->t.acceptView(b,25700));
        }
    }
    @Test public void metricFailureNeverReturnsResult() {
        try(var t=new FieldTrial(false,null,null)) {
            var f=view(false,true); var b=view(true,false);
            t.acceptView(f,100); t.acceptView(f,600);
            t.acceptView(b,1100);
            assertNull(t.acceptView(b,1600));
            assertTrue(t.hint.contains("disagree"));
            assertFalse(t.turning());
        }
    }
    @Test public void reflectiveStripsNeedOneStableTriple() {
        byte[] a=new byte[600*800*3];
        java.util.Arrays.fill(a,(byte)180);
        var tabs=new WallStrips();
        for(int y:new int[]{110,318,680,480}) {
            for(int row=y;row<y+6;row++) for(int x=90;x<114;x++) {
                if(x%5==0) continue;
                int i=3*(row*600+x);
                a[i]=(byte)(y==680?95:205);a[i+1]=(byte)165;a[i+2]=5;
            }
            boolean three=y==680;
            assertEquals(three,WallStrips.detect(a,600,800)!=null);
            if(three) {
                tabs.check(a,600,800,100);
                assertFalse(tabs.seen());
                tabs.check(a,600,800,700);
                assertTrue(tabs.seen());
            }
        }
        tabs.clear();
        assertFalse(tabs.seen());
    }
    // 0.5 pixels/mm. Reference centred at 100, 350, 600. Unknown vertical test span.
    private static void dot(byte[] a,int x,int y,boolean ref) {
        for(int j=y-6;j<=y+6;j++) for(int i=x-6;i<=x+6;i++) {
            int k=3*(j*600+i);
            a[k]=a[k+2]=(byte)(ref?230:10);
            a[k+1]=(byte)(ref?10:230);
        }
    }
    private static byte[] image(int mid,int end) {
        byte[] a=new byte[600*800*3];
        for (int y:new int[]{100,mid,600}) dot(a,60,y,true);
        dot(a,340,105,false);
        if(end>430) {
            dot(a,340,245,false);
            dot(a,340,end-140,false);
        }
        dot(a,340,end,false);
        return a;
    }
    @Test public void unseenSpanAndMissingMark() {
        var a=FieldTrial.readScale(image(350,547),600,800,true);
        assertEquals(884,a.spanMm(),.01);
        assertThrows(FieldTrial.Retry.class,()->FieldTrial.readScale(image(370,547),600,800,true));
        assertThrows(FieldTrial.Retry.class,()->FieldTrial.readScale(image(350,105),600,800,true));
        byte[] extra=image(350,547);
        dot(extra,55,699,true);
        assertThrows(FieldTrial.Retry.class,()->FieldTrial.readScale(extra,600,800,true));
    }
    @Test public void oldUnverifiedPairIsRefused() {
        byte[] legacy=image(350,105);
        dot(legacy,340,659,false);
        assertThrows(FieldTrial.Retry.class,()->FieldTrial.readScale(legacy,600,800,true));
    }

    @Test public void eachEndMustAgreeWithReference() {
        for(int[] ys:new int[][]{{255,509},{245,522},{245,506},{247,521}}) {
            byte[] a=image(350,105);
            dot(a,340,ys[0],false); dot(a,340,ys[1],false);
            dot(a,340,659,false);
            assertThrows(FieldTrial.Retry.class,()->FieldTrial.readScale(a,600,800,true));
        }
    }

    @Test public void onePixelOnEachCheckIsWithinTolerance() {
        byte[] a=image(350,105);
        for(int y:new int[]{246,518,659}) dot(a,340,y,false);
        assertEquals(1108,FieldTrial.readScale(a,600,800,true).spanMm(),.01);
    }

    @Test public void rangeAndSpacingAreIndependent() {
        var t=FieldTrial.readScale(image(350,654),600,800,true);
        assertEquals(1098,t.spanMm(),.01);
        byte[] shortSpan=image(350,415);
        dot(shortSpan,340,245,false);
        dot(shortSpan,340,275,false);
        assertThrows(FieldTrial.Retry.class,()->FieldTrial.readScale(shortSpan,600,800,true));
    }

    @Test public void closedIsNotProofBeforeStop() {
        ReleaseCheck s=new ReleaseCheck();
        assertNull(s.closed(1));
        s.opened();
        assertNull(s.closed(5));
        s.stop("Pause",15);
        assertNull(s.closed(20));
    }
    @Test public void elapsedFromFirstStop() {
        ReleaseCheck s=new ReleaseCheck();
        s.opened(); s.stop("Pause",50); s.stop("Stop",90);
        assertEquals("Pause to CLOSED: 56 ms",s.closed(106));
        assertNull(s.closed(109));
    }

    @Test public void rotatesAndRequiresConsecutiveFrames() {
        FieldTrial t=new FieldTrial(true,null,null);
        byte[] input=PosePipeline.rotate(image(350,547),600,800,270);
        assertNull(t.sample(input,800,600,90,20,()->true));
        assertNull(t.sample(new byte[input.length],800,600,90,620,()->true));
        assertNull(t.sample(input,800,600,90,1220,()->true));
        assertTrue(t.sample(input,800,600,90,1820,()->true).contains("884.0 mm"));
        assertNull(t.sample(input,800,600,90,2420,()->true));
    }
    @Test public void moveCancelAndChangeOptics() {
        FieldTrial t=new FieldTrial(true,null,null);
        byte[] a=image(350,547);
        assertNull(t.sample(a,600,800,0,10,()->true));
        assertNull(t.sample(image(350,559),600,800,0,510,()->true));
        assertNull(t.sample(a,600,800,0,1010,()->false));
        assertThrows(IllegalStateException.class,()->t.sample(a,600,800,180,1510,()->true));
        assertNull(t.sample(a,600,800,0,2010,()->true));
    }

    private PosePipeline.Observation pose(boolean side,boolean flat) {
        double[][] xy=new double[33][2],conf=new double[33][2];
        for(int i=0;i<33;i++) {
            xy[i]=new double[]{340,150};
            conf[i]=new double[]{.94,.96};
        }
        xy[0]=new double[]{side?381:340,96};
        for(int k=0;k<2;k++) {
            int dir=k==0?1:-1;
            xy[11+k]=new double[]{340+dir*(side?5:85),200};
            xy[23+k]=new double[]{340+dir*(side?4:51),400};
            xy[25+k][1]=560;
            xy[27+k][1]=716;
        }
        float[] mask=new float[600*800];
        for(int y=60;y<740;y++) {
            // Widths at 270 and 340 are independent raster truth.
            int half=side?55:85;
            if(!flat) half+=Math.max(0,14-Math.abs(y-270)/2)-Math.max(0,11-Math.abs(y-340)/2);
            java.util.Arrays.fill(mask,y*600+340-half,y*600+340+half,1f);
        }
        return new PosePipeline.Observation(xy,conf,mask);
    }

    @Test public void standingNeedsOneCompleteSideAndOrderedJoints() {
        var p=pose(true,true);
        p.confidence[25][0]=.1;
        assertTrue(BodySection.standingEvidence(p,600,800));
        p.confidence[28][1]=.5;
        assertFalse(BodySection.standingEvidence(p,600,800));
        p.confidence[28][1]=.95;
        p.xy[26][1]=p.xy[28][1]+1;
        assertFalse(BodySection.standingEvidence(p,600,800));
        p.xy[26][1]=560;
        p.xy[0][1]=Double.NaN;
        assertFalse(BodySection.standingEvidence(p,600,800));
    }

    @Test public void coherentMaskDoesNotExcuseImplausibleLegs() {
        var p=pose(false,false);
        p.xy[25][1]=p.xy[27][1]+1;
        p.xy[26][1]=p.xy[28][1]+1;
        assertThrows(FieldTrial.Retry.class,()->BodySection.axis(p,600,800,false,false));
        assertThrows(FieldTrial.Retry.class,()->BodySection.axis(p,600,800,false,true));
    }

    private FieldTrial.Scale scale(boolean marked) {
        byte[] a=new byte[600*800*3];
        for(int y:new int[]{100,350,600}) dot(a,60,y,true);
        if(marked) {dot(a,340,270,false); dot(a,340,340,false);}
        return FieldTrial.readScale(a,600,800,false);
    }

    private byte[] outline(boolean side,boolean flat) {
        byte[] rgb=new byte[600*800*3];
        float[] mask=pose(side,flat).mask;
        for(int i=0;i<mask.length;i++) if(mask[i]>.5)
            rgb[3*i]=rgb[3*i+1]=rgb[3*i+2]=(byte)200;
        return rgb;
    }

    @Test public void requireImageEvidence() {
        var p=pose(false,true);
        assertThrows(FieldTrial.Retry.class,()->BodySection.read(
                new byte[600*800*3],p,600,800,scale(true),false));
        byte[] rgb=outline(false,true);
        rgb[3*(270*600+257)]=0;
        assertThrows(FieldTrial.Retry.class,()->BodySection.read(rgb,p,600,800,scale(true),false));
        for(int i=0;i<5;i++) p.mask[(268+i)*600+254]=1;
        var result=BodySection.read(outline(false,true),p,600,800,scale(true),false);
        assertEquals(340,result.upper().mm(),.01);
    }

    private BodySection.View view(boolean side,boolean marked) {
        return BodySection.read(outline(side,marked),pose(side,marked),600,800,scale(marked),side);
    }

    private PosePipeline.Observation separatedArms() {
        var p=pose(false,true);
        for(int k=0;k<2;k++) {
            int sign=k==0?1:-1;
            p.xy[13+k]=new double[]{340+sign*155,300};
            p.xy[15+k]=new double[]{340+sign*180,380};
            for(int y=265;y<=269;y++) {
                int centre=340+sign*132;
                java.util.Arrays.fill(p.mask,y*600+centre-12,y*600+centre+13,1f);
            }
        }
        return p;
    }

    @Test public void earlyTurnIsNotReportedAsMissingLeg() {
        var early=pose(true,true);
        early.confidence[27][0]=0;
        assertTrue(assertThrows(FieldTrial.Retry.class,()->BodySection.outline(early,600,800,false))
                .getMessage().startsWith("Face camera first"));
        assertEquals(110,BodySection.outline(early,600,800,true).width());
    }

    @Test public void frontSeparatesVisibilityAndAlignmentFailures() {
        for(int i:new int[]{11,23,25,27}) {
            var p=pose(false,true);
            p.confidence[i][0]=.55;
            String region=switch(i) {case 11->"shoulders";case 23->"hips";case 25->"knees";default->"ankles";};
            assertTrue(assertThrows(FieldTrial.Retry.class,()->BodySection.outline(p,600,800,false))
                    .getMessage().contains(region));
        }
        var p=pose(false,true);
        p.xy[28][1]=600;
        assertTrue(assertThrows(FieldTrial.Retry.class,()->BodySection.outline(p,600,800,false))
                .getMessage().contains("feet"));
    }

    @Test public void armHintsSeparateContactMissingAndClutter() {
        var merged=separatedArms();
        java.util.Arrays.fill(merged.mask,267*600+425,267*600+472,1f);
        var missing=separatedArms();
        java.util.Arrays.fill(missing.mask,267*600+450,267*600+500,0f);
        var clutter=separatedArms();
        clutter.mask[267*600+32]=1;
        assertTrue(assertThrows(FieldTrial.Retry.class,()->BodySection.outline(merged,600,800,false))
                .getMessage().startsWith("Arm overlaps"));
        assertTrue(assertThrows(FieldTrial.Retry.class,()->BodySection.outline(missing,600,800,false))
                .getMessage().startsWith("Arm outline missing"));
        assertTrue(assertThrows(FieldTrial.Retry.class,()->BodySection.outline(clutter,600,800,false))
                .getMessage().startsWith("Extra outline"));
    }

    @Test public void armsUpFrontAndSideKeepIndependentWidths() {
        for(boolean side:new boolean[]{false,true}) {
            var p=pose(side,true);
            for(int k=0;k<2;k++) {
                int x=340+(k==0?1:-1)*(side?8:162);
                p.xy[13+k]=new double[]{x,200};
                p.xy[15+k]=new double[]{x,82};
            }
            assertEquals(side?110:170,BodySection.outline(p,600,800,side).width());
        }
    }

    @Test public void detachedArmsExcludedFromOutlineAndNeverFromMetricRules() {
        var p=separatedArms();
        assertEquals(170,BodySection.outline(p,600,800,false).width());
        assertThrows(FieldTrial.Retry.class,()->BodySection.read(outline(false,true),p,600,800,scale(true),false));
        java.util.Arrays.fill(p.mask,267*600+425,267*600+472,1f);
        assertThrows(FieldTrial.Retry.class,()->BodySection.outline(p,600,800,false));
    }

    @Test public void rejectCrossedArmMissingArmAndUnrelatedIsland() {
        var crossed=separatedArms();
        crossed.xy[13][0]=300;
        assertThrows(FieldTrial.Retry.class,()->BodySection.outline(crossed,600,800,false));
        var missing=separatedArms();
        java.util.Arrays.fill(missing.mask,267*600+450,267*600+500,0f);
        assertThrows(FieldTrial.Retry.class,()->BodySection.outline(missing,600,800,false));
        var extra=separatedArms();
        extra.mask[267*600+32]=1;
        assertThrows(FieldTrial.Retry.class,()->BodySection.outline(extra,600,800,false));
    }

    @Test public void automaticTurnKeepsFrontUntilSideFinishesOnce() {
        var pair=new OutlinePair();
        var f=BodySection.outline(pose(false,true),600,800,false);
        var s=BodySection.outline(pose(true,true),600,800,true);
        assertNull(pair.accept(f,100));
        assertNull(pair.accept(f,700));
        assertTrue(pair.side());
        assertThrows(FieldTrial.Retry.class,()->pair.accept(f,1300));
        pair.miss();
        assertTrue(pair.side());
        assertNull(pair.accept(s,3000));
        assertEquals("Front 170 px · Side 110 px",pair.accept(s,3600));
        assertEquals("",pair.progress());
        assertThrows(IllegalStateException.class,()->pair.accept(s,4200));
    }

    @Test public void liveProgressFollowsAcceptedFramesAndClears() {
        var p=new OutlinePair();
        var front=BodySection.outline(pose(false,true),600,800,false);
        var side=BodySection.outline(pose(true,true),600,800,true);
        assertEquals("FRONT 0/2",p.progress());
        p.accept(front,100);
        assertEquals("FRONT 1/2",p.progress());
        p.miss();
        assertEquals("FRONT 0/2",p.progress());
        p.accept(front,700);
        p.accept(front,1300);
        assertEquals("SIDE 0/2",p.progress());
        p.accept(side,1900);
        assertEquals("SIDE 1/2",p.progress());
        p.miss();
        assertEquals("SIDE 0/2",p.progress());
        p.close();
        assertEquals("",p.progress());
    }

    @Test public void outlineOnlyRequiresBothViewsAndCannotReportGirth() {
        var pair=new OutlinePair();
        var front=BodySection.outline(pose(false,true),600,800,false);
        var side=BodySection.outline(pose(true,true),600,800,true);
        assertEquals(170,front.width());
        assertEquals(110,side.width());
        assertThrows(FieldTrial.Retry.class,()->pair.accept(side,10));
        assertNull(pair.accept(front,100));
        pair.miss();
        assertNull(pair.accept(front,700));
        assertFalse(pair.side());
        assertNull(pair.accept(front,1300));
        assertTrue(pair.side());
        assertNull(pair.accept(side,1900));
        String report=pair.accept(side,2500);
        assertEquals("Front 170 px · Side 110 px",report);
        assertThrows(IllegalStateException.class,()->pair.accept(side,3100));
    }

    private OutlinePair frontHeld() {
        var p=pose(false,true);
        java.util.Arrays.fill(p.mask,0,90*600,0f);
        var front=BodySection.outline(p,600,800,false);
        var pair=new OutlinePair();
        pair.accept(front,100);
        pair.accept(front,700);
        return pair;
    }

    @Test public void detachedFloorNoiseCannotChangeScaleOrHideMovement() {
        var p=pose(true,true);
        var clean=BodySection.outline(p,600,800,true);
        p.mask[783*600+340]=1;
        assertEquals(clean,BodySection.outline(p,600,800,true));
        for(int y=600;y<=783;y++) java.util.Arrays.fill(p.mask,y*600+480,y*600+497,1f);
        assertEquals(clean,BodySection.outline(p,600,800,true));
        // A delimited island just below a shorter silhouette must not restore its original span.
        java.util.Arrays.fill(p.mask,680*600,p.mask.length,0f);
        for(int k=0;k<2;k++) p.xy[27+k][1]=658;
        p.mask[722*600+340]=1;
        var s=BodySection.outline(p,600,800,true);
        var pair=frontHeld();
        pair.accept(s,1400);
        assertThrows(FieldTrial.Retry.class,()->pair.accept(s,2000));
    }

    @Test public void followBothLegsAndTheirConnectedFeet() {
        var p=pose(false,true);
        for(int y=440;y<740;y++) java.util.Arrays.fill(p.mask,y*600+305,y*600+375,0f);
        for(int y=740;y<=750;y++) java.util.Arrays.fill(p.mask,y*600+375,y*600+435,1f);
        assertEquals(550,BodySection.outline(p,600,800,false).shoulderToFloor(),0);
        java.util.Arrays.fill(p.mask,500*600,525*600,0f);
        assertThrows(FieldTrial.Retry.class,()->BodySection.outline(p,600,800,false));
    }

    @Test public void raisingHandsAloneDoesNotChangeViewScale() {
        var pair=frontHeld();
        var p=pose(true,true);
        for(int y=10;y<60;y++) java.util.Arrays.fill(p.mask,y*600+338,y*600+351,1f);
        p.xy[15][1]=30;
        var s=BodySection.outline(p,600,800,true);
        assertNull(pair.accept(s,1400));
        assertEquals("Front 170 px · Side 110 px",pair.accept(s,2000));
    }

    @Test public void rejectScaleChangeEvenIfHandHeightCompensates() {
        var pair=frontHeld();
        var p=pose(true,true);
        java.util.Arrays.fill(p.mask,680*600,p.mask.length,0f);
        for(int k=0;k<2;k++) p.xy[27+k][1]=658;
        var s=BodySection.outline(p,600,800,true);
        pair.accept(s,1400);
        assertTrue(assertThrows(FieldTrial.Retry.class,()->pair.accept(s,2000))
                .getMessage().contains("distance"));
        assertTrue(pair.side());
    }

    @Test public void shiftedFrameStillRefusedAtConstantScale() {
        var pair=frontHeld();
        var p=pose(true,true);
        for(double[] point:p.xy) point[1]+=45;
        System.arraycopy(p.mask,0,p.mask,45*600,p.mask.length-45*600);
        java.util.Arrays.fill(p.mask,0,45*600,0f);
        var s=BodySection.outline(p,600,800,true);
        pair.accept(s,1400);
        assertTrue(assertThrows(FieldTrial.Retry.class,()->pair.accept(s,2000))
                .getMessage().contains("height"));
    }

    @Test public void topClippingIncludesHandsAndBottomClippingNamesFeet() {
        for(boolean top:new boolean[]{true,false}) {
            var p=pose(true,true);
            p.mask[(top?5:794)*600+340]=1;
            assertTrue(assertThrows(FieldTrial.Retry.class,()->BodySection.outline(p,600,800,true))
                    .getMessage().contains(top?"hands":"feet"));
        }
    }

    @Test public void sideWindowRespectsEarlierSessionDeadlineAndClassifiesTimeout() {
        var pair=frontHeld();
        assertEquals(25700L,pair.deadline(60000L));
        assertEquals(18000L,pair.deadline(18000L));
        pair.checkTime(25700);
        assertThrows(OutlinePair.SideTimeout.class,()->pair.checkTime(25701));
        assertFalse(assertThrows(IllegalStateException.class,()->pair.checkTime(700))
                instanceof OutlinePair.SideTimeout);
        pair.close();
        assertFalse(assertThrows(IllegalStateException.class,()->pair.checkTime(30000))
                instanceof OutlinePair.SideTimeout);
    }

    @Test public void outlineRejectsBadFrameAndExpiredTurn() {
        var p=pose(false,true);
        assertThrows(FieldTrial.Retry.class,()->BodySection.outline(null,600,800,false));
        assertThrows(FieldTrial.Retry.class,()->BodySection.outline(p,600,800,true));
        p.mask[267*600+51]=1;
        assertThrows(FieldTrial.Retry.class,()->BodySection.outline(p,600,800,false));
        var pair=new OutlinePair();
        var front=BodySection.outline(pose(false,true),600,800,false);
        pair.accept(front,100);
        pair.accept(front,700);
        assertTrue(pair.expired(25701));
        pair.close();
        assertFalse(pair.side());
        assertThrows(IllegalStateException.class,()->pair.accept(front,30000));
    }

    @Test public void automaticAndMarkedViews() {
        var f=view(false,false); var b=view(true,false);
        assertEquals(396,f.upper().mm(),5);
        assertEquals(276,b.upper().mm(),5);
        assertEquals(296,f.waist().mm(),5);
        assertEquals(176,b.waist().mm(),5);
        assertTrue(BodySection.report(f,b).startsWith("Auto"));
        assertTrue(BodySection.report(view(false,true),view(true,true)).startsWith("Marked"));
        assertThrows(FieldTrial.Retry.class,()->BodySection.report(f,view(true,true)));
    }

    @Test public void circleHasKnownPerimeterAndViewsMustMatch() {
        var f=view(false,true);
        var b=view(true,true);
        var r=new BodySection.View(true,true,b.scale(),b.x(),b.shoulder(),b.hip(),f.upper(),f.waist());
        assertTrue(BodySection.report(f,r).contains("1068.1"));
        var bad=new BodySection.View(true,true,b.scale(),b.x(),b.shoulder(),b.hip(),
                new BodySection.Level(200,250),b.waist());
        assertThrows(FieldTrial.Retry.class,()->BodySection.report(f,bad));
    }

    @Test public void refusesAmbiguousAndOccluded() {
        assertThrows(FieldTrial.Retry.class,()->BodySection.read(outline(false,true),pose(false,true),600,800,scale(false),false));
        assertThrows(FieldTrial.Retry.class,()->BodySection.read(outline(true,false),pose(true,false),600,800,scale(false),false));
        var p=pose(false,false);
        p.mask[270*600+125]=1;
        assertThrows(FieldTrial.Retry.class,()->BodySection.read(outline(false,true),p,600,800,scale(true),false));
        p.mask[270*600+125]=0;
        p.xy[15][1]=285;
        assertThrows(FieldTrial.Retry.class,()->BodySection.read(outline(false,true),p,600,800,scale(true),false));
    }

    @Test public void freezePairOnlyOnce() {
        var t=new FieldTrial(false,null,null);
        var f=view(false,true); var s=view(true,true);
        assertThrows(FieldTrial.Retry.class,()->t.acceptView(s,5));
        assertNull(t.acceptView(f,10));
        assertNull(t.acceptView(f,600));
        assertNull(t.acceptView(s,1600));
        assertTrue(t.acceptView(s,2200).contains("Waist"));
        assertThrows(IllegalStateException.class,()->t.acceptView(s,2800));
    }

    @Test public void staleAndMissingOpenCannotConfirmRelease() {
        ReleaseCheck a=new ReleaseCheck();
        a.stop("Timeout",100);
        a.opened();
        assertNull(a.closed(105));
        ReleaseCheck b=new ReleaseCheck();
        b.opened();
        b.stop("Timeout",150);
        assertNull(b.closed(149));
    }
}
