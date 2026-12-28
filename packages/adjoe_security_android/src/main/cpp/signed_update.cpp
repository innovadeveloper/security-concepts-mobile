#include <openssl/evp.h>
#include <openssl/pem.h>
#include <memory>
#include <cstddef>
#include <algorithm>
#include <string>
#include <vector>

// Verifies the exact received payload bytes; parsing and activation happen separately.
// The caller must provide the trusted key compiled into the application.
extern "C" __attribute__((visibility("hidden")))
int adjoe_verify_update_signature(const unsigned char* payload, size_t length,
                                  const unsigned char* signature, size_t signature_length,
                                  const char* public_key_pem) {
    if (!payload || length == 0 || length > 131072 || !signature || signature_length != 64 || !public_key_pem) return 0;
    using Bio = std::unique_ptr<BIO, decltype(&BIO_free)>;
    using Key = std::unique_ptr<EVP_PKEY, decltype(&EVP_PKEY_free)>;
    using Md = std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)>;
    Bio input(BIO_new_mem_buf(public_key_pem, -1), BIO_free);
    if (!input) return 0;
    Key key(PEM_read_bio_PUBKEY(input.get(), nullptr, nullptr, nullptr), EVP_PKEY_free);
    if (!key || EVP_PKEY_id(key.get()) != EVP_PKEY_ED25519) return 0;
    Md ctx(EVP_MD_CTX_new(), EVP_MD_CTX_free);
    if (!ctx || EVP_DigestVerifyInit(ctx.get(), nullptr, nullptr, nullptr, key.get()) != 1) return 0;
    return EVP_DigestVerify(ctx.get(), signature, signature_length, payload, length) == 1 ? 1 : 0;
}

// Accepts the exact compact envelope emitted by sign_lab_update.py. This strict
// framing avoids duplicate keys and ambiguous JSON interpretations.
extern "C" __attribute__((visibility("hidden")))
int adjoe_verify_update_envelope(const char* input, size_t length, const char* public_key_pem,
                                 unsigned char* output, size_t capacity, size_t* output_length) {
    if (!input || !public_key_pem || !output_length || length == 0 || length > 180000) return 0;
    *output_length = 0;
    std::string text(input, length);
    if (!text.empty() && text.back() == '\n') text.pop_back();
    const std::string prefix = "{\"schemaVersion\":1,\"payloadBase64\":\"";
    const std::string separator = "\",\"signatureBase64\":\"";
    if (text.compare(0, prefix.size(), prefix) != 0 || text.size() < prefix.size() + separator.size() + 2 ||
        text.compare(text.size() - 2, 2, "\"}") != 0) return 0;
    const size_t split = text.find(separator, prefix.size());
    if (split == std::string::npos) return 0;
    const std::string encoded = text.substr(prefix.size(), split - prefix.size());
    const std::string sig_encoded = text.substr(split + separator.size(), text.size() - (split + separator.size()) - 2);
    auto decode = [](const std::string& source, std::vector<unsigned char>& result) {
        if (source.empty() || source.size() % 4 != 0 || source.size() > 174764) return false;
        for (size_t i = 0; i < source.size(); ++i) {
            const char c = source[i];
            if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '+' || c == '/' || (c == '=' && i >= source.size() - 2))) return false;
        }
        result.resize(source.size() / 4 * 3);
        int n = EVP_DecodeBlock(result.data(), reinterpret_cast<const unsigned char*>(source.data()), static_cast<int>(source.size()));
        if (n < 0) return false;
        if (source.back() == '=') --n;
        if (source[source.size() - 2] == '=') --n;
        if (n < 0) return false;
        result.resize(static_cast<size_t>(n));
        std::string canonical(((result.size() + 2) / 3) * 4, '\0');
        const int count = EVP_EncodeBlock(reinterpret_cast<unsigned char*>(canonical.data()), result.data(), static_cast<int>(result.size()));
        return count >= 0 && canonical == source;
    };
    std::vector<unsigned char> payload, signature;
    if (!decode(encoded, payload) || !decode(sig_encoded, signature) || payload.size() > 131072 || signature.size() != 64 ||
        !adjoe_verify_update_signature(payload.data(), payload.size(), signature.data(), signature.size(), public_key_pem)) return 0;
    *output_length = payload.size();
    if (!output || capacity < payload.size()) return 0;
    std::copy(payload.begin(), payload.end(), output);
    return 1;
}
