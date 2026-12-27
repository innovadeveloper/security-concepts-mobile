package io.adjoe.protections

/** Initial Android facade. It reports unavailable until checks are implemented. */
class SecuritySdk {
    private var initialized = false
    private var closed = false

    @Synchronized fun initialize(): Map<String, Any> {
        check(!closed) { "CLOSED" }
        initialized = true
        return mapOf("schemaVersion" to 1, "status" to "INITIALIZED", "checksAvailable" to false)
    }

    @Synchronized fun collectSignals(): Map<String, Any> = unavailable()
    @Synchronized fun verifyIntegrity(): Map<String, Any> = unavailable()

    private fun unavailable(): Map<String, Any> {
        check(!closed) { "CLOSED" }
        check(initialized) { "NOT_INITIALIZED" }
        return mapOf("schemaVersion" to 1, "status" to "UNAVAILABLE", "reasonCode" to "NOT_IMPLEMENTED")
    }

    @Synchronized fun close() { closed = true; initialized = false }
}
