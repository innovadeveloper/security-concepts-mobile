package io.adjoe.protections

import android.app.Activity
import io.flutter.embedding.engine.plugins.activity.ActivityAware
import io.flutter.embedding.engine.plugins.activity.ActivityPluginBinding
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import android.os.Handler
import android.os.Looper
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

class AdjoeProtectionsPlugin : FlutterPlugin, MethodChannel.MethodCallHandler, ActivityAware {
    private lateinit var channel: MethodChannel
    private lateinit var sdk: SecuritySdk
    private lateinit var worker: ExecutorService
    private val main = Handler(Looper.getMainLooper())
    private var busy = AtomicBoolean(false)
    private var generation = 0
    @Volatile private var activity: Activity? = null

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        sdk = SecuritySdk(binding.applicationContext)
        worker = Executors.newSingleThreadExecutor()
        busy = AtomicBoolean(false)
        generation++
        channel = MethodChannel(binding.binaryMessenger, "io.adjoe.protections/sdk")
        channel.setMethodCallHandler(this)
    }

    override fun onMethodCall(call: MethodCall, result: MethodChannel.Result) {
        if (call.method !in setOf("initialize", "collectSignals", "verifyIntegrity", "verifyNativeTls", "configureNativeTls", "verifyConfiguredNativeTls", "verifyEmbeddedNativeTls", "refreshRemotePolicy", "verifyStoredPolicyAlias", "getLastPinningCheck", "enforceStartupPinning", "close")) {
            result.notImplemented()
            return
        }
        if (call.method != "close" && !busy.compareAndSet(false, true)) {
            result.error("BUSY", null, null)
            return
        }
        val marksBusy = call.method != "close"
        val currentSdk = sdk
        val currentBusy = busy
        val currentGeneration = generation
        worker.execute {
            var value: Any? = null
            var error: String? = null
            var closeActivity = false
            try {
                when (call.method) {
                "initialize" -> {
                    val args = call.arguments as? Map<*, *>
                    val packageName = args?.get("expectedPackage")
                    val signers = args?.get("expectedSigners")
                    require(packageName == null || packageName is String) { "INVALID_ARGUMENT" }
                    require(signers == null || (signers is List<*> && signers.all { it is String })) { "INVALID_ARGUMENT" }
                    @Suppress("UNCHECKED_CAST")
                    value = currentSdk.initialize(packageName as String?, signers as List<String>?)
                }
                "collectSignals" -> value = currentSdk.collectSignals()
                "verifyIntegrity" -> value = currentSdk.verifyIntegrity()
                "refreshRemotePolicy" -> value = currentSdk.refreshRemotePolicy()
                "verifyStoredPolicyAlias" -> {
                    val args = call.arguments as? Map<*, *> ?: throw IllegalArgumentException()
                    val alias = args["alias"] as? String ?: throw IllegalArgumentException()
                    value = currentSdk.verifyStoredPolicyAlias(alias)
                }
                "getLastPinningCheck" -> {
                    val args = call.arguments as? Map<*, *> ?: throw IllegalArgumentException()
                    val key = args["key"] as? String ?: throw IllegalArgumentException()
                    value = currentSdk.getLastPinningCheck(key)
                }
                "enforceStartupPinning" -> {
                    val args = call.arguments as? Map<*, *> ?: throw IllegalArgumentException()
                    val alias = args["alias"] as? String ?: throw IllegalArgumentException()
                    value = currentSdk.enforceStartupPinning(alias)
                    val gate = value as? Map<*, *>
                    closeActivity = gate?.get("status") != "ALLOWED" && gate?.get("action") != "NOTIFY_APP"
                }
                "verifyNativeTls", "configureNativeTls" -> {
                    val args = call.arguments as? Map<*, *> ?: throw IllegalArgumentException()
                    val host = args["host"] as? String ?: throw IllegalArgumentException()
                    val port = args["port"] as? Int ?: throw IllegalArgumentException()
                    val ca = args["caPem"] as? String ?: throw IllegalArgumentException()
                    val pins = args["pins"] as? List<*> ?: throw IllegalArgumentException()
                    val connectIp = args["connectIp"]
                    require(connectIp == null || connectIp is String)
                    require(pins.all { it is String })
                    @Suppress("UNCHECKED_CAST")
                    value = if (call.method == "configureNativeTls") currentSdk.configureNativeTls(host, port, ca, pins as List<String>, connectIp as String?)
                        else currentSdk.verifyNativeTls(host, port, ca, pins as List<String>, connectIp as String?)
                }
                "verifyConfiguredNativeTls" -> {
                    val args = call.arguments as? Map<*, *> ?: throw IllegalArgumentException()
                    val host = args["host"] as? String ?: throw IllegalArgumentException()
                    value = currentSdk.verifyConfiguredNativeTls(host)
                }
                "verifyEmbeddedNativeTls" -> {
                    val args = call.arguments as? Map<*, *> ?: throw IllegalArgumentException()
                    val host = args["host"] as? String ?: throw IllegalArgumentException()
                    val port = args["port"] as? Int ?: throw IllegalArgumentException()
                    val pins = args["pins"] as? List<*> ?: throw IllegalArgumentException()
                    val connectIp = args["connectIp"]
                    require(pins.all { it is String } && (connectIp == null || connectIp is String))
                    @Suppress("UNCHECKED_CAST")
                    value = currentSdk.verifyEmbeddedNativeTls(host, port, pins as List<String>, connectIp as String?)
                }
                "close" -> currentSdk.close()
                }
            } catch (e: IllegalArgumentException) {
                error = "INVALID_ARGUMENT"
                closeActivity = call.method == "enforceStartupPinning"
            } catch (e: IllegalStateException) {
                error = e.message ?: "INTERNAL_ERROR"
                closeActivity = call.method == "enforceStartupPinning"
            } catch (e: Exception) {
                error = "INTERNAL_ERROR"
                closeActivity = call.method == "enforceStartupPinning"
            } finally {
                if (marksBusy) currentBusy.set(false)
            }
            main.post {
                if (currentGeneration == generation) {
                    if (error != null) result.error(error!!, null, null) else result.success(value)
                    if (closeActivity) activity?.takeUnless { it.isFinishing }?.finishAffinity()
                }
            }
        }
    }

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        channel.setMethodCallHandler(null)
        generation++
        val currentSdk = sdk
        worker.execute { currentSdk.close() }
        worker.shutdown()
    }

    override fun onAttachedToActivity(binding: ActivityPluginBinding) { activity = binding.activity }
    override fun onDetachedFromActivityForConfigChanges() { activity = null }
    override fun onReattachedToActivityForConfigChanges(binding: ActivityPluginBinding) { activity = binding.activity }
    override fun onDetachedFromActivity() { activity = null }
}
