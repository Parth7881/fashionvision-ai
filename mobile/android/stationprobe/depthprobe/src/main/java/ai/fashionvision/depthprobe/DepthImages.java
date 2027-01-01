package ai.fashionvision.depthprobe;

import android.media.Image;

final class DepthImages {
    private DepthImages() {}
    static boolean fullFrame(Image image) {
        android.graphics.Rect crop = image.getCropRect();
        return crop.left == 0 && crop.top == 0 && crop.right == image.getWidth()
                && crop.bottom == image.getHeight();
    }

    static DepthPatch.Plane plane(Image image, int bytes) {
        Image.Plane[] planes = image.getPlanes();
        if (planes.length != 1) throw new IllegalArgumentException();
        Image.Plane p = planes[0];
        return new DepthPatch.Plane(p.getBuffer(), image.getWidth(), image.getHeight(),
                p.getRowStride(), p.getPixelStride(), bytes);
    }
}
