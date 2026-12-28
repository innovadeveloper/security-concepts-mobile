package io.adjoe.protections

import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.Assert.assertThrows
import java.io.StringReader

class ModuleMarkerCheckTest {
    @Test fun countsDistinctMappedPaths() {
        val lines = listOf(
            "1000-2000 r-xp 0000 00:00 1 /tmp/frida-agent.so",
            "2000-3000 r--p 1000 00:00 1 /tmp/frida-agent.so",
            "3000-4000 r-xp 0000 00:00 2 /tmp/FRIDA-GADGET.so",
            "4000-5000 rw-p 0000 00:00 0 [anon:frida-agent]"
        )
        assertEquals(3, countModuleMarkers(StringReader(lines.joinToString("\n", postfix = "\n"))))
    }

    @Test fun ignoresMissingPathAndUnrelatedModules() {
        val lines = listOf(
            "1000-2000 rw-p 0000 00:00 0", "2000-3000 r-xp 0000 00:00 1 /lib/libnormal.so"
        )
        assertEquals(0, countModuleMarkers(StringReader(lines.joinToString("\n", postfix = "\n"))))
    }

    @Test fun rejectsTruncatedAndOversizedMaps() {
        assertThrows(MapsFormatException::class.java) { countModuleMarkers(StringReader("")) }
        assertThrows(MapsFormatException::class.java) { countModuleMarkers(StringReader("1000-2000 rw-p 0000 00:00 0")) }
        assertThrows(MapsLimitException::class.java) { countModuleMarkers(StringReader("1000-2000 rw-p 0000 00:00 0\n"), maxChars = 10) }
        assertThrows(MapsLimitException::class.java) { countModuleMarkers(StringReader("1000-2000 rw-p 0000 00:00 0\n"), maxLine = 10) }
    }
}
