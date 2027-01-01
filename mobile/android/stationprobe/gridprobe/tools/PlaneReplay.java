import ai.fashionvision.gridprobe.AnalysisPlane;
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;

/** Local synthetic test pipe. Outside the Android source sets. */
class PlaneReplay {
    public static void main(String[] args) throws IOException {
        var source = new DataInputStream(new BufferedInputStream(System.in));
        var out = new DataOutputStream(new BufferedOutputStream(System.out));
        for (int i = 0; i < 48; ++i) {
            int width = source.readInt();
            int height = source.readInt();
            int stride = source.readInt();
            int row = source.readInt();
            int rotation = source.readInt();
            var plane = new AnalysisPlane(width + 11, height + 15, 3, 6,
                                          width + 3, height + 6, rotation);
            if (stride < 1 || stride > 2 || row != (width + 11) * stride + 19)
                throw new IOException("Invalid synthetic layout");
            var raw = ByteBuffer.wrap(source.readNBytes((height + 15) * row + 7));
            raw.position(7);
            var pixels = plane.read(raw, row, stride);
            out.writeInt(plane.getUprightWidth());
            out.writeInt(plane.getUprightHeight());
            out.write(pixels);
            out.flush();
        }
    }
}
