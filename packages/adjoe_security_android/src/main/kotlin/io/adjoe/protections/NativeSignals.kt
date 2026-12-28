package io.adjoe.protections

internal object NativeSignals {
    private val loaded = try {
        System.loadLibrary("adjoe_protection")
        true
    } catch (_: LinkageError) {
        false
    } catch (_: SecurityException) {
        false
    }
    private val integrityLoaded = try {
        System.loadLibrary("adjoe_integrity")
        true
    } catch (_: LinkageError) {
        false
    } catch (_: SecurityException) {
        false
    }

    private external fun readTracerPid(): Int
    private external fun checkTls(host: String, port: Int, caPem: String, pins: Array<String>, connectIp: String?): Int
    private external fun checkEmbeddedTls(host: String, port: Int, pins: Array<String>, connectIp: String?): Int
    private external fun downloadVerifiedUpdate(): Int
    private external fun storeDownloadedUpdate(directory: String): Int
    private external fun loadStoredUpdate(directory: String): Int
    private external fun verifyStoredAlias(directory: String, alias: String): Int
    private external fun integrityChecksNative(): IntArray
    private external fun startupNetworkErrorAction(): Int

    /** 1 when the build manifest asks the app to handle startup NETWORK_ERROR; otherwise 0 (close). */
    fun startupNetworkErrorPolicy(): Int = if (!loaded) 0 else try { startupNetworkErrorAction() } catch (_: LinkageError) { 0 }

    fun verifyPolicyAlias(directory: String, alias: String): Int = if (!loaded) 6 else try { verifyStoredAlias(directory, alias) } catch (_: LinkageError) { 6 }

    fun storeUpdate(directory: String): Int = if (!loaded) 6 else try { storeDownloadedUpdate(directory) } catch (_: LinkageError) { 6 }
    fun loadUpdate(directory: String): Int = if (!loaded) 6 else try { loadStoredUpdate(directory) } catch (_: LinkageError) { 6 }

    fun downloadUpdateStatus(): Int = if (!loaded) 6 else try { downloadVerifiedUpdate() } catch (_: LinkageError) { 6 }

    fun embeddedTlsStatus(host: String, port: Int, pins: List<String>, connectIp: String?): Int =
        if (!loaded) 6 else try { checkEmbeddedTls(host, port, pins.toTypedArray(), connectIp) } catch (_: LinkageError) { 6 }

    fun tlsStatus(host: String, port: Int, caPem: String, pins: List<String>, connectIp: String?): Int =
        if (!loaded) 6 else try { checkTls(host, port, caPem, pins.toTypedArray(), connectIp) } catch (_: LinkageError) { 6 }

    fun tracerStatus(): Int? = if (!loaded) null else try {
        readTracerPid()
    } catch (_: LinkageError) {
        null
    }

    fun integrityStatuses(): IntArray? = if (!integrityLoaded) null else try {
        integrityChecksNative()
    } catch (_: LinkageError) {
        null
    }
}
