#include "update_policy.h"
#include "third_party/nlohmann/json.hpp"
#include <openssl/evp.h>
#include <openssl/pem.h>
#include <openssl/x509v3.h>
#include <algorithm>
#include <memory>
#include <set>

using json = nlohmann::json;
namespace {
bool bounded_nesting(const std::string& input) {
    unsigned int depth = 0; bool quoted = false, escaped = false;
    for (char c : input) {
        if (quoted) {
            if (escaped) escaped = false;
            else if (c == '\\') escaped = true;
            else if (c == '"') quoted = false;
        } else if (c == '"') quoted = true;
        else if (c == '{' || c == '[') { if (++depth > 16) return false; }
        else if (c == '}' || c == ']') { if (!depth) return false; --depth; }
    }
    return depth == 0 && !quoted;
}
bool fields(const json& item, const std::set<std::string>& names) {
    if (!item.is_object() || item.size() != names.size()) return false;
    for (auto it = item.begin(); it != item.end(); ++it) if (!names.count(it.key())) return false;
    return true;
}
bool integer(const json& value, uint64_t& out) {
    if (!value.is_number_unsigned() && !value.is_number_integer()) return false;
    if (value.is_number_integer() && !value.is_number_unsigned() && value.get<int64_t>() < 0) return false;
    out = value.get<uint64_t>();
    return out <= 9007199254740991ULL;
}
bool valid_pin(const std::string& pin) {
    if (pin.size() != 51 || pin.compare(0, 7, "sha256/") != 0) return false;
    const auto b64 = pin.substr(7);
    unsigned char decoded[36], canonical[45] = {};
    if (EVP_DecodeBlock(decoded, reinterpret_cast<const unsigned char*>(b64.data()), 44) != 33 || b64.back() != '=') return false;
    if (EVP_EncodeBlock(canonical, decoded, 32) != 44) return false;
    return b64 == reinterpret_cast<const char*>(canonical);
}
bool valid_ca(const std::string& pem, std::string& fingerprint) {
    if (pem.empty() || pem.size() > 65536) return false;
    using Bio = std::unique_ptr<BIO, decltype(&BIO_free)>;
    using Cert = std::unique_ptr<X509, decltype(&X509_free)>;
    Bio bio(BIO_new_mem_buf(pem.data(), static_cast<int>(pem.size())), BIO_free);
    if (!bio) return false;
    Cert cert(PEM_read_bio_X509(bio.get(), nullptr, nullptr, nullptr), X509_free);
    if (!cert || X509_check_ca(cert.get()) <= 0) return false;
    unsigned char digest[EVP_MAX_MD_SIZE]; unsigned int length = 0;
    if (X509_digest(cert.get(), EVP_sha256(), digest, &length) != 1 || length != 32) return false;
    fingerprint.assign(reinterpret_cast<const char*>(digest), length);
    char remaining[256]; int n;
    while ((n = BIO_read(bio.get(), remaining, sizeof(remaining))) > 0)
        for (int i = 0; i < n; ++i) if (remaining[i] != ' ' && remaining[i] != '\n' && remaining[i] != '\r' && remaining[i] != '\t') return false;
    return true;
}
}

bool adjoe_validate_update_policy(const std::string& input, uint64_t now,
                                  const std::vector<AdjoePolicyDomain>& allowed, AdjoeUpdatePolicy& out, bool require_current) {
    out = {};
    if (input.empty() || input.size() > 131072 || !bounded_nesting(input) || allowed.empty() || allowed.size() > 32) return false;
    bool duplicate = false;
    std::vector<std::set<std::string>> object_keys;
    auto callback = [&](int depth, json::parse_event_t event, json& value) {
        if (depth > 16) duplicate = true;
        if (event == json::parse_event_t::object_start) object_keys.emplace_back();
        else if (event == json::parse_event_t::key) {
            if (object_keys.empty() || !object_keys.back().insert(value.get<std::string>()).second) duplicate = true;
        } else if (event == json::parse_event_t::object_end) {
            if (object_keys.empty()) duplicate = true; else object_keys.pop_back();
        }
        return true;
    };
    json data = json::parse(input, callback, false);
    if (data.is_discarded() || duplicate || !object_keys.empty() ||
        !fields(data, {"schemaVersion", "version", "notBefore", "notAfter", "domains"})) return false;
    uint64_t schema = 0, version = 0, before = 0, after = 0;
    if (!integer(data["schemaVersion"], schema) || schema != 1 || !integer(data["version"], version) || version == 0 ||
        !integer(data["notBefore"], before) || !integer(data["notAfter"], after) || before == 0 || before >= after ||
        (require_current && (now < before || now >= after))) return false;
    const auto& domains = data["domains"];
    if (!domains.is_array() || domains.size() != allowed.size()) return false;
    AdjoeUpdatePolicy candidate; candidate.version = version; candidate.not_before = before; candidate.not_after = after;
    std::set<std::string> aliases, hosts;
    for (const auto& d : domains) {
        if (!fields(d, {"alias", "host", "caCertificatesPem", "pins"}) || !d["alias"].is_string() || !d["host"].is_string()) return false;
        AdjoePolicyDomain item; item.alias = d["alias"].get<std::string>(); item.host = d["host"].get<std::string>();
        if (!aliases.insert(item.alias).second || !hosts.insert(item.host).second ||
            std::none_of(allowed.begin(), allowed.end(), [&](const auto& p) { return p.alias == item.alias && p.host == item.host; })) return false;
        const auto& cas = d["caCertificatesPem"]; const auto& pins = d["pins"];
        if (!cas.is_array() || cas.empty() || cas.size() > 8 || !pins.is_array() || pins.size() < 2 || pins.size() > 8) return false;
        std::set<std::string> unique_ca, unique_pins;
        for (const auto& ca : cas) {
            if (!ca.is_string()) return false;
            auto value = ca.get<std::string>();
            std::string fingerprint;
            if (!valid_ca(value, fingerprint) || !unique_ca.insert(fingerprint).second) return false;
            item.ca_pem.push_back(std::move(value));
        }
        for (const auto& pin : pins) {
            if (!pin.is_string()) return false;
            auto value = pin.get<std::string>();
            if (!valid_pin(value) || !unique_pins.insert(value).second) return false;
            item.pins.push_back(std::move(value));
        }
        candidate.domains.push_back(std::move(item));
    }
    out = std::move(candidate);
    return true;
}
