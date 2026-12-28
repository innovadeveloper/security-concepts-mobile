#pragma once
#include "update_policy.h"
#include <string>

// Private application directory supplied by Android; no caller-controlled filename.
// Returns 0 success, 1 missing, 2 invalid signature/policy, 3 filesystem failure, 4 rollback/conflict.
int adjoe_load_signed_policy(const std::string& directory, const char* key, uint64_t now,
                             const std::vector<AdjoePolicyDomain>& allowed, AdjoeUpdatePolicy& out);
int adjoe_store_signed_policy(const std::string& directory, const std::string& envelope,
                              const char* key, uint64_t now,
                              const std::vector<AdjoePolicyDomain>& allowed);
