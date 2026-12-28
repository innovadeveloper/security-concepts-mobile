package io.adjoe.protections

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TracerPidCheckTest {
    @Test fun parsesZeroAndPositiveValues() {
        assertEquals(0, parseTracerPid(sequenceOf("Name: app", "TracerPid:\t0")))
        assertEquals(1234, parseTracerPid(sequenceOf("TracerPid: 1234")))
    }

    @Test fun rejectsMissingMalformedAndDuplicateValues() {
        assertNull(parseTracerPid(sequenceOf("Name: app")))
        assertNull(parseTracerPid(sequenceOf("TracerPid: -1")))
        assertNull(parseTracerPid(sequenceOf("TracerPid: 999999999999999999999")))
        assertNull(parseTracerPid(sequenceOf("TracerPid: 0", "TracerPid: 1")))
    }
}
