#pragma once
#include <cstdint>
#include <string>
#include <vector>

struct AdjoePolicyDomain {
    std::string alias, host;
    std::vector<std::string> ca_pem, pins;
};
struct AdjoeUpdatePolicy {
    uint64_t version = 0, not_before = 0, not_after = 0;
    std::vector<AdjoePolicyDomain> domains;
};
// allowed contains the build-authorized alias/host pairs. Does not authenticate bytes.
bool adjoe_validate_update_policy(const std::string& json, uint64_t now,
                                  const std::vector<AdjoePolicyDomain>& allowed,
                                  AdjoeUpdatePolicy& out, bool require_current = true);
