package io.adjoe.protections

import java.io.Reader
import java.util.Locale

internal class MapsFormatException : Exception()
internal class MapsLimitException : Exception()

/** Scan at most four MiB and 16 KiB per line; no paths leave the process. */
internal fun countModuleMarkers(reader: Reader, maxChars: Int = 4 * 1024 * 1024, maxLine: Int = 16384): Int {
    val paths = mutableSetOf<String>()
    val line = StringBuilder()
    var count = 0
    var lines = 0
    val separators = Regex("\\s+")
    fun consumeLine() {
        val fields = line.toString().trim().split(separators, limit = 6)
        val address = fields.firstOrNull().orEmpty().split('-')
        if (fields.size < 5 || address.size != 2 || address.any { it.isEmpty() || it.any { c -> c !in '0'..'9' && c !in 'a'..'f' && c !in 'A'..'F' } }) throw MapsFormatException()
        if (fields.size == 6) {
            val path = fields[5].lowercase(Locale.ROOT)
            if (path.contains("frida-agent") || path.contains("frida-gadget")) paths.add(path)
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
    return paths.size
}
