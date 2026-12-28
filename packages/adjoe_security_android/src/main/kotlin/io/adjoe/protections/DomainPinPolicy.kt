package io.adjoe.protections

import java.net.IDN
import java.security.KeyStore
import java.security.MessageDigest
import java.security.SecureRandom
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import java.util.Base64
import java.util.Locale
import javax.net.ssl.SSLContext
import javax.net.ssl.TrustManagerFactory
import javax.net.ssl.X509TrustManager

/** A domain-specific TLS building block. The caller must enforce hostname verification. */
internal class DomainPinPolicy(hostname: String, pins: Collection<String>) {
    val hostname: String = canonicalHost(hostname)
    private val pins: Set<String> = pins.map { pin ->
        require(pin.startsWith("sha256/")) { "INVALID_PIN" }
        val encoded = pin.removePrefix("sha256/")
        val bytes = try { Base64.getDecoder().decode(encoded) } catch (_: IllegalArgumentException) {
            throw IllegalArgumentException("INVALID_PIN")
        }
        require(bytes.size == 32 && Base64.getEncoder().encodeToString(bytes) == encoded) { "INVALID_PIN" }
        encoded
    }.toSet()

    init { require(this.pins.size >= 2 && this.pins.size == pins.size) { "TWO_DISTINCT_PINS_REQUIRED" } }

    /** Restricts trust to the provided CA; the caller must verify hostname during TLS. */
    fun sslContext(ca: X509Certificate): SSLContext {
        require(ca.basicConstraints >= 0) { "CA_REQUIRED" }
        val store = KeyStore.getInstance(KeyStore.getDefaultType()).apply {
            load(null, null)
            setCertificateEntry("private-ca", ca)
        }
        val factory = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm())
        factory.init(store)
        val delegate = factory.trustManagers.filterIsInstance<X509TrustManager>().single()
        val manager = object : X509TrustManager {
            override fun getAcceptedIssuers(): Array<X509Certificate> = delegate.acceptedIssuers
            override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) =
                delegate.checkClientTrusted(chain, authType)
            override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {
                delegate.checkServerTrusted(chain, authType)
                val matches = chain.any { cert ->
                    val digest = MessageDigest.getInstance("SHA-256").digest(cert.publicKey.encoded)
                    Base64.getEncoder().encodeToString(digest) in pins
                }
                if (!matches) throw CertificateException("PIN_MISMATCH")
            }
        }
        return SSLContext.getInstance("TLS").apply { init(null, arrayOf(manager), SecureRandom()) }
    }

    companion object {
        internal fun canonicalHost(input: String): String {
            require(input.isNotEmpty() && !input.endsWith('.') && '*' !in input && ':' !in input) { "INVALID_HOST" }
            val ascii = IDN.toASCII(input, IDN.USE_STD3_ASCII_RULES).lowercase(Locale.ROOT)
            require(ascii.length <= 253 && ascii.contains('.') && ascii.split('.').all { it.isNotEmpty() && it.length <= 63 }) { "INVALID_HOST" }
            return ascii
        }
    }
}
