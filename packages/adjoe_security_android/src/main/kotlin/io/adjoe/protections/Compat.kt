package io.adjoe.protections

import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

// java.util.Base64 and java.time need API 26; these helpers keep API 24 working
// without requiring core library desugaring in the consumer app.
private const val BASE64_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

/** Standard Base64 with padding and no line breaks. */
internal fun encodeBase64(bytes: ByteArray): String {
    val out = StringBuilder((bytes.size + 2) / 3 * 4)
    for (i in bytes.indices step 3) {
        val left = bytes.size - i
        val group = ((bytes[i].toInt() and 0xff) shl 16) or
            ((if (left > 1) bytes[i + 1].toInt() and 0xff else 0) shl 8) or
            (if (left > 2) bytes[i + 2].toInt() and 0xff else 0)
        out.append(BASE64_ALPHABET[group shr 18 and 63]).append(BASE64_ALPHABET[group shr 12 and 63])
        out.append(if (left > 1) BASE64_ALPHABET[group shr 6 and 63] else '=')
        out.append(if (left > 2) BASE64_ALPHABET[group and 63] else '=')
    }
    return out.toString()
}

/** True only for the canonical Base64 text of exactly 32 bytes (a SHA-256 digest). */
internal fun isCanonicalSha256Base64(text: String): Boolean =
    text.length == 44 && text[43] == '=' &&
        (0 until 43).all { BASE64_ALPHABET.indexOf(text[it]) >= 0 } &&
        // 43 symbols carry 258 bits: the two unused bits must be zero.
        BASE64_ALPHABET.indexOf(text[42]) and 3 == 0

/** ISO-8601 UTC timestamp with milliseconds. */
internal fun utcTimestamp(millis: Long): String =
    SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US)
        .apply { timeZone = TimeZone.getTimeZone("UTC") }.format(Date(millis))
