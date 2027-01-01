package ai.fashionvision.stationprobe

import android.Manifest
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Typeface
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowManager
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.core.UseCase
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicLong

private const val CREAM = 0xFFFFF7EF.toInt()
private const val ESPRESSO = 0xFF3E2C23.toInt()
private const val PEACH = 0xFFE99A6C.toInt()
private const val MUTED = 0xFFD9CCC2.toInt()
private const val SESSION_LIMIT_MS = 180_000L
private const val STALL_TIMEOUT_MS = 5_000L
private const val WATCHDOG_PERIOD_MS = 1_000L

class MainActivity : ComponentActivity() {

    private val ui = Handler(Looper.getMainLooper())

    /** Bumped on every start and every stop; the analyzer thread reads it to self-invalidate. */
    private val sessionId = AtomicInteger(0)
    private val framesSeen = AtomicLong(0L)
    private val lastFrameAt = AtomicLong(0L)

    private lateinit var previewHolder: FrameLayout
    private lateinit var statusView: TextView
    private lateinit var readoutView: TextView
    private lateinit var startButton: Button
    private lateinit var stopButton: Button

    private var previewView: PreviewView? = null
    private var executor: ExecutorService? = null
    private var provider: ProcessCameraProvider? = null
    private var preview: Preview? = null
    private var analysis: ImageAnalysis? = null
    private var running = false

    private val watchdog = Runnable { checkFrameFlow() }

    private val permission =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            // Never auto-start: the grant may land after the app returned from the background.
            if (granted) show("Camera access granted. Press Start when the scene is empty.")
            else show("Camera access denied. Allow it in system settings, then press Start.")
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE)
        setContentView(buildUi())
        show("Idle. Point the station at the empty scene, then press Start.")
    }

    private fun buildUi(): View {
        val pad = dp(20)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(CREAM)
        }
        ViewCompat.setOnApplyWindowInsetsListener(root) { v, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout()
            )
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            insets
        }

        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, 0)
        }
        content.addView(label("Station Probe", 24f, true))
        content.addView(
            label(
                "Camera diagnostics only: frame flow, light level and coarse scene change. " +
                    "Not pose, depth, fit or body measurement. Empty scene only — do not aim at people.",
                14f, false
            )
        )

        val landscape = resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE
        previewHolder = FrameLayout(this).apply {
            setBackgroundColor(MUTED)
            visibility = View.INVISIBLE
        }
        content.addView(
            previewHolder,
            LinearLayout.LayoutParams(MATCH_PARENT, dp(if (landscape) 150 else 220)).apply {
                topMargin = dp(12)
                bottomMargin = dp(4)
            }
        )

        content.addView(label("Status", 16f, true))
        statusView = label("", 14f, false)
        content.addView(statusView)
        content.addView(label("Readings", 16f, true))
        readoutView = label("—", 14f, false).apply { typeface = Typeface.MONOSPACE }
        content.addView(readoutView)

        val scroll = ScrollView(this).apply {
            isFillViewport = true
            addView(content, ViewGroup.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
        root.addView(scroll, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f))

        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(pad, dp(12), pad, pad)
        }
        startButton = button("Start probe") { start() }
        stopButton = button("Stop probe") { stop("Stopped. Press Start for a fresh session.") }
        row.addView(startButton, LinearLayout.LayoutParams(0, dp(52), 1f).apply { marginEnd = dp(10) })
        row.addView(stopButton, LinearLayout.LayoutParams(0, dp(52), 1f))
        root.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))

        updateButtons()
        return root
    }

    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()

    private fun label(value: String, sizeSp: Float, bold: Boolean) = TextView(this).apply {
        text = value
        setTextColor(ESPRESSO)
        setTextSize(TypedValue.COMPLEX_UNIT_SP, sizeSp)
        if (bold) setTypeface(null, Typeface.BOLD)
        setPadding(0, dp(6), 0, 0)
    }

    private fun button(value: String, onClick: () -> Unit) = Button(this).apply {
        text = value
        isAllCaps = false
        gravity = Gravity.CENTER
        minHeight = dp(48)
        setTextSize(TypedValue.COMPLEX_UNIT_SP, 16f)
        setTextColor(ESPRESSO)
        setOnClickListener { onClick() }
    }

    private fun updateButtons() {
        startButton.isEnabled = !running
        stopButton.isEnabled = running
        startButton.setBackgroundColor(if (running) MUTED else PEACH)
        stopButton.setBackgroundColor(if (running) PEACH else MUTED)
    }

    private fun show(message: String) {
        statusView.text = message
    }

    private fun start() {
        if (running) return
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA)
            != PackageManager.PERMISSION_GRANTED
        ) {
            show("Camera access is needed for this session only. Answer the system prompt.")
            permission.launch(Manifest.permission.CAMERA)
            return
        }

        val id = sessionId.incrementAndGet()
        running = true
        framesSeen.set(0L)
        lastFrameAt.set(SystemClock.elapsedRealtime())
        readoutView.text = "—"
        attachPreview()
        updateButtons()
        show("Starting camera…")

        val exec = executor ?: Executors.newSingleThreadExecutor().also { executor = it }
        val future = ProcessCameraProvider.getInstance(this)
        future.addListener({
            if (id != sessionId.get() || isFinishing || isDestroyed) return@addListener
            try {
                bind(future.get(), id, exec)
            } catch (t: Throwable) {
                fail("Camera unavailable (${t.javaClass.simpleName}). Press Start to retry.")
            }
        }, ContextCompat.getMainExecutor(this))

        ui.postDelayed(watchdog, WATCHDOG_PERIOD_MS)
        ui.postDelayed({
            if (id == sessionId.get()) stop("Session limit reached (3 min). Press Start for a fresh session.")
        }, SESSION_LIMIT_MS)
    }

    private fun bind(cameraProvider: ProcessCameraProvider, id: Int, exec: ExecutorService) {
        val view = previewView ?: return
        val previewUseCase = Preview.Builder().build()
            .also { it.setSurfaceProvider(view.surfaceProvider) }
        val analysisUseCase = ImageAnalysis.Builder()
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
            .build()
        analysisUseCase.setAnalyzer(exec, FrameAnalyzer(id))
        try {
            // Only this probe's use cases are bound or unbound; nothing else is touched.
            cameraProvider.bindToLifecycle(
                this, CameraSelector.DEFAULT_BACK_CAMERA, previewUseCase, analysisUseCase
            )
        } catch (t: Throwable) {
            analysisUseCase.clearAnalyzer()
            fail("Could not bind the camera (${t.javaClass.simpleName}). Press Start to retry.")
            return
        }
        provider = cameraProvider
        preview = previewUseCase
        analysis = analysisUseCase
        show("Running. Diagnostics only — not a readiness, pose, depth or fit signal.")
    }

    private fun checkFrameFlow() {
        if (!running) return
        val idle = SystemClock.elapsedRealtime() - lastFrameAt.get()
        if (idle > STALL_TIMEOUT_MS) {
            fail(
                if (framesSeen.get() == 0L) {
                    "No frames in 5 s. Check the lens cover or another app holding the camera, then press Start."
                } else {
                    "Frames stopped for over 5 s. Press Start for a fresh session."
                }
            )
            return
        }
        ui.postDelayed(watchdog, WATCHDOG_PERIOD_MS)
    }

    /** Runs only on the single analyzer thread, which solely owns this session's [SceneProbe]. */
    private inner class FrameAnalyzer(private val id: Int) : ImageAnalysis.Analyzer {

        private var probe: SceneProbe? = null

        override fun analyze(image: ImageProxy) {
            try {
                if (id != sessionId.get()) {
                    probe?.discard()
                    probe = null
                    return
                }
                val active = probe ?: SceneProbe().also { probe = it }
                framesSeen.incrementAndGet()
                lastFrameAt.set(SystemClock.elapsedRealtime())
                val result = active.accept(image.imageInfo.timestamp, sampleLuma(image))
                ui.post { if (id == sessionId.get()) render(result) }
            } catch (t: Throwable) {
                probe?.discard()
                probe = null
                val name = t.javaClass.simpleName
                ui.post {
                    if (id == sessionId.get()) fail("Frame analysis failed ($name). Press Start to retry.")
                }
            } finally {
                image.close()
            }
        }
    }

    /**
     * Sparse Y-plane sample honouring crop rect, row stride and pixel stride.
     * An index outside the plane is a hard failure, never a black cell. No pixels retained here.
     */
    private fun sampleLuma(image: ImageProxy): IntArray {
        val plane = image.planes[0]
        val buffer = plane.buffer
        val rowStride = plane.rowStride
        val pixelStride = plane.pixelStride
        val crop = image.cropRect
        check(crop.width() > 0 && crop.height() > 0) { "empty crop rect $crop" }
        check(rowStride > 0 && pixelStride > 0) { "bad strides row=$rowStride pixel=$pixelStride" }
        val limit = buffer.limit()
        val cells = IntArray(CELL_COUNT)
        for (gy in 0 until GRID) {
            val y = crop.top + ((gy * 2 + 1) * crop.height()) / (GRID * 2)
            for (gx in 0 until GRID) {
                val x = crop.left + ((gx * 2 + 1) * crop.width()) / (GRID * 2)
                val index = y.toLong() * rowStride + x.toLong() * pixelStride
                check(index >= 0L && index < limit) { "luma index $index outside plane limit $limit" }
                cells[gy * GRID + gx] = buffer.get(index.toInt()).toInt() and 0xFF
            }
        }
        return cells
    }

    private fun render(result: ProbeResult) {
        if (!running) return
        when (result) {
            is ProbeResult.Dropped ->
                show("Running. Ignoring a camera frame: ${result.reason}.")
            is ProbeResult.Accepted -> {
                val s = result.snapshot
                readoutView.text = buildString {
                    append("frames  ").append(s.frames).append('\n')
                    append("dropped ").append(s.dropped).append('\n')
                    append("gaps    ").append(s.gaps).append('\n')
                    append("rate    ")
                        .append(String.format(java.util.Locale.ROOT, "%.1f", s.fps))
                        .append(" fps\n")
                    append("light   ").append(s.lightLevel).append("%  ").append(s.lightLabel).append('\n')
                    append("change  ").append(s.changeLevel).append("%  ").append(s.changeLabel).append('\n')
                    append("steady  ").append(s.steadyMillis / 1000).append(" s")
                }
            }
        }
    }

    private fun attachPreview() {
        detachPreview()
        val view = PreviewView(this).apply {
            layoutParams = FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT)
        }
        previewView = view
        previewHolder.addView(view)
        previewHolder.visibility = View.VISIBLE
    }

    /** Drops the surface and the view itself so no stale image can survive into the next session. */
    private fun detachPreview() {
        previewHolder.removeAllViews()
        previewHolder.visibility = View.INVISIBLE
        previewView = null
    }

    private fun releaseCamera() {
        analysis?.clearAnalyzer()
        preview?.setSurfaceProvider(null)
        val mine = listOfNotNull<UseCase>(preview, analysis)
        if (mine.isNotEmpty()) {
            try {
                provider?.unbind(*mine.toTypedArray())
            } catch (_: Throwable) {
            }
        }
        preview = null
        analysis = null
        provider = null
    }

    private fun stop(message: String) {
        sessionId.incrementAndGet()
        running = false
        ui.removeCallbacksAndMessages(null)
        releaseCamera()
        detachPreview()
        readoutView.text = "—"
        updateButtons()
        show(message)
    }

    private fun fail(message: String) = stop(message)

    override fun onPause() {
        super.onPause()
        if (running) stop("Session ended when the app left the foreground. Press Start for a fresh session.")
    }

    override fun onDestroy() {
        super.onDestroy()
        sessionId.incrementAndGet()
        ui.removeCallbacksAndMessages(null)
        executor?.shutdown()
        executor = null
    }
}
