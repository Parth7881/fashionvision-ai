package ai.fashionvision.gridprobe

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.view.View
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat

/** Passive view. Only GridActivity can bind the camera. */
class ProbePanel(context: Context) : LinearLayout(context) {
    val holder = FrameLayout(context)
    val caption = label(19f)
    val status = label(15f)
    val stream = button(R.string.stream_button)
    val markers = button(R.string.marker_button)
    val action = button(R.string.start)
    private val details = ScrollView(context)

    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private fun label(size: Float) = TextView(context).apply {
        textSize = size
        setTextColor(Color.rgb(24,46,72))
        setPadding(0,dp(4),0,dp(6))
    }

    private fun button(title: Int) = Button(context).apply {
        setText(title)
        isAllCaps = false
        textSize = 17f
        minHeight = dp(54)
    }

    init {
        orientation = VERTICAL
        setBackgroundColor(Color.rgb(233,240,245))
        setPadding(dp(18),dp(10),dp(18),dp(12))
        ViewCompat.setOnApplyWindowInsetsListener(this) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            view.setPadding(bars.left+dp(18),bars.top+dp(10),bars.right+dp(18),bars.bottom+dp(12))
            insets
        }
        val content = LinearLayout(context).apply { orientation = VERTICAL }
        details.isFillViewport = true
        details.addView(content)
        addView(details, LayoutParams(-1,0,1f))
        content.addView(label(22f).apply {
            setText(R.string.probe_title)
            setTypeface(null,Typeface.BOLD)
        })
        content.addView(label(14f).apply { setText(R.string.scene_notice) })
        holder.setBackgroundColor(Color.rgb(31,46,62))
        content.addView(holder, LayoutParams(-1,dp(144),1f))
        caption.setTypeface(null, Typeface.BOLD)
        content.addView(caption)
        content.addView(status)
        markers.setTextColor(Color.WHITE)
        markers.setBackgroundColor(Color.rgb(35,82,131))
        addView(markers, LayoutParams(-1,-2))
        addView(stream, LayoutParams(-1,-2))
        addView(action, LayoutParams(-1,-2))
        idle(context.getString(R.string.stream_ready))
    }

    fun clearReadings() {
        holder.removeAllViews()
        idle(context.getString(R.string.stream_ready))
    }

    fun active() {
        holder.visibility = View.VISIBLE
        stream.visibility = View.GONE
        markers.visibility = View.GONE
        action.setText(R.string.stop)
        status.setText(R.string.starting)
        details.scrollTo(0,0)
    }

    fun idle(message: String) {
        holder.visibility = View.GONE
        stream.visibility = View.VISIBLE
        markers.visibility = View.VISIBLE
        action.setText(R.string.start)
        caption.setText(R.string.off)
        status.text = message
        details.scrollTo(0,0)
    }
}
