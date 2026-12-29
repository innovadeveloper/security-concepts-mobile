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

    private fun signals(vararg lines: String) =
        countMapsSignals(StringReader(lines.joinToString("\n", postfix = "\n")))

    @Test fun detectsWritableExecAnonymous() {
        val c = signals(
            "f03bb000-f03ce000 rwxp 00000000 00:00 0 ",
            "f0e82000-f0e89000 rwxp 00000000 00:00 0 ",
            "1000-2000 r-xp 0000 00:00 1 /lib/libc.so"
        )
        assertEquals(2, c.writableExecMappings)
        assertEquals(0, c.moduleMarkers)
        assertEquals(0, c.privateExecMemfd)
    }

    @Test fun ignoresWritableExecWithFile() {
        val c = signals("1000-2000 rwxp 0000 fd:00 1 /apex/com.android.runtime/lib/bionic/libc.so")
        assertEquals(0, c.writableExecMappings)
    }

    @Test fun detectsPrivateExecMemfd() {
        val c = signals(
            "dbcee000-dd2a4000 r-xp 00000000 00:05 1 /memfd:hwkmt-gzytn-32.so (deleted)",
            "dd2a4000-dd2a5000 r-xp 00100000 00:05 1 /memfd:hwkmt-gzytn-32.so (deleted)"
        )
        assertEquals(2, c.privateExecMemfd)
        assertEquals(0, c.moduleMarkers)
    }

    @Test fun ignoresSharedJitCacheMemfd() {
        val c = signals("88ae8000-8aae8000 r-xs 02000000 00:05 1 /memfd:jit-cache (deleted)")
        assertEquals(0, c.privateExecMemfd)
    }

    @Test fun ignoresPrivateJitCacheMemfd() {
        val c = signals("88ae8000-8aae8000 r-xp 02000000 00:05 1 /memfd:jit-cache (deleted)")
        assertEquals(0, c.privateExecMemfd)
    }

    @Test fun cleanProcessHasNoSignals() {
        val c = signals(
            "05296000-05297000 r-xp 00001000 fd:00 1 /system/bin/app_process32",
            "88ae8000-8aae8000 r-xs 02000000 00:05 1 /memfd:jit-cache (deleted)",
            "f56e4000-f56e5000 r-xp 00000000 00:00 0 [sigpage]",
            "ffff0000-ffff1000 r-xp 00000000 00:00 0 [vectors]"
        )
        assertEquals(0, c.moduleMarkers)
        assertEquals(0, c.writableExecMappings)
        assertEquals(0, c.privateExecMemfd)
    }
}
