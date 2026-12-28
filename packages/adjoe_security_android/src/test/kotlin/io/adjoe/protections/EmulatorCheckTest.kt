package io.adjoe.protections

import org.junit.Assert.assertEquals
import org.junit.Test

class EmulatorCheckTest {
    @Test fun detectsKnownHardwareEvenWhenOtherPropertiesAreMissing() {
        val result = evaluateEmulatorProperties(null, "unknown", "ranchu")
        assertEquals("DETECTED", result["status"])
        assertEquals("PARTIAL", result["observability"])
    }

    @Test fun incompletePropertiesCannotProduceClear() {
        assertEquals("UNAVAILABLE", evaluateEmulatorProperties("brand/device", null, "device")["status"])
    }

    @Test fun knownNonMatchingPropertiesAreClearForTheseMarkersOnly() {
        assertEquals("CLEAR", evaluateEmulatorProperties("vendor/device", "phone", "chipset")["status"])
    }
}
