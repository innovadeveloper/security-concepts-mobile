package io.adjoe.protections

import java.util.Locale

/** Narrow, versioned heuristics. They cannot establish device authenticity. */
internal fun evaluateEmulatorProperties(fingerprint: String?, model: String?, hardware: String?): Map<String, Any> {
    val fingerprintValue = fingerprint?.trim()?.lowercase(Locale.ROOT).orEmpty()
    val modelValue = model?.trim()?.lowercase(Locale.ROOT).orEmpty()
    val hardwareValue = hardware?.trim()?.lowercase(Locale.ROOT).orEmpty()
    val present = listOf(fingerprintValue, modelValue, hardwareValue).count { it.isNotEmpty() && it != "unknown" }
    val markers = mutableListOf<String>()
    if (fingerprintValue.startsWith("generic/") || fingerprintValue.startsWith("generic_")) markers.add("GENERIC_FINGERPRINT")
    if (modelValue.contains("android sdk built for") || modelValue.contains("sdk_gphone")) markers.add("SDK_MODEL")
    if (hardwareValue == "goldfish" || hardwareValue == "ranchu") markers.add("EMULATOR_HARDWARE")
    return mapOf(
        "status" to if (markers.isNotEmpty()) "DETECTED" else if (present < 3) "UNAVAILABLE" else "CLEAR",
        "reasonCode" to if (markers.isNotEmpty()) "EMULATOR_MARKER" else if (present < 3) "PROPERTY_UNAVAILABLE" else "NOT_OBSERVED",
        "observability" to if (present < 3) "PARTIAL" else "COMPLETE",
        "observation" to mapOf("markers" to markers, "propertiesAvailable" to present)
    )
}
