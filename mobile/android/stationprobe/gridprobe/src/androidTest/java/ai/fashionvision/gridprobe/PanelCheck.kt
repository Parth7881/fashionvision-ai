package ai.fashionvision.gridprobe

import android.content.Context
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.ContextThemeWrapper
import android.view.View
import android.view.View.MeasureSpec

/** Render only detached test views. No activity, camera, screen readback or file. */
object PanelCheck {
    fun verify(base: Context): Int {
        var passed = 0
        for ((width,height,font) in listOf(Triple(360,720,1f),Triple(320,520,1.5f),Triple(640,320,1f))) {
            val config = Configuration(base.resources.configuration).apply {
                fontScale = font
                densityDpi = 240
            }
            val ctx = ContextThemeWrapper(base.createConfigurationContext(config),
                android.R.style.Theme_Material_Light_NoActionBar)
            val panel = ProbePanel(ctx)
            val density = ctx.resources.displayMetrics.density
            val w = (width*density).toInt()
            val h = (height*density).toInt()
            val image = Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888)
            try {
                repeat(5) { phase ->
                    if (phase == 1 || phase == 3) {
                        panel.active()
                        panel.caption.text = ctx.getString(R.string.stream_remaining, 8)
                        panel.status.setText(R.string.stream_running)
                        if (phase==3) {
                            panel.caption.text = ctx.getString(R.string.marker_remaining,4)
                            panel.status.text = "Markers shifted · use a stable support"
                        }
                    }
                    if (phase==4) panel.idle("6/7 · Check top markers\n0/148 full sets · 0 aligned · max 90 ms")
                    if (phase == 2) panel.idle(StreamReport(null,210,210,29.9,48,
                        Delivery(1920,1440,0,0,1920,1440,90),null).text())
                    panel.measure(MeasureSpec.makeMeasureSpec(w,MeasureSpec.EXACTLY),
                        MeasureSpec.makeMeasureSpec(h,MeasureSpec.EXACTLY))
                    panel.layout(0,0,w,h)
                    panel.draw(Canvas(image))
                    check(panel.action.height >= 48*density && panel.action.bottom <= h)
                    check(panel.action.top > 0 && panel.action.right <= w)
                    if (phase == 1 || phase == 3) {
                        check(panel.holder.height > 0 && panel.stream.visibility == View.GONE)
                        check(panel.markers.visibility == View.GONE)
                        check(panel.action.text == ctx.getString(R.string.stop))
                    } else {
                        check(panel.holder.visibility == View.GONE && panel.stream.visibility == View.VISIBLE)
                        check(panel.caption.text == ctx.getString(R.string.off))
                        check(panel.stream.height >= 48*density && panel.stream.bottom <= panel.action.top)
                        check(panel.stream.top > 0 && panel.stream.right <= w)
                        check(panel.markers.visibility == View.VISIBLE && panel.markers.top > 0)
                        check(panel.markers.height >= 48*density && panel.markers.bottom <= panel.stream.top)
                    }
                    panel.clearReadings()
                    check(panel.status.text == ctx.getString(R.string.stream_ready))
                    check(panel.caption.text == ctx.getString(R.string.off))
                    check(panel.holder.childCount == 0 && panel.holder.visibility == View.GONE)
                    passed++
                }
            } finally { image.recycle() }
        }
        return passed
    }
}
