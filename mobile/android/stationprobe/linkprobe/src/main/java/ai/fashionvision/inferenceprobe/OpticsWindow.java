package ai.fashionvision.inferenceprobe;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.StringJoiner;

/** One short empty-scene run. Match only analysed frames, in either callback order.
 * Exact metadata equality is a diagnostic, not a certificate of calibration. */
final class OpticsWindow {
    record Config(Float zoom,Float focus,Float focal,String crop,Integer correction,String lens) {}
    private final Map<Long,Config> results=new LinkedHashMap<>();
    private final Map<Long,String> frames=new LinkedHashMap<>();
    private boolean invalid,closed;
    private static final int MAX_CAPTURES=1024, MAX_FRAMES=32;

    synchronized void capture(long ns,Config value) {
        if(closed) return;
        if(ns<=0 || results.size()>=MAX_CAPTURES || value==null
                || results.put(ns,value)!=null) invalid=true;
    }
    synchronized void frame(long ns,String geometry) {
        if(closed) return;
        if(ns<=0 || frames.size()>=MAX_FRAMES || geometry==null
                || frames.put(ns,geometry)!=null) invalid=true;
    }
    private static Float positive(Float v,boolean zeroOk) {
        return v!=null && Float.isFinite(v) && (zeroOk?v>=0:v>0) ? v : null;
    }
    synchronized String finish() {
        if(closed) return "";
        closed=true;
        try {
            String[] names={"zoom","focus","focal length","crop","correction","lens","stream"};
            Object[] baseline=new Object[names.length];
            boolean[] drift=new boolean[names.length],unknown=new boolean[names.length];
            int matched=0;
            for(var f:frames.entrySet()) {
                Config c=results.get(f.getKey());
                if(c==null) continue;
                matched++;
                Object[] data={positive(c.zoom,false),positive(c.focus,true),positive(c.focal,false),
                        c.crop,c.correction,c.lens,f.getValue()};
                for(int i=0;i<data.length;i++) {
                    if(data[i]==null) unknown[i]=true;
                    else if(baseline[i]==null) baseline[i]=data[i];
                    else if(!baseline[i].equals(data[i])) drift[i]=true;
                }
            }
            StringJoiner changed=new StringJoiner(", "),missing=new StringJoiner(", ");
            for(int i=0;i<names.length;i++) {
                if(drift[i]) changed.add(names[i]);
                if(unknown[i]) missing.add(names[i]);
            }
            boolean incomplete=invalid || matched!=frames.size() || matched<3;
            String status="Optics "+matched+"/"+frames.size();
            if(incomplete) status+=" · incomplete";
            if(changed.length()>0) status+=" · changed "+changed;
            if(missing.length()>0) status+=" · missing "+missing;
            if(!incomplete && changed.length()==0 && missing.length()==0)
                status+=" · reported settings unchanged";
            return status+"\nCalibration unverified.";
        } finally {
            frames.clear();
            results.clear();
        }
    }
}
