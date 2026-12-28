#include <jni.h>
#include <openssl/ssl.h>
#include <openssl/pem.h>
#include <openssl/evp.h>
#include <openssl/x509v3.h>
#include <arpa/inet.h>
#include <fcntl.h>
#include <netdb.h>
#include <poll.h>
#include <unistd.h>
#include <cerrno>
#include <cstring>
#include <memory>
#include <string>
#include <vector>
#include <ctime>
#include "update_policy.h"
#include "update_store.h"
bool adjoe_parse_update_http(const std::string&, std::string&);
extern "C" int adjoe_verify_update_envelope(const char*, size_t, const char*, unsigned char*, size_t, size_t*);
#ifdef ADJOE_CA_HEADER
#include ADJOE_CA_HEADER
#endif

// 0=match, 1=network, 2=TLS/certificate, 3=pin mismatch,
// 4=invalid configuration, 5=internal error, 6=unavailable.
namespace {
using Context = std::unique_ptr<SSL_CTX, decltype(&SSL_CTX_free)>;
using Session = std::unique_ptr<SSL, decltype(&SSL_free)>;
using Cert = std::unique_ptr<X509, decltype(&X509_free)>;
using Buffer = std::unique_ptr<BIO, decltype(&BIO_free)>;

struct Socket { int fd = -1; ~Socket() { if (fd >= 0) close(fd); } };

bool valid_host(const std::string& host) {
    if (host.empty() || host.size() > 253 || host.front() == '.' || host.back() == '.') return false;
    for (char c : host) if (!(c >= 'a' && c <= 'z') && !(c >= '0' && c <= '9') && c != '-' && c != '.') return false;
    return host.find('.') != std::string::npos && host.find("..") == std::string::npos;
}

int connect_host(const std::string& host, int port, bool numeric) {
    addrinfo hints{}; hints.ai_family = AF_UNSPEC; hints.ai_socktype = SOCK_STREAM;
    if (numeric) hints.ai_flags = AI_NUMERICHOST;
    addrinfo* raw = nullptr;
    // DNS resolution can block independently of the socket timeouts.
    if (getaddrinfo(host.c_str(), std::to_string(port).c_str(), &hints, &raw) != 0) return -1;
    std::unique_ptr<addrinfo, decltype(&freeaddrinfo)> addresses(raw, freeaddrinfo);
    for (auto* p = raw; p; p = p->ai_next) {
        int fd = socket(p->ai_family, p->ai_socktype, p->ai_protocol);
        if (fd < 0) continue;
        int flags = fcntl(fd, F_GETFL, 0);
        if (flags < 0 || fcntl(fd, F_SETFL, flags | O_NONBLOCK) < 0) { close(fd); continue; }
        int rc = connect(fd, p->ai_addr, p->ai_addrlen);
        if (rc < 0 && errno == EINPROGRESS) {
            pollfd event{fd, POLLOUT, 0};
            rc = poll(&event, 1, 5000);
            int error = 0; socklen_t length = sizeof(error);
            rc = (rc > 0 && getsockopt(fd, SOL_SOCKET, SO_ERROR, &error, &length) == 0 && error == 0) ? 0 : -1;
        }
        if (rc == 0 && fcntl(fd, F_SETFL, flags) == 0) {
            timeval timeout{5, 0};
            if (setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) == 0 &&
                setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)) == 0) return fd;
        }
        close(fd);
    }
    return -1;
}

int check(const std::string& host, int port, const std::string& pem, const std::vector<std::string>& pins, const std::string& connect_ip = {}, const char* get_path = nullptr, std::string* response = nullptr) {
    if (!valid_host(host) || port < 1 || port > 65535 || pem.empty() || pem.size() > 524288 || pins.size() < 2 || pins.size() > 8) return 4;
    std::vector<std::vector<unsigned char>> decoded;
    for (const auto& pin : pins) {
        if (pin.size() != 51 || pin.compare(0, 7, "sha256/") != 0 || pin.back() != '=') return 4;
        unsigned char bytes[36];
        int n = EVP_DecodeBlock(bytes, reinterpret_cast<const unsigned char*>(pin.data() + 7), 44);
        if (n != 33) return 4;
        std::vector<unsigned char> digest(bytes, bytes + 32);
        for (const auto& previous : decoded) if (previous == digest) return 4;
        decoded.push_back(digest);
    }
    Context ctx(SSL_CTX_new(TLS_client_method()), SSL_CTX_free);
    if (!ctx || !SSL_CTX_set_min_proto_version(ctx.get(), TLS1_2_VERSION)) return 5;
    SSL_CTX_set_verify(ctx.get(), SSL_VERIFY_PEER, nullptr);
    Buffer input(BIO_new_mem_buf(pem.data(), static_cast<int>(pem.size())), BIO_free);
    if (!input) return 5;
    unsigned int ca_count = 0;
    while (BIO_ctrl_pending(input.get()) > 0) {
        Cert ca(PEM_read_bio_X509(input.get(), nullptr, nullptr, nullptr), X509_free);
        if (!ca) return 4;
        if (++ca_count > 8 || X509_check_ca(ca.get()) <= 0 || X509_STORE_add_cert(SSL_CTX_get_cert_store(ctx.get()), ca.get()) != 1) return 4;
    }
    if (!ca_count) return 4;
    Socket socket; socket.fd = connect_host(connect_ip.empty() ? host : connect_ip, port, !connect_ip.empty());
    if (socket.fd < 0) return 1;
    Session tls(SSL_new(ctx.get()), SSL_free);
    if (!tls || SSL_set_fd(tls.get(), socket.fd) != 1 || SSL_set_tlsext_host_name(tls.get(), host.c_str()) != 1 ||
        SSL_set1_host(tls.get(), host.c_str()) != 1) return 5;
    X509_VERIFY_PARAM_set_hostflags(SSL_get0_param(tls.get()), X509_CHECK_FLAG_NEVER_CHECK_SUBJECT);
    const int connected = SSL_connect(tls.get());
    if (connected != 1) {
        const int error = SSL_get_error(tls.get(), connected);
        if (SSL_get_verify_result(tls.get()) != X509_V_OK) return 2;
        if (error == SSL_ERROR_SYSCALL || error == SSL_ERROR_WANT_READ || error == SSL_ERROR_WANT_WRITE || error == SSL_ERROR_ZERO_RETURN) return 1;
        return 2;
    }
    if (SSL_get_verify_result(tls.get()) != X509_V_OK) return 2;
    Cert leaf(SSL_get1_peer_certificate(tls.get()), X509_free);
    if (!leaf) return 2;
    X509_PUBKEY* public_key = X509_get_X509_PUBKEY(leaf.get());
    int length = public_key ? i2d_X509_PUBKEY(public_key, nullptr) : -1;
    if (length <= 0 || length > 65536) return 5;
    std::vector<unsigned char> der(length); unsigned char* cursor = der.data();
    if (i2d_X509_PUBKEY(public_key, &cursor) != length) return 5;
    unsigned char digest[EVP_MAX_MD_SIZE]; unsigned int digest_len = 0;
    if (EVP_Digest(der.data(), der.size(), digest, &digest_len, EVP_sha256(), nullptr) != 1 || digest_len != 32) return 5;
    bool matched = false;
    for (const auto& pin : decoded) if (CRYPTO_memcmp(pin.data(), digest, 32) == 0) matched = true;
    if (!matched) return 3;
    if (!get_path && !response) return 0;
    if (!get_path || !response) return 4;
    const std::string path(get_path);
    if (path.empty() || path.size() > 256 || path[0] != '/') return 4;
    for (const char c : path) {
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
              (c >= '0' && c <= '9') || c == '/' || c == '-' || c == '_' || c == '.' || c == '~')) return 4;
    }
    if (path.find("..") != std::string::npos) return 4;
    const std::string request = "GET " + path + " HTTP/1.0\r\nHost: " + host +
        "\r\nAccept: application/json\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n";
    size_t written = 0;
    while (written < request.size()) {
        const int n = SSL_write(tls.get(), request.data() + written, static_cast<int>(request.size() - written));
        if (n <= 0) return 1;
        written += static_cast<size_t>(n);
    }
    std::string received;
    char buffer[4096];
    while (true) {
        const int n = SSL_read(tls.get(), buffer, sizeof(buffer));
        if (n <= 0) {
            const int error = SSL_get_error(tls.get(), n);
            if (error != SSL_ERROR_ZERO_RETURN) return 1;
            break;
        }
        if (received.size() + static_cast<size_t>(n) > 262144) return 4;
        received.append(buffer, static_cast<size_t>(n));
    }
    if (!adjoe_parse_update_http(received, *response)) return 4;
    return 0;
}
}

// Downloads using the pinned bootstrap connection, then returns only signed bytes.
// This does not parse, persist or activate the policy.
int adjoe_download_verified_update(std::string& payload, std::string* signed_envelope = nullptr, const std::string* directory = nullptr) {
    payload.clear();
#if defined(ADJOE_CA_HEADER) && defined(ADJOE_HAS_UPDATE)
    const EmbeddedPolicy* bootstrap = nullptr;
    for (unsigned int i = 0; i < kEmbeddedPolicyCount; ++i) {
        if (std::strcmp(kUpdateAlias, kEmbeddedPolicies[i].alias) == 0) {
            bootstrap = &kEmbeddedPolicies[i];
            break;
        }
    }
    if (!bootstrap) return 4;
    std::vector<AdjoePolicyDomain> allowed;
    for (unsigned int i = 0; i < kEmbeddedPolicyCount; ++i) {
        AdjoePolicyDomain entry;
        entry.alias = kEmbeddedPolicies[i].alias;
        entry.host = kEmbeddedPolicies[i].host;
        allowed.push_back(std::move(entry));
    }
    const std::time_t now = std::time(nullptr);
    if (now <= 0) return 9;
    std::string ca_bundle(bootstrap->pem);
    std::vector<std::string> pins(bootstrap->pins, bootstrap->pins + bootstrap->pin_count);
    if (directory) {
        AdjoeUpdatePolicy stored;
        int state = adjoe_load_signed_policy(*directory, reinterpret_cast<const char*>(kUpdatePublicKey),
                                             static_cast<uint64_t>(now), allowed, stored);
        if (state == 0) {
            bool found = false;
            for (const auto& item : stored.domains) if (item.alias == kUpdateAlias) {
                ca_bundle.clear(); for (const auto& ca : item.ca_pem) ca_bundle += ca;
                pins = item.pins; found = true; break;
            }
            if (!found) return 9;
        } else if (state != 1) return state == 2 ? 9 : 10;
    }
    std::string envelope;
    const int status = check(bootstrap->host, 443, ca_bundle, pins, {}, kUpdatePath, &envelope);
    if (status != 0) return status;
    std::vector<unsigned char> verified(131072);
    size_t length = 0;
    if (!adjoe_verify_update_envelope(envelope.data(), envelope.size(),
            reinterpret_cast<const char*>(kUpdatePublicKey), verified.data(), verified.size(), &length)) return 8;
    AdjoeUpdatePolicy policy;
    const std::string candidate(reinterpret_cast<const char*>(verified.data()), length);
    if (now <= 0 || !adjoe_validate_update_policy(candidate, static_cast<uint64_t>(now), allowed, policy)) return 9;
    payload = candidate;
    if (signed_envelope) *signed_envelope = envelope;
    return 0;
#else
    return 6;
#endif
}

extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_storeDownloadedUpdate(JNIEnv* env, jobject, jstring directory) {
#if defined(ADJOE_CA_HEADER) && defined(ADJOE_HAS_UPDATE)
    if (!directory) return 4;
    const char* value = env->GetStringUTFChars(directory, nullptr);
    if (!value) return 5;
    std::string path(value);
    env->ReleaseStringUTFChars(directory, value);
    std::string payload, envelope;
    int status = adjoe_download_verified_update(payload, &envelope, &path);
    if (status != 0) return status;
    std::vector<AdjoePolicyDomain> allowed;
    for (unsigned int i = 0; i < kEmbeddedPolicyCount; ++i) {
        AdjoePolicyDomain item; item.alias = kEmbeddedPolicies[i].alias; item.host = kEmbeddedPolicies[i].host;
        allowed.push_back(std::move(item));
    }
    const auto now = std::time(nullptr);
    if (now <= 0) return 9;
    AdjoeUpdatePolicy candidate;
    if (!adjoe_validate_update_policy(payload, static_cast<uint64_t>(now), allowed, candidate)) return 9;
    AdjoeUpdatePolicy current;
    const int state = adjoe_load_signed_policy(path, reinterpret_cast<const char*>(kUpdatePublicKey),
                                               static_cast<uint64_t>(now), allowed, current);
    // Before persisting a newer version, prove its CA and pins reach the update endpoint.
    // Otherwise a signed policy with wrong pins would block every later update.
    if (state != 0 || candidate.version > current.version) {
        const AdjoePolicyDomain* endpoint = nullptr;
        for (const auto& item : candidate.domains) if (item.alias == kUpdateAlias) { endpoint = &item; break; }
        if (!endpoint) return 9;
        std::string bundle;
        for (const auto& ca : endpoint->ca_pem) bundle += ca;
        const int probe = check(endpoint->host, 443, bundle, endpoint->pins);
        if (probe == 1) return 1;
        if (probe != 0) return 13;
    }
    const int stored = adjoe_store_signed_policy(path, envelope, reinterpret_cast<const char*>(kUpdatePublicKey),
                                                 static_cast<uint64_t>(now), allowed);
    return stored == 0 ? 0 : stored == 4 ? 12 : stored == 2 ? 9 : 10;
#else
    (void)env; (void)directory; return 6;
#endif
}

extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_loadStoredUpdate(JNIEnv* env, jobject, jstring directory) {
#if defined(ADJOE_CA_HEADER) && defined(ADJOE_HAS_UPDATE)
    if (!directory) return 4;
    const char* value = env->GetStringUTFChars(directory, nullptr);
    if (!value) return 5;
    std::string path(value);
    env->ReleaseStringUTFChars(directory, value);
    std::vector<AdjoePolicyDomain> allowed;
    for (unsigned int i = 0; i < kEmbeddedPolicyCount; ++i) {
        AdjoePolicyDomain item; item.alias = kEmbeddedPolicies[i].alias; item.host = kEmbeddedPolicies[i].host;
        allowed.push_back(std::move(item));
    }
    const auto now = std::time(nullptr);
    if (now <= 0) return 9;
    AdjoeUpdatePolicy policy;
    const int result = adjoe_load_signed_policy(path, reinterpret_cast<const char*>(kUpdatePublicKey),
                                                static_cast<uint64_t>(now), allowed, policy);
    return result == 0 ? 0 : result == 1 ? 11 : result == 2 ? 9 : 10;
#else
    (void)env; (void)directory; return 6;
#endif
}

extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_verifyStoredAlias(JNIEnv* env, jobject, jstring directory, jstring requested) {
#if defined(ADJOE_CA_HEADER) && defined(ADJOE_HAS_UPDATE)
    if (!directory || !requested) return 4;
    const char* d = env->GetStringUTFChars(directory, nullptr);
    const char* a = env->GetStringUTFChars(requested, nullptr);
    if (!d || !a) {
        if (d) env->ReleaseStringUTFChars(directory, d);
        if (a) env->ReleaseStringUTFChars(requested, a);
        return 5;
    }
    std::string path(d), alias(a);
    env->ReleaseStringUTFChars(directory, d); env->ReleaseStringUTFChars(requested, a);
    std::vector<AdjoePolicyDomain> allowed;
    for (unsigned int i = 0; i < kEmbeddedPolicyCount; ++i) {
        AdjoePolicyDomain item; item.alias = kEmbeddedPolicies[i].alias; item.host = kEmbeddedPolicies[i].host;
        allowed.push_back(std::move(item));
    }
    const auto now = std::time(nullptr);
    if (now <= 0) return 9;
    AdjoeUpdatePolicy policy;
    const int status = adjoe_load_signed_policy(path, reinterpret_cast<const char*>(kUpdatePublicKey),
                                                 static_cast<uint64_t>(now), allowed, policy);
    if (status != 0) return status == 1 ? 11 : status == 2 ? 9 : 10;
    for (const auto& entry : policy.domains) {
        if (entry.alias != alias) continue;
        std::string bundle;
        for (const auto& certificate : entry.ca_pem) bundle += certificate;
        return check(entry.host, 443, bundle, entry.pins);
    }
    return 7;
#else
    (void)env; (void)directory; (void)requested; return 6;
#endif
}

extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_downloadVerifiedUpdate(JNIEnv*, jobject) {
    std::string payload;
    return adjoe_download_verified_update(payload);
}

extern "C" __attribute__((visibility("default"), noinline))
int32_t adjoe_tls_check(const char* host, int port, const char* ca, const char* const* pins, size_t count) {
    if (!host || !ca || !pins || count > 8) return 4;
    std::vector<std::string> values;
    for (size_t i = 0; i < count; ++i) { if (!pins[i]) return 4; values.emplace_back(pins[i]); }
    return check(host, port, ca, values);
}

extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_checkTls(JNIEnv* env, jobject, jstring host, jint port, jstring pem, jobjectArray pins, jstring connect_ip) {
    if (!host || !pem || !pins) return 4;
    const char* host_text = env->GetStringUTFChars(host, nullptr);
    const char* pem_text = env->GetStringUTFChars(pem, nullptr);
    if (!host_text || !pem_text) {
        if (host_text) env->ReleaseStringUTFChars(host, host_text);
        if (pem_text) env->ReleaseStringUTFChars(pem, pem_text);
        return 5;
    }
    std::string hostname(host_text), certificate(pem_text);
    env->ReleaseStringUTFChars(host, host_text); env->ReleaseStringUTFChars(pem, pem_text);
    jsize count = env->GetArrayLength(pins);
    if (count < 2 || count > 8) return 4;
    std::vector<std::string> values;
    for (jsize i = 0; i < count; ++i) {
        auto item = static_cast<jstring>(env->GetObjectArrayElement(pins, i));
        if (!item) return 4;
        const char* value = env->GetStringUTFChars(item, nullptr);
        if (!value) { env->DeleteLocalRef(item); return 5; }
        values.emplace_back(value);
        env->ReleaseStringUTFChars(item, value); env->DeleteLocalRef(item);
    }
    std::string ip;
    if (connect_ip) {
        const char* address = env->GetStringUTFChars(connect_ip, nullptr);
        if (!address) return 5;
        ip = address;
        env->ReleaseStringUTFChars(connect_ip, address);
        unsigned char parsed[16];
        if (inet_pton(AF_INET, ip.c_str(), parsed) != 1 && inet_pton(AF_INET6, ip.c_str(), parsed) != 1) return 4;
    }
    return check(hostname, port, certificate, values, ip);
}

extern "C" JNIEXPORT jstring JNICALL
Java_io_adjoe_protections_NativeSignals_embeddedCaPem(JNIEnv* env, jobject, jstring hostname) {
#ifdef ADJOE_CA_HEADER
    if (!hostname) return nullptr;
    const char* host = env->GetStringUTFChars(hostname, nullptr);
    if (!host) return nullptr;
    const char* found = nullptr;
    for (unsigned int i = 0; i < kEmbeddedPolicyCount; ++i) {
        if (std::strcmp(host, kEmbeddedPolicies[i].host) == 0) { found = kEmbeddedPolicies[i].pem; break; }
    }
    env->ReleaseStringUTFChars(hostname, host);
    return found ? env->NewStringUTF(found) : nullptr;
#else
    (void)env; (void)hostname;
    return nullptr;
#endif
}

extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_checkEmbeddedTls(JNIEnv* env, jobject self, jstring host, jint port, jobjectArray pins, jstring ip) {
    jstring ca = Java_io_adjoe_protections_NativeSignals_embeddedCaPem(env, self, host);
    if (!ca) return 7;
    jint result = Java_io_adjoe_protections_NativeSignals_checkTls(env, self, host, port, ca, pins, ip);
    env->DeleteLocalRef(ca);
    return result;
}

extern "C" __attribute__((visibility("default"), noinline))
int32_t adjoe_tls_check_alias(const char* alias) {
#ifdef ADJOE_CA_HEADER
    if (!alias) return 4;
    for (unsigned int i = 0; i < kEmbeddedPolicyCount; ++i) {
        const auto& policy = kEmbeddedPolicies[i];
        if (std::strcmp(alias, policy.alias) == 0)
            return check(policy.host, 443, policy.pem,
                         std::vector<std::string>(policy.pins, policy.pins + policy.pin_count));
    }
    return 7;
#else
    (void)alias;
    return 6;
#endif
}

extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_startupNetworkErrorAction(JNIEnv*, jobject) {
#ifdef ADJOE_CA_HEADER
    return kStartupNetworkErrorAction;
#else
    return 0;
#endif
}

extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_initializeNativeSecurity(JNIEnv*, jobject) {
#ifdef ADJOE_CA_HEADER
    int result = 0;
    for (unsigned int i = 0; i < kEmbeddedPolicyCount; ++i) {
        int current = adjoe_tls_check_alias(kEmbeddedPolicies[i].alias);
        if (current != 0 && result == 0) result = current;
    }
    return result;
#else
    return 6;
#endif
}
