#include "update_store.h"
#include <sys/stat.h>
#include <sys/file.h>
#include <fcntl.h>
#include <unistd.h>
#include <cerrno>
#include <vector>

extern "C" int adjoe_verify_update_envelope(const char*, size_t, const char*, unsigned char*, size_t, size_t*);
namespace {
struct Fd { int value; explicit Fd(int v) : value(v) {} ~Fd() { if (value >= 0) close(value); } };
bool validate(const std::string& envelope, const char* key, uint64_t now,
              const std::vector<AdjoePolicyDomain>& allowed, AdjoeUpdatePolicy& out, bool require_current = true) {
    std::vector<unsigned char> payload(131072); size_t length = 0;
    if (!key || !adjoe_verify_update_envelope(envelope.data(), envelope.size(), key,
            payload.data(), payload.size(), &length)) return false;
    return adjoe_validate_update_policy(std::string(reinterpret_cast<const char*>(payload.data()), length), now, allowed, out, require_current);
}
int read_envelope(int dir, std::string& envelope) {
    Fd input(openat(dir, "signed-policy.json", O_RDONLY | O_CLOEXEC | O_NOFOLLOW));
    if (input.value < 0) return errno == ENOENT ? 1 : 3;
    struct stat st{};
    if (fstat(input.value, &st) != 0 || !S_ISREG(st.st_mode) || st.st_size <= 0 || st.st_size > 180000) return 3;
    std::string bytes(static_cast<size_t>(st.st_size), '\0'); size_t pos = 0;
    while (pos < bytes.size()) {
        ssize_t n = read(input.value, &bytes[pos], bytes.size() - pos);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return 3;
        pos += static_cast<size_t>(n);
    }
    char extra;
    if (read(input.value, &extra, 1) != 0) return 3;
    envelope = std::move(bytes);
    return 0;
}
}

int adjoe_load_signed_policy(const std::string& directory, const char* key, uint64_t now,
                             const std::vector<AdjoePolicyDomain>& allowed, AdjoeUpdatePolicy& out) {
    out = {};
    Fd dir(open(directory.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW));
    if (dir.value < 0) return 3;
    std::string envelope;
    int status = read_envelope(dir.value, envelope);
    if (status != 0) return status;
    return validate(envelope, key, now, allowed, out) ? 0 : 2;
}

int adjoe_store_signed_policy(const std::string& directory, const std::string& envelope,
                              const char* key, uint64_t now, const std::vector<AdjoePolicyDomain>& allowed) {
    AdjoeUpdatePolicy policy;
    if (envelope.empty() || envelope.size() > 180000 || !validate(envelope, key, now, allowed, policy)) return 2;
    Fd dir(open(directory.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW));
    if (dir.value < 0) return 3;
    Fd lock(openat(dir.value, ".policy.lock", O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600));
    struct stat lock_stat{};
    if (lock.value < 0 || fstat(lock.value, &lock_stat) != 0 || !S_ISREG(lock_stat.st_mode) || flock(lock.value, LOCK_EX) != 0) return 3;
    std::string old_envelope;
    const int previous = read_envelope(dir.value, old_envelope);
    if (previous == 0) {
        AdjoeUpdatePolicy old_policy;
        if (!validate(old_envelope, key, now, allowed, old_policy, false)) return 2;
        if (policy.version < old_policy.version || (policy.version == old_policy.version && envelope != old_envelope)) return 4;
        if (policy.version == old_policy.version) return 0;
    } else if (previous != 1) return previous;
    // Unique temp name avoids sharing a partially written file with another caller.
    std::string name;
    int fd = -1;
    for (unsigned int i = 0; i < 128 && fd < 0; ++i) {
        name = ".policy-" + std::to_string(getpid()) + "-" + std::to_string(i);
        fd = openat(dir.value, name.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600);
        if (fd < 0 && errno != EEXIST) return 3;
    }
    if (fd < 0) return 3;
    Fd output(fd); size_t pos = 0; bool ok = true;
    while (pos < envelope.size()) {
        ssize_t n = write(output.value, envelope.data() + pos, envelope.size() - pos);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) { ok = false; break; }
        pos += static_cast<size_t>(n);
    }
    if (ok) ok = fsync(output.value) == 0;
    if (ok) ok = renameat(dir.value, name.c_str(), dir.value, "signed-policy.json") == 0;
    if (!ok) { unlinkat(dir.value, name.c_str(), 0); return 3; }
    // A failure here can occur after rename: callers must reload to know the state.
    return fsync(dir.value) == 0 ? 0 : 3;
}
