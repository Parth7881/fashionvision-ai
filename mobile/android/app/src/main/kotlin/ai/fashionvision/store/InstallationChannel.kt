package ai.fashionvision.store

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import io.flutter.plugin.common.StandardMethodCodec
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.PrivateKey
import java.security.Signature
import java.security.spec.ECGenParameterSpec

/**
 * Installation identity channel backed by a single application-owned,
 * signing-only P-256 alias in AndroidKeyStore. Handlers run on a serial
 * background task queue; calls still queued after engine teardown are
 * rejected instead of touching the keystore.
 */
class InstallationChannel private constructor(private val channel: MethodChannel) :
    MethodChannel.MethodCallHandler {

    @Volatile private var detached = false

    override fun onMethodCall(call: MethodCall, result: MethodChannel.Result) {
        if (detached) {
            result.error("detached", "Engine detached before the call ran.", null)
            return
        }
        try {
            // Serialized across engine instances sharing the process keystore.
            synchronized(storeLock) {
                if (detached) {
                    result.error("detached", "Engine detached before the call ran.", null)
                    return
                }
                when (call.method) {
                    "create" -> result.success(create())
                    "sign" -> result.success(
                        sign(call.argument<String>("public_key"), call.argument<String>("challenge"))
                    )
                    "discard" -> {
                        discard(call.argument<String>("public_key"))
                        result.success(null)
                    }
                    else -> result.notImplemented()
                }
            }
        } catch (e: StaleKeyException) {
            result.error("stale", "No installation key is available to sign.", null)
        } catch (e: BadChallengeException) {
            result.error("challenge", "Challenge must be strict unwrapped base64.", null)
        } catch (e: Exception) {
            // Keystore failure details stay out of Dart, logs and crash text.
            result.error("keystore", "Keystore operation failed.", null)
        }
    }

    private fun create(): String {
        val generator = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, PROVIDER)
        generator.initialize(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_SIGN)
                .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
                .setDigests(KeyProperties.DIGEST_SHA256)
                .build()
        )
        // Generating under the fixed alias replaces any previous key, so
        // sessions enrolled against the old public key become stale.
        val pair = generator.generateKeyPair()
        return Base64.encodeToString(pair.public.encoded, Base64.NO_WRAP)
    }

    private fun sign(publicKey: String?, challenge: String?): String {
        if (challenge.isNullOrEmpty() || challenge.length != 44) throw BadChallengeException()
        val bytes = try {
            Base64.decode(challenge, Base64.NO_WRAP)
        } catch (e: IllegalArgumentException) {
            throw BadChallengeException()
        }
        // Round-trip check rejects whitespace and non-canonical encodings.
        if (bytes.size != 32) throw BadChallengeException()
        if (Base64.encodeToString(bytes, Base64.NO_WRAP) != challenge) throw BadChallengeException()
        val store = KeyStore.getInstance(PROVIDER).apply { load(null) }
        if (publicKey == null || currentPublicKey(store) != publicKey) throw StaleKeyException()
        val key = store.getKey(ALIAS, null) as? PrivateKey ?: throw StaleKeyException()
        val signer = Signature.getInstance("SHA256withECDSA")
        signer.initSign(key)
        signer.update(bytes)
        return Base64.encodeToString(signer.sign(), Base64.NO_WRAP)
    }

    private fun discard(publicKey: String?) {
        val store = KeyStore.getInstance(PROVIDER).apply { load(null) }
        // Only the exact enrolled key is deleted; stale or absent keys are a no-op.
        if (publicKey != null && currentPublicKey(store) == publicKey) store.deleteEntry(ALIAS)
    }

    private fun currentPublicKey(store: KeyStore): String? {
        val encoded = store.getCertificate(ALIAS)?.publicKey?.encoded ?: return null
        return Base64.encodeToString(encoded, Base64.NO_WRAP)
    }

    fun detach() {
        detached = true
        channel.setMethodCallHandler(null)
    }

    private class StaleKeyException : Exception()
    private class BadChallengeException : Exception()

    companion object {
        private const val NAME = "ai.fashionvision.store/installation"
        private const val ALIAS = "ai.fashionvision.store.installation.p256"
        private const val PROVIDER = "AndroidKeyStore"

        /** One lock for the whole process: keystore work never overlaps. */
        private val storeLock = Any()

        fun attach(engine: FlutterEngine): InstallationChannel {
            val messenger = engine.dartExecutor.binaryMessenger
            val channel = MethodChannel(
                messenger,
                NAME,
                StandardMethodCodec.INSTANCE,
                messenger.makeBackgroundTaskQueue()
            )
            return InstallationChannel(channel).also { channel.setMethodCallHandler(it) }
        }
    }
}
