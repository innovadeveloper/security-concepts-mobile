package io.adjoe.protections

/** Parse proc status strictly; missing or malformed data must never become CLEAR. */
internal fun parseTracerPid(lines: Sequence<String>): Int? {
    val matches = lines.filter { it.startsWith("TracerPid:") }.toList()
    if (matches.size != 1) return null
    val value = matches.single().substringAfter(':').trim()
    if (value.isEmpty() || value.any { it !in '0'..'9' }) return null
    return value.toIntOrNull()
}
