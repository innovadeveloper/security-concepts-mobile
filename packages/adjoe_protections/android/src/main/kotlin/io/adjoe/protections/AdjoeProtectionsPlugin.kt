package io.adjoe.protections

import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel

class AdjoeProtectionsPlugin : FlutterPlugin, MethodChannel.MethodCallHandler {
    private lateinit var channel: MethodChannel
    private var sdk = SecuritySdk()

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        sdk = SecuritySdk()
        channel = MethodChannel(binding.binaryMessenger, "io.adjoe.protections/sdk")
        channel.setMethodCallHandler(this)
    }

    override fun onMethodCall(call: MethodCall, result: MethodChannel.Result) {
        try {
            when (call.method) {
                "initialize" -> result.success(sdk.initialize())
                "collectSignals" -> result.success(sdk.collectSignals())
                "verifyIntegrity" -> result.success(sdk.verifyIntegrity())
                "close" -> { sdk.close(); result.success(null) }
                else -> result.notImplemented()
            }
        } catch (e: IllegalStateException) {
            result.error(e.message ?: "INTERNAL_ERROR", null, null)
        }
    }

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        channel.setMethodCallHandler(null)
        sdk.close()
    }
}
