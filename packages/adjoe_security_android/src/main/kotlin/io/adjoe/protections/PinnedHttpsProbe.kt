package io.adjoe.protections

import java.net.URL
import java.security.cert.X509Certificate
import javax.net.ssl.HttpsURLConnection

/** Laboratory HEAD request. Keep internal until the client integration is finalized. */
internal object PinnedHttpsProbe {
    fun head(url: URL, policy: DomainPinPolicy, ca: X509Certificate): Int {
        require(url.protocol.equals("https", ignoreCase = true) && url.userInfo == null &&
            DomainPinPolicy.canonicalHost(url.host) == policy.hostname) { "DOMAIN_MISMATCH" }
        val connection = url.openConnection() as HttpsURLConnection
        try {
            connection.instanceFollowRedirects = false
            connection.connectTimeout = 10000
            connection.readTimeout = 10000
            connection.requestMethod = "HEAD"
            connection.sslSocketFactory = policy.sslContext(ca).socketFactory
            // HttpsURLConnection performs the platform's hostname verification.
            return connection.responseCode
        } finally {
            connection.disconnect()
        }
    }
}
