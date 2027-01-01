package ai.fashionvision.gridprobe

import android.Manifest
import android.content.pm.PackageManager
import android.hardware.camera2.*
import android.os.*
import android.view.*
import android.widget.FrameLayout
import android.util.Size
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.camera2.interop.Camera2Interop
import androidx.camera.camera2.interop.ExperimentalCamera2Interop
import androidx.camera.core.*
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import org.opencv.android.OpenCVLoader
import java.util.concurrent.Executors
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicLong

private data class Metadata(val timestamp:Long,val camera:String,val crop:List<Int>,
    val zoom:Float,val mode:Int?,val focal:Float,val focus:Float,val moving:Boolean,val locked:Boolean)

private class Results(private val audit: StreamAudit?):CameraCaptureSession.CaptureCallback(){
    private val recent=LinkedBlockingQueue<Metadata>(16)
    override fun onCaptureCompleted(session:CameraCaptureSession, request:CaptureRequest,
                                    result:TotalCaptureResult) {
        val crop=result[CaptureResult.SCALER_CROP_REGION] ?: return
        val stamp = result[CaptureResult.SENSOR_TIMESTAMP] ?: return
        val lens = Lens(result[CaptureResult.LOGICAL_MULTI_CAMERA_ACTIVE_PHYSICAL_ID] ?: session.device.id,
            listOf(crop.left,crop.top,crop.right,crop.bottom),
            result[CaptureResult.CONTROL_ZOOM_RATIO] ?: return,
            result[CaptureResult.LENS_FOCAL_LENGTH] ?: return,
            result[CaptureResult.DISTORTION_CORRECTION_MODE])
        if (audit != null) {
            audit.result(stamp, lens)
            return
        }
        // Only the checkerboard requires an autofocus lock and distance.
        val data=Metadata(stamp,lens.camera,lens.crop,lens.zoom,lens.mode,lens.focal,
            result[CaptureResult.LENS_FOCUS_DISTANCE] ?: return,
            result[CaptureResult.LENS_STATE]==CaptureResult.LENS_STATE_MOVING,
            result[CaptureResult.CONTROL_AF_STATE]==CaptureResult.CONTROL_AF_STATE_FOCUSED_LOCKED)
        if(!recent.offer(data)){
            recent.poll()
            recent.offer(data)
        }
    }
    fun match(stamp:Long):Metadata? {
        val end=SystemClock.elapsedRealtime()+150
        while(true){
            val next=recent.poll((end-SystemClock.elapsedRealtime()).coerceAtLeast(0),TimeUnit.MILLISECONDS) ?: return null
            if(next.timestamp>=stamp) return next.takeIf{it.timestamp==stamp}
        }
    }
}

class GridActivity:ComponentActivity(){
    private val main=Handler(Looper.getMainLooper())
    private val worker=Executors.newSingleThreadExecutor()
    private val seen=AtomicLong()
    @Volatile private var generation=0
    private var running=false
    private var provider:ProcessCameraProvider?=null
    private var preview:Preview?=null
    private var analysis:ImageAnalysis?=null
    private var control:CameraControl?=null
    private var lastReset:String?=null
    private var best=0
    private lateinit var panel:ProbePanel
    private val holder get() = panel.holder
    private val caption get() = panel.caption
    private val status get() = panel.status
    private var audit:StreamAudit?=null
    private val prompts=listOf("Face the grid straight on","Move left and aim at the grid",
        "Move right of centre","Move above the grid","Move below the grid","Checking geometry")
    private val permission=registerForActivityResult(ActivityResultContracts.RequestPermission()){
        status.text=if(it) "Camera off. Tap the chosen check again when ready." else "Camera access denied. Camera off."
    }
    override fun onCreate(savedInstanceState:Bundle?){
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        panel=ProbePanel(this)
        panel.stream.setOnClickListener { if(!running) start(streamOnly=true) }
        panel.markers.setOnClickListener { if(!running) start(streamOnly=false,withMarkers=true) }
        panel.action.setOnClickListener {
            if(running) stop("Stopped. Readings cleared.") else start(streamOnly=false)
        }
        setContentView(panel)
    }

    @androidx.annotation.OptIn(ExperimentalCamera2Interop::class)
    private fun start(streamOnly:Boolean,withMarkers:Boolean=false){
        if (running || !lifecycle.currentState.isAtLeast(androidx.lifecycle.Lifecycle.State.RESUMED)) return
        if(checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED){
            permission.launch(Manifest.permission.CAMERA)
            return
        }
        if(!streamOnly && !OpenCVLoader.initLocal()){ stop("Grid library unavailable.");return }
        val id=++generation
        val run = if(streamOnly || withMarkers) StreamAudit(withMarkers) else null
        audit=run
        lastReset=null
        best=0
        running=true
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        panel.active()
        val deadline = SystemClock.elapsedRealtime()+StreamAudit.DURATION_MS
        if(run!=null) countdown(id,run,deadline,withMarkers) else caption.text=prompts.first()
        val view=PreviewView(this).apply{scaleType=PreviewView.ScaleType.FIT_CENTER}
        holder.addView(view,FrameLayout.LayoutParams(-1,-1))
        val future=try { ProcessCameraProvider.getInstance(this) } catch(_:Exception) {
            stop("Camera service unavailable.")
            return
        }
        seen.set(SystemClock.elapsedRealtime())
        future.addListener({
            if(id!=generation || (run!=null && SystemClock.elapsedRealtime()>=deadline)) return@addListener
            try {
                val p=future.get()
                provider=p
                val show=Preview.Builder().build().also{it.setSurfaceProvider(view.surfaceProvider)}
                preview=show
                val results=Results(run)
                val builder=ImageAnalysis.Builder().setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                if(run!=null) builder.setResolutionSelector(ResolutionSelector.Builder()
                    .setResolutionStrategy(ResolutionStrategy(Size(StreamAudit.WIDTH,StreamAudit.HEIGHT),
                        ResolutionStrategy.FALLBACK_RULE_NONE)).build())
                Camera2Interop.Extender(builder).setSessionCaptureCallback(results)
                val use=builder.build()
                analysis=use
                if(run==null) use.setAnalyzer(worker,Analyzer(id,results))
                else use.setAnalyzer(worker,StreamAnalyzer(id,run,deadline,withMarkers))
                control=p.bindToLifecycle(this,CameraSelector.DEFAULT_BACK_CAMERA,show,use).cameraControl
                if(run!=null) status.setText(if(withMarkers) R.string.marker_running else R.string.stream_running)
            }catch(_:Exception){
                stop(if(run!=null) getString(R.string.stream_unavailable)
                    else "Rear camera unavailable. Close other camera apps.")
            }
        },mainExecutor)
        if(run!=null) return
        main.postDelayed({if(id==generation) stop("Time limit. Best $best/5. "+
            (lastReset ?: status.text.toString())+" Views cleared.")},90000)
        fun watch(){
            if(id!=generation || analysis==null && provider!=null) return
            if(SystemClock.elapsedRealtime()-seen.get()>7000) stop("No new camera frames. Try again.")
            else main.postDelayed({watch()},1000)
        }
        watch()
    }

    private fun countdown(id:Int,run:StreamAudit,deadline:Long,withMarkers:Boolean) {
        if(id!=generation) return
        val now=SystemClock.elapsedRealtime()
        val left=deadline-now
        if(left<=0) {
            stop(run.finish(stalled=now-seen.get()>1000).text())
            return
        }
        caption.text=getString(if(withMarkers) R.string.marker_remaining else R.string.stream_remaining,(left+999)/1000)
        main.postDelayed({countdown(id,run,deadline,withMarkers)},minOf(left,1000L))
    }

    private inner class StreamAnalyzer(
        val id:Int,val run:StreamAudit,val deadline:Long,val withMarkers:Boolean
    ):ImageAnalysis.Analyzer {
        private val detector by lazy { StationDetector() }
        private var lastHint = ""
        override fun analyze(image:ImageProxy) {
            try {
                val now=SystemClock.elapsedRealtime()
                // Leave 200 ms for matching capture results before the hard stop.
                if(id!=generation || now>=deadline-200L) return
                val area=image.cropRect
                run.frame(image.imageInfo.timestamp, Delivery(image.width,image.height,
                    area.left,area.top,area.right,area.bottom,image.imageInfo.rotationDegrees))
                seen.set(now)
                if (withMarkers && area.width()==StreamAudit.WIDTH && area.height()==StreamAudit.HEIGHT &&
                    image.imageInfo.rotationDegrees in listOf(90,270)) {
                    // Bulk copy padded Y rows. The detector rotates once in native code.
                    val layout = AnalysisPlane(image.width,image.height,area.left,area.top,
                        area.right,area.bottom,0)
                    val y = image.planes[0]
                    val tags = layout.withPixels(y.buffer,y.rowStride,y.pixelStride) {
                        detector.detect(it,image.imageInfo.rotationDegrees)
                    }
                    val hint = run.markers(image.imageInfo.timestamp,tags.points,
                        SystemClock.elapsedRealtime()-now,tags.fault)
                    if (hint!=null && hint!=lastHint) {
                        lastHint = hint
                        main.post { if(id==generation) status.text=hint }
                    }
                }
            } catch(_:Exception) {
                main.post { if(id==generation) stop("Frame data unavailable. Readings cleared.") }
            } finally { image.close() }
        }
    }

    private fun lockCentre(id:Int) {
        if(id!=generation) return
        status.setText(R.string.focusing)
        try {
            val centre=SurfaceOrientedMeteringPointFactory(1f,1f).createPoint(.5f,.5f,.25f)
            val request=FocusMeteringAction.Builder(centre,FocusMeteringAction.FLAG_AF)
                .disableAutoCancel().build()
            val result=checkNotNull(control).startFocusAndMetering(request)
            result.addListener({
                if(id==generation && control!=null && !runCatching { result.get().isFocusSuccessful }.getOrDefault(false))
                    stop("Focus did not lock. Check the grid and lighting.")
            },mainExecutor)
        } catch(_:Exception) {
            stop("Focus lock unavailable. Camera off.")
        }
    }

    private inner class Analyzer(val id:Int,val results:Results):ImageAnalysis.Analyzer {
        val series=GridSeries()
        private val gate=FocusGate()
        private val ratios=mutableListOf<Double?>()
        private var last=-1000L
        private var evaluating=false
        override fun analyze(image:ImageProxy) {
            var finished:List<List<Dot>>?=null
            val w:Int
            val h:Int
            try {
                if(id!=generation || evaluating) return
                val ms=SystemClock.elapsedRealtime()
                seen.set(ms)
                if(ms-last<180) return
                last=ms
                val meta=results.match(image.imageInfo.timestamp)
                val step=meta?.let { gate.frame(ms,it.locked,it.moving) }
                if(step==FocusGate.Step.LOST || step==FocusGate.Step.FAILED) {
                    evaluating=true
                    val count=series.size
                    series.clear()
                    val reason=if(step==FocusGate.Step.LOST) "Focus lock lost at $count/5." else "No confirmed focus lock."
                    main.post{if(id==generation) stop("$reason Views cleared.")}
                    return
                }
                if(step==FocusGate.Step.WAIT) return
                val area=image.cropRect
                val rotation=image.imageInfo.rotationDegrees
                val layout=AnalysisPlane(image.width,image.height,area.left,area.top,
                    area.right,area.bottom,rotation)
                w=layout.uprightWidth
                h=layout.uprightHeight
                val progress=when {
                    meta==null -> series.miss("Waiting for matching lens and crop data.")
                    meta.moving -> series.miss("Waiting for focus. Hold still.")
                    else -> {
                        val key=StreamKey(w,h,rotation,meta.camera,
                            meta.crop+listOf(image.width,image.height,area.left,area.top,area.right,area.bottom),
                            meta.zoom,meta.mode,meta.focal)
                        val plane=image.planes[0]
                        layout.withPixels(plane.buffer,plane.rowStride,plane.pixelStride) { gray ->
                            val dots=GridMath.detect(gray,w,h)
                            val previous=series.size
                            val outcome=series.accept(dots,key,meta.focus,ms)
                            if(outcome.reset) ratios.clear()
                            if(step==FocusGate.Step.COLLECT && outcome.count>previous)
                                ratios.add(GridMath.spanRatio(gray,w,h,canonical(dots)))
                            outcome
                        }
                    }
                }
                if(step==FocusGate.Step.FIND_GRID && progress.count==1) {
                    series.clear()
                    gate.request(ms)
                    main.post { lockCentre(id) }
                    return
                }
                main.post{
                    if(id==generation){
                        best=maxOf(best,progress.count)
                        if(progress.reset) lastReset=progress.hint
                        caption.text=getString(R.string.progress,progress.count,prompts[progress.count])
                        status.text=if(progress.count==0 && !progress.reset && lastReset!=null)
                            "$lastReset\n${progress.hint}" else progress.hint
                    }
                }
                finished=series.complete()
                evaluating=finished!=null
            }catch(_:Exception){
                main.post{if(id==generation) stop("Grid check unavailable. Readings cleared.")}
                return
            }finally{image.close()}
            val batch=finished ?: return
            series.clear()
            main.post{if(id==generation){release();status.setText(R.string.checking)}}
            val message=try {
                val s=GridMath.study(batch,w,h){generation==id}
                s.report(ratios)
            }catch(_:Exception){"Could not score all views."}
            main.post{if(id==generation) stop(message)}
        }
    }

    private fun release(){
        audit?.cancel()
        audit=null
        control?.cancelFocusAndMetering()
        control=null
        analysis?.clearAnalyzer()
        preview?.setSurfaceProvider(null)
        val bound=listOfNotNull<UseCase>(analysis,preview)
        if(bound.isNotEmpty()) provider?.unbind(*bound.toTypedArray())
        holder.removeAllViews()
        analysis=null
        preview=null
    }

    private fun stop(message:String){
        generation++
        running=false
        main.removeCallbacksAndMessages(null)
        release()
        provider=null
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        panel.idle(message)
    }

    override fun onPause(){
        if(running) stop("Interrupted. Readings cleared.") else panel.clearReadings()
        super.onPause()
    }
    override fun onDestroy(){
        generation++
        worker.shutdown()
        super.onDestroy()
    }
}
