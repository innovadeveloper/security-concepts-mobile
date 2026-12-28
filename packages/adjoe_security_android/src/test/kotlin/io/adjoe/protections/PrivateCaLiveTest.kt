package io.adjoe.protections

import java.io.FileInputStream
import java.net.URL
import java.security.cert.CertificateFactory
import java.security.cert.X509Certificate
import java.util.Base64
import javax.net.ssl.SSLSocket
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test

/** Explicitly opted-in live test; certificate and pin are supplied by the operator. */
class PrivateCaLiveTest {
    @Test fun acceptsConfiguredPinAndRejectsWrongPin() {
        val caPath = System.getenv("SECURITY_LAB_CA")
        val hostname = System.getenv("SECURITY_LAB_HOST")
        val observedPin = System.getenv("SECURITY_LAB_PIN")
        assumeTrue(!caPath.isNullOrBlank() && !hostname.isNullOrBlank() && !observedPin.isNullOrBlank())
        val ca = FileInputStream(caPath).use {
            CertificateFactory.getInstance("X.509").generateCertificate(it) as X509Certificate
        }
        val backup = "sha256/" + Base64.getEncoder().encodeToString(ByteArray(32) { 1 })
        val other = "sha256/" + Base64.getEncoder().encodeToString(ByteArray(32) { 2 })
        fun handshake(policy: DomainPinPolicy) {
            (policy.sslContext(ca).socketFactory.createSocket(hostname, 443) as SSLSocket).use { socket ->
                socket.soTimeout = 10000
                socket.sslParameters = socket.sslParameters.apply { endpointIdentificationAlgorithm = "HTTPS" }
                socket.startHandshake()
            }
        }
        handshake(DomainPinPolicy(hostname!!, listOf(observedPin!!, backup)))
        assertThrows(javax.net.ssl.SSLHandshakeException::class.java) {
            handshake(DomainPinPolicy(hostname, listOf(backup, other)))
        }
        val url = URL("https://$hostname/")
        assertTrue(PinnedHttpsProbe.head(url, DomainPinPolicy(hostname, listOf(observedPin, backup)), ca) in 200..399)
        assertThrows(javax.net.ssl.SSLHandshakeException::class.java) {
            PinnedHttpsProbe.head(url, DomainPinPolicy(hostname, listOf(backup, other)), ca)
        }
        assertThrows(IllegalArgumentException::class.java) {
            PinnedHttpsProbe.head(URL("https://different.example/"), DomainPinPolicy(hostname, listOf(observedPin, backup)), ca)
        }
    }
}
