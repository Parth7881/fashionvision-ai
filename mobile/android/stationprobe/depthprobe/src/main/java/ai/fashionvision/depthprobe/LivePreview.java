package ai.fashionvision.depthprobe;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ImageFormat;
import android.graphics.Outline;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.RectF;
import android.media.Image;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.AttributeSet;
import android.view.View;
import android.view.ViewOutlineProvider;

import com.google.ar.core.Coordinates2d;
import com.google.ar.core.Frame;
import com.google.ar.core.Session;
import com.google.ar.core.exceptions.NotYetAvailableException;

import java.util.Arrays;
import java.util.concurrent.atomic.AtomicBoolean;

/** Rear camera framing aid for the active probe. UI owns the bitmap and overlay. */
public final class LivePreview extends View {
    private record Viewport(int rotation, int width, int height) {}
    private volatile Viewport viewport;
    private volatile Object owner;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final RectF bounds = new RectF();
    private final float dp = getResources().getDisplayMetrics().density;
    private final Runnable expire = this::clear;
    private final Handler main = new Handler(Looper.getMainLooper());
    private Bitmap bitmap;
    private boolean visibleFrame;
    private float aimX, aimY;
    private int shown;
    private long started;

    public LivePreview(Context context, AttributeSet attrs) {
        super(context, attrs);
        setOutlineProvider(new ViewOutlineProvider() {
            @Override public void getOutline(View view, Outline outline) {
                outline.setRoundRect(0, 0, view.getWidth(), view.getHeight(), 18 * dp);
            }
        });
        setClipToOutline(true);
        setContentDescription(getResources().getString(R.string.preview));
    }

    void begin(Object token) {
        end();
        shown = 0;
        owner = token;
        started = SystemClock.elapsedRealtime();
        refreshSize();
        postDelayed(this::invalidate, 1200);
    }

    void end() {
        owner = null;
        clear();
    }

    int displayed() { return shown; }

    private void clear() {
        removeCallbacks(expire);
        if (visibleFrame) bitmap.eraseColor(Color.BLACK);
        visibleFrame = false;
        invalidate();
    }

    @Override protected void onDetachedFromWindow() {
        end();
        super.onDetachedFromWindow();
    }

    @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) {
        refreshSize();
    }

    private void refreshSize() {
        if (getDisplay() == null || getWidth() == 0 || getHeight() == 0) return;
        Viewport next = new Viewport(getDisplay().getRotation(), getWidth(), getHeight());
        if (!next.equals(viewport)) {
            viewport = next;
            clear();
        }
    }

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        bounds.set(0,0,getWidth(),getHeight());
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(0xff152b40);
        canvas.drawRoundRect(bounds, 18*dp, 18*dp, paint);
        if (!visibleFrame) {
            paint.setColor(0xffd8e8f6);
            paint.setTextSize(15*dp);
            paint.setTextAlign(Paint.Align.CENTER);
            int label = owner == null ? R.string.preview_idle
                    : SystemClock.elapsedRealtime()-started < 1100
                    ? R.string.preview_starting : R.string.preview_wait;
            canvas.drawText(getResources().getString(label), getWidth()/2f, getHeight()/2f+5*dp, paint);
            return;
        }
        canvas.drawBitmap(bitmap, null, bounds, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeCap(Paint.Cap.ROUND);
        float x = aimX*getWidth(), y = aimY*getHeight();
        for (int pass=0; pass<2; pass++) {
            paint.setColor(pass == 0 ? 0xaa102436 : Color.WHITE);
            paint.setStrokeWidth((pass == 0 ? 4 : 2)*dp);
            canvas.drawCircle(x,y,19*dp,paint);
            canvas.drawLine(x-6*dp,y,x+6*dp,y,paint);
            canvas.drawLine(x,y-6*dp,x,y+6*dp,paint);
        }
    }

    private static DepthPatch.Plane channel(Image image, int i) {
        Image.Plane p = image.getPlanes()[i];
        int div = i == 0 ? 1 : 2;
        return new DepthPatch.Plane(p.getBuffer(), (image.getWidth()+div-1)/div,
                (image.getHeight()+div-1)/div, p.getRowStride(), p.getPixelStride(), 1);
    }

    /** One producer per session. Drop frames while the UI is busy. */
    final class Feed {
        private final AtomicBoolean pending = new AtomicBoolean();
        private Viewport configured;
        private long next, previous;
        private final int[] pixels = new int[384*384];

        void configure(Session session) {
            Viewport size = viewport;
            if (size != null && size != configured) {
                session.setDisplayGeometry(size.rotation, size.width, size.height);
                configured = size;
            }
        }

        void offer(Frame frame, Object token, long now) {
            Viewport size = configured;
            long stamp = frame.getTimestamp();
            if (token != owner || size == null || now < next || stamp <= previous
                    || !pending.compareAndSet(false,true)) return;
            next = now + 80;
            boolean queued = false;
            try {
                float scale = 384f / Math.max(size.width, size.height);
                int w = Math.max(1, Math.round(size.width*scale));
                int h = Math.max(1, Math.round(size.height*scale));
                float[] imagePoints = new float[6], target = new float[2];
                frame.transformCoordinates2d(Coordinates2d.VIEW_NORMALIZED,
                        new float[]{0,0, 1,0, 0,1}, Coordinates2d.IMAGE_PIXELS, imagePoints);
                frame.transformCoordinates2d(Coordinates2d.TEXTURE_NORMALIZED,
                        new float[]{0.5f,0.5f}, Coordinates2d.VIEW_NORMALIZED, target);
                if (!(target[0]>=0 && target[0]<=1 && target[1]>=0 && target[1]<=1)) return;
                try (Image image = frame.acquireCameraImage()) {
                    if (image.getFormat() != ImageFormat.YUV_420_888 || image.getPlanes().length != 3
                            || !image.getCropRect().equals(new Rect(0,0,image.getWidth(),image.getHeight())))
                        return;
                    PreviewPixels.fill(pixels,w,h,imagePoints,channel(image,0),channel(image,1),channel(image,2));
                }
                long prior = previous;
                previous = stamp;
                queued = main.post(() -> {
                    try {
                        refreshSize();
                        long at = SystemClock.elapsedRealtime();
                        if (owner != token || size != viewport
                                || !PreviewPixels.current(now,at,stamp,prior)) return;
                        if (bitmap == null || bitmap.getWidth() != w || bitmap.getHeight() != h)
                            bitmap = Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
                        bitmap.setPixels(pixels,0,w,0,0,w,h);
                        aimX = target[0];
                        aimY = target[1];
                        visibleFrame = true;
                        shown++;
                        removeCallbacks(expire);
                        postDelayed(expire, PreviewPixels.EXPIRY_MS-(at-now));
                        invalidate();
                    } finally {
                        release();
                    }
                });
            } catch (NotYetAvailableException unavailable) {
                // Skip this image. Any previous preview expires independently.
            } finally {
                if (!queued) release();
            }
        }

        private void release() {
            Arrays.fill(pixels, 0);
            pending.set(false);
        }
    }
}
