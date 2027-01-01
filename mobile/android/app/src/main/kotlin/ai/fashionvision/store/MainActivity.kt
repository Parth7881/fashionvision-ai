package ai.fashionvision.store

import android.os.Bundle
import android.view.WindowManager
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine

class MainActivity : FlutterActivity() {
    private var installationChannel: InstallationChannel? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        super.onCreate(savedInstanceState)
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        installationChannel = InstallationChannel.attach(flutterEngine)
        ai.fashionvision.inferenceprobe.StoreCamera.register(this, flutterEngine)
    }

    override fun cleanUpFlutterEngine(flutterEngine: FlutterEngine) {
        installationChannel?.detach()
        installationChannel = null
        super.cleanUpFlutterEngine(flutterEngine)
    }

    // A shared device must start from a new locked session after process death.
    override fun shouldRestoreAndSaveState(): Boolean = false
}
