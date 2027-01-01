package ai.fashionvision.gridprobe

import android.app.Instrumentation
import android.os.Bundle
import android.util.Size
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.LifecycleRegistry
import java.util.concurrent.TimeUnit

/** Negotiate sizes only. No Activity, surface, analyzer, or STARTED transition. */
object StreamCheck {
    private class InactiveOwner : LifecycleOwner {
        override val lifecycle = LifecycleRegistry(this).apply {
            currentState = Lifecycle.State.CREATED
        }
    }

    fun run(test: Instrumentation, out: Bundle) {
        val provider = try {
            ProcessCameraProvider.getInstance(test.targetContext).get(10, TimeUnit.SECONDS)
        } catch (_: Exception) {
            out.putString("stream_check", "provider_unavailable")
            return
        }
        test.runOnMainSync {
            // A width outside the 4:3 inventory must never silently fall back.
            for (width in listOf(0, 1440, 1920, 2304, 2560, 1439)) {
                val key = if (width == 0) "default" else width.toString()
                val value = try {
                    negotiate(provider, width)
                } catch (_: IllegalArgumentException) {
                    "rejected"
                } catch (_: Exception) {
                    "unavailable"
                }
                out.putString("stream_$key", value)
            }
        }
        check(out.getString("stream_1439") == "rejected")
        check(out.getString("stream_default")?.startsWith("analysis=") == true)
    }

    private fun negotiate(provider: ProcessCameraProvider, width: Int): String {
        val owner = InactiveOwner()
        val preview = Preview.Builder().build()
        val builder = ImageAnalysis.Builder()
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
        val requested = if (width == 0) null else Size(width, width * 3 / 4)
        if (requested != null) {
            builder.setResolutionSelector(ResolutionSelector.Builder()
                .setResolutionStrategy(ResolutionStrategy(requested, ResolutionStrategy.FALLBACK_RULE_NONE))
                .build())
        }
        val analysis = builder.build()
        try {
            provider.bindToLifecycle(owner, CameraSelector.DEFAULT_BACK_CAMERA, preview, analysis)
            check(owner.lifecycle.currentState == Lifecycle.State.CREATED)
            val info = analysis.resolutionInfo ?: return "unknown_analysis"
            val display = preview.resolutionInfo ?: return "unknown_preview"
            if (requested != null && info.resolution != requested) return "size_mismatch"
            val crop = info.cropRect
            return "analysis=${info.resolution} preview=${display.resolution} " +
                "crop=${crop.left},${crop.top},${crop.right},${crop.bottom} rotation=${info.rotationDegrees}"
        } finally {
            try {
                provider.unbind(preview, analysis)
            } finally {
                owner.lifecycle.currentState = Lifecycle.State.DESTROYED
            }
        }
    }
}
