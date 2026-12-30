package io.adjoe.protections

import android.content.Context
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.system.ErrnoException
import android.system.Os
import android.system.OsConstants
import java.security.MessageDigest

/** Collects local observations; they are not proof of app authenticity. */
class SecuritySdk(context: Context) {
    private val appContext = context.applicationContext
    private var initialized = false
    private var closed = false
    private var expectedPackage: String? = null
    private var expectedSigners: Set<String>? = null
    private data class TlsPolicy(val host: String, val port: Int, val caPem: String, val pins: List<String>, val connectIp: String?)
    private data class PinningRecord(
        val key: String,
        val host: String?,
        val lastAttemptAtUtc: String,
        val lastSuccessAtUtc: String?,
        val lastStatus: String,
        val lastReasonCode: String
    )
    private val tlsPolicies = mutableMapOf<String, TlsPolicy>()
    private val pinningRecords = mutableMapOf<String, PinningRecord>()

    @Synchronized fun initialize(packageName: String? = null, signerDigests: List<String>? = null): Map<String, Any> {
        check(!closed) { "CLOSED" }
        require((packageName == null && signerDigests == null) ||
            (!packageName.isNullOrBlank() && !signerDigests.isNullOrEmpty() &&
                signerDigests.all { it.matches(Regex("^[0-9a-fA-F]{64}$")) } &&
                signerDigests.map { it.lowercase() }.toSet().size == signerDigests.size)) { "INVALID_ARGUMENT" }
        expectedPackage = packageName
        expectedSigners = signerDigests?.map { it.lowercase() }?.toSet()
        initialized = true
        return mapOf("schemaVersion" to 1, "status" to "INITIALIZED", "checksAvailable" to true)
    }

    @Suppress("DEPRECATION")
    @Synchronized fun collectSignals(): Map<String, Any> {
        check(!closed) { "CLOSED" }
        check(initialized) { "NOT_INITIALIZED" }
        val started = android.os.SystemClock.elapsedRealtime()
        val identity = try {
            val modern = Build.VERSION.SDK_INT >= Build.VERSION_CODES.P
            // API 24-27 only offers GET_SIGNATURES, which returns every current signer.
            val info = appContext.packageManager.getPackageInfo(
                appContext.packageName,
                if (modern) PackageManager.GET_SIGNING_CERTIFICATES else PackageManager.GET_SIGNATURES
            )
            val current = (if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                (info.signingInfo ?: error("SIGNING_INFO_MISSING")).apkContentsSigners
            } else info.signatures) ?: error("SIGNERS_MISSING")
            if (current.isEmpty()) error("SIGNERS_MISSING")
            val digests = current.map { signature ->
                MessageDigest.getInstance("SHA-256").digest(signature.toByteArray())
                    .joinToString("") { "%02x".format(it.toInt() and 0xff) }
            }
            val configured = expectedPackage != null && expectedSigners != null
            val matches = configured && appContext.packageName == expectedPackage && digests.toSet() == expectedSigners
            mapOf(
                "checkId" to "PACKAGE_IDENTITY", "status" to if (!configured) "UNAVAILABLE" else if (matches) "CLEAR" else "DETECTED",
                "reasonCode" to if (!configured) "EXPECTED_IDENTITY_NOT_CONFIGURED" else if (matches) "NOT_OBSERVED" else "IDENTITY_DIFFERENT",
                "observability" to if (configured) "COMPLETE" else "PARTIAL", "source" to "PackageManager",
                "durationMs" to (android.os.SystemClock.elapsedRealtime() - started),
                "observation" to mapOf(
                    "packageName" to appContext.packageName,
                    "versionName" to (info.versionName ?: ""),
                    "versionCode" to (if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) info.longVersionCode else info.versionCode.toLong()),
                    "currentSignerSha256" to digests,
                    "multipleSigners" to (current.size > 1),
                    "androidApi" to Build.VERSION.SDK_INT
                )
            )
        } catch (e: Exception) {
            mapOf(
                "checkId" to "PACKAGE_IDENTITY", "status" to "ERROR",
                "reasonCode" to "READ_FAILED", "observability" to "UNAVAILABLE",
                "source" to "PackageManager",
                "durationMs" to (android.os.SystemClock.elapsedRealtime() - started)
            )
        }
        val mapsSignals = readMapsSignals()
        return mapOf("schemaVersion" to 1, "checks" to listOf(identity, checkSuArtifacts(), checkBuildType(), checkTracerPid(), checkModuleMarkers(mapsSignals), checkWritableExecMappings(mapsSignals), checkPrivateExecMemfd(mapsSignals), checkEmulator()) + checkNetworkContext())
    }

    private fun checkEmulator(): Map<String, Any> {
        val started = android.os.SystemClock.elapsedRealtime()
        val outcome = evaluateEmulatorProperties(Build.FINGERPRINT, Build.MODEL, Build.HARDWARE)
        return mapOf("checkId" to "EMULATOR_BUILD_MARKERS", "ruleVersion" to 1,
            "source" to "Build", "durationMs" to (android.os.SystemClock.elapsedRealtime() - started)) + outcome
    }

    /** Context for the current default network; it is not proof of MITM. */
    private fun checkNetworkContext(): List<Map<String, Any>> {
        val started = android.os.SystemClock.elapsedRealtime()
        fun result(id: String, status: String, reason: String, observation: String): Map<String, Any> =
            mapOf("checkId" to id, "status" to status, "reasonCode" to reason,
                "observability" to if (status == "UNAVAILABLE" || status == "ERROR") "UNAVAILABLE" else "COMPLETE",
                "source" to "ConnectivityManager", "ruleVersion" to 1,
                "durationMs" to (android.os.SystemClock.elapsedRealtime() - started),
                "observation" to mapOf("scope" to observation))
        fun unavailable(reason: String): List<Map<String, Any>> = listOf(
            result("ACTIVE_NETWORK_VPN", "UNAVAILABLE", reason, "default_network"),
            result("ACTIVE_NETWORK_PROXY", "UNAVAILABLE", reason, "default_network"),
            result("DEFAULT_HTTP_PROXY", "UNAVAILABLE", reason, "app_default_proxy")
        )
        return try {
            val manager = appContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
                ?: return unavailable("SERVICE_UNAVAILABLE")
            val network = manager.activeNetwork ?: return unavailable("NO_ACTIVE_NETWORK")
            val caps = manager.getNetworkCapabilities(network) ?: return unavailable("NETWORK_CHANGED_OR_UNAVAILABLE")
            val properties = manager.getLinkProperties(network)
            val vpn = caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)
            val proxy = properties?.httpProxy
            val defaultProxy = manager.defaultProxy
            listOf(
                result("ACTIVE_NETWORK_VPN", if (vpn) "DETECTED" else "CLEAR", if (vpn) "VPN_ACTIVE" else "NOT_OBSERVED", "default_network"),
                if (properties == null) result("ACTIVE_NETWORK_PROXY", "UNAVAILABLE", "NETWORK_CHANGED_OR_UNAVAILABLE", "default_network")
                else result("ACTIVE_NETWORK_PROXY", if (proxy != null) "DETECTED" else "CLEAR", if (proxy != null) "PROXY_CONFIGURED" else "NOT_OBSERVED", "default_network"),
                result("DEFAULT_HTTP_PROXY", if (defaultProxy != null) "DETECTED" else "CLEAR", if (defaultProxy != null) "PROXY_CONFIGURED" else "NOT_OBSERVED", "app_default_proxy")
            )
        } catch (e: SecurityException) {
            unavailable("PERMISSION_DENIED")
        } catch (e: RuntimeException) {
            listOf(result("ACTIVE_NETWORK_VPN", "ERROR", "READ_FAILED", "default_network"),
                result("ACTIVE_NETWORK_PROXY", "ERROR", "READ_FAILED", "default_network"),
                result("DEFAULT_HTTP_PROXY", "ERROR", "READ_FAILED", "app_default_proxy"))
        }
    }

    private data class MapsResult(val counters: MapsCounters?, val errorReason: String?, val durationMs: Long)

    private fun readMapsSignals(): MapsResult {
        val started = android.os.SystemClock.elapsedRealtime()
        return try {
            val counters = java.io.File("/proc/self/maps").bufferedReader().use { countMapsSignals(it) }
            MapsResult(counters, null, android.os.SystemClock.elapsedRealtime() - started)
        } catch (e: MapsFormatException) {
            MapsResult(null, "INVALID_FORMAT", android.os.SystemClock.elapsedRealtime() - started)
        } catch (e: MapsLimitException) {
            MapsResult(null, "READ_LIMIT_EXCEEDED", android.os.SystemClock.elapsedRealtime() - started)
        } catch (e: java.io.IOException) {
            MapsResult(null, "READ_FAILED", android.os.SystemClock.elapsedRealtime() - started)
        } catch (e: SecurityException) {
            MapsResult(null, "PERMISSION_DENIED", android.os.SystemClock.elapsedRealtime() - started)
        }
    }

    private fun checkModuleMarkers(maps: MapsResult): Map<String, Any> {
        val count = maps.counters?.moduleMarkers
        val reason = when {
            maps.errorReason == "PERMISSION_DENIED" -> "PERMISSION_DENIED"
            maps.errorReason != null -> maps.errorReason
            count!! > 0 -> "MARKER_OBSERVED"
            else -> "NOT_OBSERVED"
        }
        val status = when (reason) {
            "MARKER_OBSERVED" -> "DETECTED"
            "NOT_OBSERVED" -> "CLEAR"
            "PERMISSION_DENIED" -> "UNAVAILABLE"
            else -> "ERROR"
        }
        return mapOf("checkId" to "FRIDA_MODULE_MARKERS", "status" to status,
            "reasonCode" to reason, "observability" to if (count == null) "UNAVAILABLE" else "COMPLETE",
            "source" to "/proc/self/maps", "ruleVersion" to 1,
            "durationMs" to maps.durationMs,
            "observation" to mapOf("matchingPaths" to (count ?: 0)))
    }

    private fun checkWritableExecMappings(maps: MapsResult): Map<String, Any> {
        val count = maps.counters?.writableExecMappings
        val reason = when {
            maps.errorReason == "PERMISSION_DENIED" -> "PERMISSION_DENIED"
            maps.errorReason != null -> maps.errorReason
            count!! > 0 -> "WRITABLE_EXEC_OBSERVED"
            else -> "NOT_OBSERVED"
        }
        val status = when (reason) {
            "WRITABLE_EXEC_OBSERVED" -> "DETECTED"
            "NOT_OBSERVED" -> "CLEAR"
            "PERMISSION_DENIED" -> "UNAVAILABLE"
            else -> "ERROR"
        }
        return mapOf("checkId" to "WRITABLE_EXEC_MAPPINGS", "status" to status,
            "reasonCode" to reason, "observability" to if (count == null) "UNAVAILABLE" else "COMPLETE",
            "source" to "/proc/self/maps", "ruleVersion" to 1,
            "durationMs" to maps.durationMs,
            "observation" to mapOf("anonWritableExecRegions" to (count ?: 0)))
    }

    private fun checkPrivateExecMemfd(maps: MapsResult): Map<String, Any> {
        val count = maps.counters?.privateExecMemfd
        val reason = when {
            maps.errorReason == "PERMISSION_DENIED" -> "PERMISSION_DENIED"
            maps.errorReason != null -> maps.errorReason
            count!! > 0 -> "PRIVATE_EXEC_MEMFD_OBSERVED"
            else -> "NOT_OBSERVED"
        }
        val status = when (reason) {
            "PRIVATE_EXEC_MEMFD_OBSERVED" -> "DETECTED"
            "NOT_OBSERVED" -> "CLEAR"
            "PERMISSION_DENIED" -> "UNAVAILABLE"
            else -> "ERROR"
        }
        return mapOf("checkId" to "PRIVATE_EXEC_MEMFD", "status" to status,
            "reasonCode" to reason, "observability" to if (count == null) "UNAVAILABLE" else "COMPLETE",
            "source" to "/proc/self/maps", "ruleVersion" to 1,
            "durationMs" to maps.durationMs,
            "observation" to mapOf("privateExecMemfdRegions" to (count ?: 0)))
    }

    private fun checkTracerPid(): Map<String, Any> {
        val started = android.os.SystemClock.elapsedRealtime()
        val nativeStatus = NativeSignals.tracerStatus()
        val reason = when (nativeStatus) {
            0 -> "NOT_OBSERVED"
            1 -> "TRACER_PRESENT"
            3 -> "PERMISSION_DENIED"
            null -> "NATIVE_UNAVAILABLE"
            else -> "READ_FAILED"
        }
        val status = when (reason) {
            "NOT_OBSERVED" -> "CLEAR"
            "TRACER_PRESENT" -> "DETECTED"
            "PERMISSION_DENIED", "NATIVE_UNAVAILABLE" -> "UNAVAILABLE"
            else -> "ERROR"
        }
        return mapOf("checkId" to "TRACER_PID", "status" to status,
            "reasonCode" to reason, "observability" to if (nativeStatus == 0 || nativeStatus == 1) "COMPLETE" else "UNAVAILABLE",
            "source" to "native:/proc/self/status", "ruleVersion" to 1,
            "durationMs" to (android.os.SystemClock.elapsedRealtime() - started))
    }

    /** A debug build is environment context, not proof that the app has root. */
    private fun checkBuildType(): Map<String, Any> {
        val started = android.os.SystemClock.elapsedRealtime()
        val buildType = Build.TYPE.orEmpty()
        val known = buildType in setOf("user", "userdebug", "eng")
        val debugBuild = buildType == "userdebug" || buildType == "eng"
        return mapOf(
            "checkId" to "ANDROID_DEBUG_BUILD", "ruleVersion" to 1,
            "status" to if (!known) "UNAVAILABLE" else if (debugBuild) "DETECTED" else "CLEAR",
            "reasonCode" to if (!known) "UNKNOWN_BUILD_TYPE" else if (debugBuild) "DEBUG_BUILD_TYPE" else "NOT_OBSERVED",
            "observability" to if (known) "COMPLETE" else "PARTIAL", "source" to "Build.TYPE",
            "durationMs" to (android.os.SystemClock.elapsedRealtime() - started),
            "observation" to mapOf("buildType" to buildType)
        )
    }

    /** Looks for directory entries only; it never executes su or requests root. */
    private fun checkSuArtifacts(): Map<String, Any> {
        val paths = listOf("/system/bin/su", "/system/xbin/su", "/sbin/su", "/su/bin/su")
        return evaluateSuPaths(paths, { android.os.SystemClock.elapsedRealtime() }) { path ->
            try {
                Os.lstat(path)
                PathObservation.FOUND
            } catch (e: ErrnoException) {
                when (e.errno) {
                    OsConstants.ENOENT, OsConstants.ENOTDIR -> PathObservation.ABSENT
                    OsConstants.EACCES, OsConstants.EPERM -> PathObservation.DENIED
                    else -> PathObservation.ERROR
                }
            } catch (e: SecurityException) {
                PathObservation.DENIED
            }
        }
    }
    /** Laboratory TLS handshake: accepts leaf SPKI pins and makes no HTTP request. */
    @Synchronized fun verifyNativeTls(host: String, port: Int, caPem: String, pins: List<String>, connectIp: String? = null): Map<String, Any> {
        check(!closed) { "CLOSED" }
        check(initialized) { "NOT_INITIALIZED" }
        val canonical = DomainPinPolicy(host, pins).hostname
        require(port in 1..65535 && caPem.length in 1..65536 && pins.size <= 8) { "INVALID_ARGUMENT" }
        val started = android.os.SystemClock.elapsedRealtime()
        require(connectIp == null || connectIp.length in 1..45) { "INVALID_ARGUMENT" }
        val result = NativeSignals.tlsStatus(canonical, port, caPem, pins, connectIp)
        val reason = when (result) {
            0 -> "PIN_MATCH"
            1 -> "NETWORK_ERROR"
            2 -> "TLS_OR_CERTIFICATE_ERROR"
            3 -> "PIN_MISMATCH"
            4 -> "INVALID_CONFIGURATION"
            6 -> "NATIVE_TLS_UNAVAILABLE"
            else -> "INTERNAL_ERROR"
        }
        return mapOf("schemaVersion" to 1, "status" to when (result) {
            0 -> "MATCH"
            3 -> "MISMATCH"
            6 -> "UNAVAILABLE"
            else -> "ERROR"
        }, "reasonCode" to reason, "scope" to "leaf_spki",
            "durationMs" to (android.os.SystemClock.elapsedRealtime() - started)).also {
            recordPinningCheck(canonical, canonical, it["status"] as String, reason)
        }
    }

    /** Replace an in-memory domain policy. This does not authenticate remote updates. */
    @Synchronized fun configureNativeTls(host: String, port: Int, caPem: String, pins: List<String>, connectIp: String? = null): Map<String, Any> {
        check(!closed) { "CLOSED" }
        check(initialized) { "NOT_INITIALIZED" }
        val canonical = DomainPinPolicy(host, pins).hostname
        require(port in 1..65535 && caPem.length in 1..65536 && pins.size <= 8) { "INVALID_ARGUMENT" }
        require(connectIp == null || connectIp.length in 1..45) { "INVALID_ARGUMENT" }
        val certificate = try {
            java.security.cert.CertificateFactory.getInstance("X.509")
                .generateCertificate(caPem.byteInputStream()) as java.security.cert.X509Certificate
        } catch (_: Exception) { throw IllegalArgumentException("INVALID_CA") }
        require(certificate.basicConstraints >= 0) { "INVALID_CA" }
        require(tlsPolicies.size < 32 || canonical in tlsPolicies) { "TOO_MANY_POLICIES" }
        tlsPolicies[canonical] = TlsPolicy(canonical, port, caPem, pins.toList(), connectIp)
        return mapOf("schemaVersion" to 1, "status" to "CONFIGURED", "host" to canonical, "storage" to "MEMORY")
    }

    @Synchronized fun verifyConfiguredNativeTls(host: String): Map<String, Any> {
        check(!closed) { "CLOSED" }
        check(initialized) { "NOT_INITIALIZED" }
        val canonical = DomainPinPolicy.canonicalHost(host)
        val policy = tlsPolicies[canonical] ?: return mapOf("schemaVersion" to 1,
            "status" to "UNAVAILABLE", "reasonCode" to "POLICY_NOT_CONFIGURED")
        return verifyNativeTls(policy.host, policy.port, policy.caPem, policy.pins, policy.connectIp)
    }

    /** Uses only trust anchors compiled for this exact DNS name. */
    @Synchronized fun verifyEmbeddedNativeTls(host: String, port: Int, pins: List<String>, connectIp: String? = null): Map<String, Any> {
        check(!closed) { "CLOSED" }
        check(initialized) { "NOT_INITIALIZED" }
        val canonical = DomainPinPolicy(host, pins).hostname
        require(port in 1..65535 && pins.size <= 8 && (connectIp == null || connectIp.length in 1..45)) { "INVALID_ARGUMENT" }
        val started = android.os.SystemClock.elapsedRealtime()
        val result = NativeSignals.embeddedTlsStatus(canonical, port, pins, connectIp)
        val reason = when (result) {
            0 -> "PIN_MATCH"; 1 -> "NETWORK_ERROR"; 2 -> "TLS_OR_CERTIFICATE_ERROR"; 3 -> "PIN_MISMATCH"
            4 -> "INVALID_CONFIGURATION"; 6 -> "NATIVE_TLS_UNAVAILABLE"; 7 -> "EMBEDDED_CA_NOT_CONFIGURED"
            else -> "INTERNAL_ERROR"
        }
        val status = when (result) { 0 -> "MATCH"; 3 -> "MISMATCH"; 6, 7 -> "UNAVAILABLE"; else -> "ERROR" }
        return mapOf("schemaVersion" to 1, "status" to status, "reasonCode" to reason,
            "scope" to "leaf_spki", "trustSource" to "embedded_ca", "durationMs" to (android.os.SystemClock.elapsedRealtime() - started)).also {
            recordPinningCheck(canonical, canonical, status, reason)
        }
    }

    private fun updateResult(code: Int): Map<String, Any> {
        val reason = when (code) {
            0 -> "OK"; 1 -> "NETWORK_ERROR"; 2 -> "TLS_OR_CERTIFICATE_ERROR"; 3 -> "PIN_MISMATCH"
            4 -> "INVALID_CONFIGURATION"; 6 -> "UPDATE_NOT_CONFIGURED"; 7 -> "ALIAS_NOT_FOUND"
            8 -> "SIGNATURE_INVALID"; 9 -> "POLICY_INVALID"; 10 -> "STORAGE_ERROR"
            11 -> "POLICY_NOT_STORED"; 12 -> "VERSION_ROLLBACK_OR_CONFLICT"
            13 -> "POLICY_PINS_UNVERIFIED"; else -> "INTERNAL_ERROR"
        }
        return mapOf("schemaVersion" to 1, "status" to if (code == 0) "OK" else if (code == 6 || code == 11) "UNAVAILABLE" else "ERROR", "reasonCode" to reason)
    }

    /** Downloads, verifies and atomically stores; call off the UI thread. */
    @Synchronized fun refreshRemotePolicy(): Map<String, Any> {
        check(!closed) { "CLOSED" }; check(initialized) { "NOT_INITIALIZED" }
        return updateResult(NativeSignals.storeUpdate(appContext.noBackupFilesDir.absolutePath))
    }

    /** Loads and revalidates the stored policy, then checks TLS for the alias. */
    @Synchronized fun verifyStoredPolicyAlias(alias: String): Map<String, Any> {
        check(!closed) { "CLOSED" }; check(initialized) { "NOT_INITIALIZED" }
        require(alias.matches(Regex("^[A-Z][A-Z0-9_]{1,31}$"))) { "INVALID_ARGUMENT" }
        val result = updateResult(NativeSignals.verifyPolicyAlias(appContext.noBackupFilesDir.absolutePath, alias))
        recordPinningCheck(alias, null, if (result["reasonCode"] == "OK") "OK" else "ERROR", result["reasonCode"] as String)
        return result
    }

    /** Returns in-memory timing and outcome telemetry; it is not an authorization proof. */
    @Synchronized fun getLastPinningCheck(key: String): Map<String, Any?> {
        check(!closed) { "CLOSED" }; check(initialized) { "NOT_INITIALIZED" }
        require(key.matches(Regex("^[A-Z][A-Z0-9_]{1,31}$")) || key.isNotBlank()) { "INVALID_ARGUMENT" }
        val normalized = if (key.matches(Regex("^[A-Z][A-Z0-9_]{1,31}$"))) key else DomainPinPolicy.canonicalHost(key)
        val record = pinningRecords[normalized] ?: return mapOf(
            "schemaVersion" to 1, "key" to normalized, "host" to null,
            "lastAttemptAtUtc" to null, "lastSuccessAtUtc" to null,
            "lastStatus" to "UNAVAILABLE", "lastReasonCode" to "NO_PINNING_CHECK"
        )
        return mapOf(
            "schemaVersion" to 1, "key" to record.key, "host" to record.host,
            "lastAttemptAtUtc" to record.lastAttemptAtUtc,
            "lastSuccessAtUtc" to record.lastSuccessAtUtc,
            "lastStatus" to record.lastStatus, "lastReasonCode" to record.lastReasonCode
        )
    }

    private fun recordPinningCheck(key: String, host: String?, status: String, reasonCode: String) {
        val previous = pinningRecords[key]
        val checkedAt = utcTimestamp(System.currentTimeMillis())
        pinningRecords[key] = PinningRecord(
            key = key,
            host = host ?: previous?.host,
            lastAttemptAtUtc = checkedAt,
            lastSuccessAtUtc = if (status == "MATCH" || status == "OK") checkedAt else previous?.lastSuccessAtUtc,
            lastStatus = status,
            lastReasonCode = reasonCode
        )
    }

    /** Refreshes the signed policy, then requires a live native TLS check for the alias. */
    @Synchronized fun enforceStartupPinning(alias: String): Map<String, Any> {
        check(!closed) { "CLOSED" }
        require(alias.matches(Regex("^[A-Z][A-Z0-9_]{1,31}$"))) { "INVALID_ARGUMENT" }
        if (!initialized) initialize()
        val update = try {
            refreshRemotePolicy()
        } catch (e: Exception) {
            mapOf("status" to "ERROR", "reasonCode" to (e.message ?: "INTERNAL_ERROR"))
        }
        val verification = try {
            verifyStoredPolicyAlias(alias)
        } catch (e: Exception) {
            mapOf("status" to "ERROR", "reasonCode" to (e.message ?: "INTERNAL_ERROR"))
        }
        val allowed = verification["reasonCode"] == "OK"
        // Only an unreachable endpoint may be delegated to the app; pin, CA and policy failures always close.
        val notifyApp = !allowed && verification["reasonCode"] == "NETWORK_ERROR" &&
            NativeSignals.startupNetworkErrorPolicy() == 1
        return mapOf(
            "schemaVersion" to 1,
            "status" to if (allowed) "ALLOWED" else "BLOCKED",
            "reasonCode" to if (allowed) "PINNING_VERIFIED" else (verification["reasonCode"] ?: "INTERNAL_ERROR"),
            "alias" to alias,
            "update" to update,
            "verification" to verification,
            "action" to when {
                allowed -> "CONTINUE"
                notifyApp -> "NOTIFY_APP"
                else -> "CLOSE_ACTIVITY"
            }
        )
    }

    @Synchronized fun verifyIntegrity(): Map<String, Any> {
        check(!closed) { "CLOSED" }; check(initialized) { "NOT_INITIALIZED" }
        val started = android.os.SystemClock.elapsedRealtime()
        val native = NativeSignals.integrityStatuses()
            ?: return mapOf("schemaVersion" to 1, "status" to "UNAVAILABLE",
                "reasonCode" to "INTEGRITY_LIBRARY_UNAVAILABLE", "checks" to emptyList<Any>(),
                "durationMs" to (android.os.SystemClock.elapsedRealtime() - started))
        if (native.size != 5 || native[0] != 1) {
            return mapOf("schemaVersion" to 1, "status" to "UNAVAILABLE",
                "reasonCode" to "INTEGRITY_REFERENCE_NOT_CONFIGURED", "checks" to emptyList<Any>(),
                "durationMs" to (android.os.SystemClock.elapsedRealtime() - started))
        }
        val ids = listOf("FUNCTION_CODE", "EXECUTABLE_SEGMENTS", "GOT_REFERENCES")
        val checks = ids.mapIndexed { index, checkId ->
            val status = when (native[index + 1]) { 0 -> "MATCH"; 1 -> "MISMATCH"; else -> "ERROR" }
            mapOf("checkId" to checkId, "status" to status,
                "reasonCode" to if (checkId == "GOT_REFERENCES") when (native[4]) {
                    0 -> "REFERENCE_MATCH"
                    1 -> "TARGET_MODULE_UNAVAILABLE"
                    2 -> "PROVIDER_LOAD_FAILED"
                    3 -> "GOT_SLOT_MISSING"
                    4 -> "SYMBOL_RESOLUTION_FAILED"
                    5 -> "PROVIDER_MISMATCH"
                    6 -> "GOT_SLOT_UNREADABLE"
                    7 -> "GOT_TARGET_MISMATCH"
                    50 -> "PROVIDER_MISMATCH_CLOCK_GETTIME"
                    51 -> "PROVIDER_MISMATCH_OPEN"
                    else -> "REFERENCE_OR_MEMORY_UNAVAILABLE"
                } else when (status) {
                    "MATCH" -> "REFERENCE_MATCH"
                    "MISMATCH" -> "REFERENCE_DIFFERENT"
                    else -> "REFERENCE_OR_MEMORY_UNAVAILABLE"
                }, "source" to "libadjoe_integrity.so")
        }
        val overall = when {
            checks.any { it["status"] == "ERROR" } -> "ERROR"
            checks.any { it["status"] == "MISMATCH" } -> "MISMATCH"
            else -> "MATCH"
        }
        return mapOf("schemaVersion" to 1, "status" to overall,
            "reasonCode" to when (overall) {
                "MATCH" -> "ALL_REFERENCES_MATCH"
                "MISMATCH" -> "INTEGRITY_MISMATCH"
                else -> "INTEGRITY_CHECK_ERROR"
            }, "checks" to checks,
            "durationMs" to (android.os.SystemClock.elapsedRealtime() - started))
    }

    private fun unavailable(): Map<String, Any> {
        check(!closed) { "CLOSED" }
        check(initialized) { "NOT_INITIALIZED" }
        return mapOf("schemaVersion" to 1, "status" to "UNAVAILABLE", "reasonCode" to "NOT_IMPLEMENTED")
    }

    @Synchronized fun close() { closed = true; initialized = false; tlsPolicies.clear(); pinningRecords.clear() }
}
