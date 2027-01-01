package ai.fashionvision.inferenceprobe;

import java.io.*;
import java.nio.ByteBuffer;
import java.util.Arrays;

/** Desktop test only. The Python peer supplies generated RGB and pinned LiteRT tensors.
 * Run the actual Android detector preprocessing, pose decoder and FieldTrial pipeline. */
public final class FitReplay {
    private static final DataInputStream in=new DataInputStream(new BufferedInputStream(System.in));
    private static final DataOutputStream out=new DataOutputStream(new BufferedOutputStream(System.out));

    private static float[][] infer(float[] input) {
        try {
            byte[] bytes=new byte[input.length*4];
            ByteBuffer.wrap(bytes).asFloatBuffer().put(input);
            out.writeInt(input.length);
            out.write(bytes);
            out.flush();
            int count=in.readInt();
            if(count!=2 && count!=4) throw new IOException("tensor count");
            float[][] response=new float[count][];
            for(int i=0;i<count;i++) {
                int size=in.readInt();
                if(size<=0 || size>256*256*4) throw new IOException("tensor size");
                response[i]=new float[size];
                ByteBuffer.wrap(in.readNBytes(4*size)).asFloatBuffer().get(response[i]);
            }
            return response;
        } catch(IOException ex) { throw new UncheckedIOException(ex); }
    }

    public static void main(String[] args) throws IOException {
        if(!ai.fashionvision.linkprobe.BuildConfig.METRIC_LAB)
            throw new IllegalStateException("Build metric lab first");
        boolean paired=Arrays.equals(args,new String[]{"--paired"});
        for(int angle:new int[]{0,90,270}) {
            try(var trial=new FieldTrial(false,FitReplay::infer,FitReplay::infer)) {
                trial.useStation(paired?StationScale.parseLab("P2040,1750,1990,2,1000")
                        :StationScale.parse("2000,2000,1,1,500"));
                int[][] recorded=new int[1][];
                if(!paired) trial.onSections(data->recorded[0]=data);
                for(int frame=0;frame<5;frame++) {
                    out.writeInt(-1);
                    out.writeInt(angle);
                    out.writeInt(frame);
                    out.flush();
                    byte[] rgb=new byte[800*960*3];
                    in.readFully(rgb);
                    String result;
                    try {
                        result=trial.sample(rgb,angle==0?800:960,angle==0?960:800,
                                angle,100+600L*frame,()->true);
                    } finally { Arrays.fill(rgb,(byte)0); }
                    if(frame==0 && !trial.hint.startsWith("Show three pink"))
                        throw new AssertionError("Missing reference accepted");
                    if(frame<4 && (result!=null || trial.turning()!=(frame>=2)))
                        throw new AssertionError("Unexpected progression: "+trial.hint);
                    if(frame<4 && recorded[0]!=null) throw new AssertionError("early result");
                    if(frame==4) {
                        if(result==null || !trial.progress().isEmpty()) throw new AssertionError(trial.hint);
                        if(!paired) {
                            if(recorded[0]==null || recorded[0].length!=8) throw new AssertionError("missing spans");
                            result+="\nSections "+Arrays.toString(recorded[0]);
                        }
                        byte[] text=result.getBytes(java.nio.charset.StandardCharsets.UTF_8);
                        out.writeInt(-2);
                        out.writeInt(text.length);
                        out.write(text);
                        out.flush();
                    }
                }
            }
        }
        out.writeInt(0);
        out.flush();
    }
}
