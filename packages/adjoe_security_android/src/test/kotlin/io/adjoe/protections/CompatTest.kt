package io.adjoe.protections

import java.util.Base64
import java.util.Random
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CompatTest {
    @Test fun base64MatchesPlatformEncoder() {
        val random = Random(1)
        for (size in 0..100) {
            val bytes = ByteArray(size).also { random.nextBytes(it) }
            assertEquals(Base64.getEncoder().encodeToString(bytes), encodeBase64(bytes))
        }
    }

    @Test fun acceptsOnlyCanonicalSha256Pins() {
        val random = Random(2)
        repeat(200) {
            val pin = encodeBase64(ByteArray(32).also { random.nextBytes(it) })
            assertTrue(isCanonicalSha256Base64(pin))
        }
        val zero = encodeBase64(ByteArray(32))
        assertFalse(isCanonicalSha256Base64(zero.dropLast(1)))
        assertFalse(isCanonicalSha256Base64(zero.replaceRange(42, 43, "B")))
        assertFalse(isCanonicalSha256Base64(zero.replaceRange(5, 6, "-")))
        assertFalse(isCanonicalSha256Base64(zero.replaceRange(5, 6, "=")))
        assertFalse(isCanonicalSha256Base64(encodeBase64(ByteArray(31))))
        assertFalse(isCanonicalSha256Base64(encodeBase64(ByteArray(33))))
    }

    @Test fun timestampIsIsoUtc() {
        assertEquals("1970-01-01T00:00:00.000Z", utcTimestamp(0))
        assertEquals("2026-12-30T10:00:00.123Z",
            utcTimestamp(java.time.Instant.parse("2026-12-30T10:00:00.123Z").toEpochMilli()))
    }
}
