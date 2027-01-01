package ai.fashionvision.inferenceprobe;

import android.app.Activity;
import android.app.Instrumentation;
import android.os.Bundle;
import android.content.pm.PackageManager;
import java.io.DataInputStream;
import java.util.Arrays;
import ai.fashionvision.store.BuildConfig;

/** In-memory RGB, real app assets and Android CPU interpreters. No Flutter login. */
public final class StoreReplay extends Instrumentation {
    @Override public void onCreate(Bundle args) { super.onCreate(args); start(); }

    @Override public void onStart() {
        Bundle reply = new Bundle();
        int code = Activity.RESULT_CANCELED;
        try {
            if (!BuildConfig.SURVEY.isEmpty() || getTargetContext().checkSelfPermission(
                    android.Manifest.permission.CAMERA)==PackageManager.PERMISSION_GRANTED)
                throw new AssertionError("Use camera-free build");
            try (var pipeline = EmptySession.open(getTargetContext().getAssets(), false,false,true)) {
                var trial = pipeline.field();
                trial.useStation(StationScale.parse("2000,2000,1,1,500"));
                int[][] saved = new int[1][];
                trial.onSections(value -> saved[0]=value);
                byte[] rgb = new byte[800*960*3];
                for (int i=0;i<5;i++) {
                    String file = i==0 ? "missing.rgb" : i<3 ? "front.rgb" : "side.rgb";
                    try (var input = new DataInputStream(getContext().getAssets().open(file))) {
                        input.readFully(rgb);
                        if(input.read()!=-1) throw new AssertionError("fixture");
                        var report = trial.sample(rgb,800,960,0,100+600L*i,()->true);
                        if((i==4)!=(report!=null) || (i==4)!=(saved[0]!=null))
                            throw new AssertionError("progress "+i);
                    } finally { Arrays.fill(rgb,(byte)0); }
                }
                int[] expected={3671,2995,3671,2995,2512,1836,2512,1836};
                for(int i=0;i<8;i++) if(Math.abs(saved[0][i]-expected[i])>30)
                    throw new AssertionError("span "+i);
                reply.putString("synthetic",Arrays.toString(saved[0]));
                code=Activity.RESULT_OK;
            }
        } catch(Throwable error) {
            reply.putString("failure",error.getClass().getSimpleName()
                + (error instanceof AssertionError ? " "+error.getMessage() : ""));
        }
        finish(code,reply);
    }
}
