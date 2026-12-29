package io.adjoe.protections

import java.io.Reader
import java.util.Locale

internal class MapsFormatException : Exception()
internal class MapsLimitException : Exception()

internal data class MapsCounters(
    val moduleMarkers: Int,
    val writableExecMappings: Int,
    val privateExecMemfd: Int
)

/** Scan at most four MiB and 16 KiB per line; no paths leave the process. */
internal fun countMapsSignals(reader: Reader, maxChars: Int = 4 * 1024 * 1024, maxLine: Int = 16384): MapsCounters {
    val modulePaths = mutableSetOf<String>()
    var writableExec = 0
    var privateExecMemfd = 0
    val line = StringBuilder()
    var count = 0
    var lines = 0
    val separators = Regex("\\s+")
    fun consumeLine() {
        val fields = line.toString().trim().split(separators, limit = 6)
        val address = fields.firstOrNull().orEmpty().split('-')
        if (fields.size < 5 || address.size != 2 || address.any { it.isEmpty() || it.any { c -> c !in '0'..'9' && c !in 'a'..'f' && c !in 'A'..'F' } }) throw MapsFormatException()
        val perms = if (fields.size >= 2) fields[1] else ""
        val path = if (fields.size == 6) fields[5].lowercase(Locale.ROOT) else ""
        val isExec = perms.length >= 3 && perms[2] == 'x'
        val isWrite = perms.length >= 2 && perms[1] == 'w'
        val isPrivate = perms.length >= 4 && perms[3] == 'p'
        val hasFile = path.isNotEmpty()
        if (path.contains("frida-agent") || path.contains("frida-gadget")) modulePaths.add(path)
        if (isExec) {
            if (isWrite && !hasFile) writableExec++
            if (hasFile && isPrivate && path.startsWith("/memfd:") && !path.contains("jit-cache")) privateExecMemfd++
        }
        lines++
        line.setLength(0)
    }
    while (true) {
        val c = reader.read()
        if (c < 0) break
        if (++count > maxChars) throw MapsLimitException()
        if (c == '\n'.code) consumeLine() else {
            if (line.length >= maxLine) throw MapsLimitException()
            line.append(c.toChar())
        }
    }
    if (lines == 0 || line.isNotEmpty()) throw MapsFormatException()
    return MapsCounters(modulePaths.size, writableExec, privateExecMemfd)
}

/** Backward-compatible wrapper for existing callers and tests. */
internal fun countModuleMarkers(reader: Reader, maxChars: Int = 4 * 1024 * 1024, maxLine: Int = 16384): Int =
    countMapsSignals(reader, maxChars, maxLine).moduleMarkers
