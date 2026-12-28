#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <link.h>
#include <sys/uio.h>
#include <unistd.h>
#include "reference_variant.h"
#if defined(INTEGRITY_USE_RELEASE_REFERENCE)
#include "generated/release/f07_reference.h"
#else
#include "generated/f07_reference.h"
#endif

extern "C" int32_t integrity_compare_sha256(const uint8_t*, size_t,
                                             const uint8_t*, size_t);
namespace {
constexpr size_t kCount = sizeof(kSegmentReferences) / sizeof(kSegmentReferences[0]);
struct Search {
    const uint8_t* regions[kCount] = {};
    bool seen[kCount] = {};
    int modules = 0;
    bool invalid = false;
};

int32_t copy_and_compare(const uint8_t* source, size_t length, const uint8_t* digest) {
    const uintptr_t start = reinterpret_cast<uintptr_t>(source);
    if (!source || !digest || !length || length > 16 * 1024 * 1024 ||
        length > UINTPTR_MAX - start) return 2;
    auto* copy = static_cast<uint8_t*>(std::malloc(length));
    if (!copy) return 2;
    struct iovec local = {copy, length};
    struct iovec remote = {const_cast<uint8_t*>(source), length};
    const ssize_t copied = process_vm_readv(getpid(), &local, 1, &remote, 1, 0);
    if (copied < 0 || static_cast<size_t>(copied) != length) {
        std::free(copy);
        return 2;
    }
    const auto status = integrity_compare_sha256(copy, length, digest, 32);
    std::free(copy);
    return (status == 0 || status == 1) ? status : 2;
}

int find_segments(struct dl_phdr_info* info, size_t, void* opaque) {
    auto* result = static_cast<Search*>(opaque);
    if (!info->dlpi_name) return 0;
    const char* name = std::strrchr(info->dlpi_name, '/');
    if (!name || std::strcmp(name + 1, kTargetModuleName) != 0) return 0;
    if (++result->modules != 1) { result->invalid = true; return 0; }
    for (size_t i = 0; i < info->dlpi_phnum; ++i) {
        const auto& segment = info->dlpi_phdr[i];
        if (segment.p_type != PT_LOAD || !(segment.p_flags & PF_X)) continue;
        size_t index = 0;
        while (index < kCount && kSegmentReferences[index].vaddr != segment.p_vaddr) ++index;
        if (index == kCount) { result->invalid = true; continue; }
        const auto& reference = kSegmentReferences[index];
        if (result->seen[index] || (segment.p_flags & (PF_R | PF_W | PF_X)) != (PF_R | PF_X) ||
            segment.p_offset != reference.offset || segment.p_filesz != reference.size ||
            segment.p_memsz != reference.size || !reference.size ||
            reference.size > 16 * 1024 * 1024 ||
            segment.p_vaddr > UINTPTR_MAX - info->dlpi_addr) {
            result->invalid = true;
            continue;
        }
        const uintptr_t start = info->dlpi_addr + segment.p_vaddr;
        if (reference.size > UINTPTR_MAX - start) { result->invalid = true; continue; }
        result->regions[index] = reinterpret_cast<const uint8_t*>(start);
        result->seen[index] = true;
    }
    return 0;
}
}

extern "C" __attribute__((visibility("default")))
int32_t integrity_verify_segments() {
#if !defined(INTEGRITY_REFERENCE_SUPPORTED)
    return 2;
#else
    Search search;
    dl_iterate_phdr(find_segments, &search);
    if (search.modules != 1 || search.invalid) return 2;
    bool mismatch = false;
    for (size_t i = 0; i < kCount; ++i) {
        if (!search.seen[i] || !search.regions[i]) return 2;
        const auto status = copy_and_compare(search.regions[i], kSegmentReferences[i].size,
                                             kSegmentReferences[i].digest);
        if (status == 1) mismatch = true;
        else if (status != 0) return 2;
    }
    return mismatch ? 1 : 0;
#endif
}

#if defined(__aarch64__) && !defined(NDEBUG)
// Test the range guard and kernel-mediated failure without dereferencing bad memory.
extern "C" __attribute__((visibility("default")))
int32_t integrity_test_invalid_segment_reads() {
    const uint8_t digest[32] = {};
    if (copy_and_compare(reinterpret_cast<const uint8_t*>(1), 1, digest) != 2) return 1;
    if (copy_and_compare(reinterpret_cast<const uint8_t*>(UINTPTR_MAX - 1), 4, digest) != 2) return 1;
    return 0;
}
#endif
