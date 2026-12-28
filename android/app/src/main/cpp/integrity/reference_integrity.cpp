#include <cstdint>
#include <cstring>
#include <dlfcn.h>
#include <link.h>
#include <sys/uio.h>
#include <unistd.h>
#include "reference_variant.h"
#if defined(INTEGRITY_USE_RELEASE_REFERENCE)
#include "generated/release/f08_reference.h"
#else
#include "generated/f08_reference.h"
#endif

namespace {
constexpr size_t kCount = sizeof(kReferenceSlots) / sizeof(kReferenceSlots[0]);
struct Search {
    const void* slots[kCount] = {};
    int modules = 0;
    bool invalid = false;
};

int find_slots(struct dl_phdr_info* info, size_t, void* context) {
    auto* result = static_cast<Search*>(context);
    if (!info->dlpi_name) return 0;
    const char* name = std::strrchr(info->dlpi_name, '/');
    if (!name || std::strcmp(name + 1, kTargetModuleName) != 0) return 0;
    if (++result->modules != 1) { result->invalid = true; return 0; }
    for (size_t i = 0; i < kCount; ++i) {
        const auto offset = kReferenceSlots[i].vaddr;
        if (offset > UINTPTR_MAX - info->dlpi_addr) { result->invalid = true; continue; }
        const uintptr_t address = info->dlpi_addr + offset;
        if (sizeof(uintptr_t) > UINTPTR_MAX - address) { result->invalid = true; continue; }
        int matches = 0;
        for (size_t j = 0; j < info->dlpi_phnum; ++j) {
            const auto& seg = info->dlpi_phdr[j];
            if (seg.p_type != PT_LOAD || !(seg.p_flags & PF_R) ||
                seg.p_vaddr > UINTPTR_MAX - info->dlpi_addr) continue;
            const uintptr_t start = info->dlpi_addr + seg.p_vaddr;
            if (seg.p_memsz > UINTPTR_MAX - start) continue;
            if (address >= start && address + sizeof(uintptr_t) <= start + seg.p_memsz) ++matches;
        }
        if (matches != 1) result->invalid = true;
        else result->slots[i] = reinterpret_cast<const void*>(address);
    }
    return 0;
}

bool is_libc_address(const void* address) {
    Dl_info info{};
    if (!address || !dladdr(address, &info) || !info.dli_fname) return false;
    const char* name = std::strrchr(info.dli_fname, '/');
    return name && std::strcmp(name + 1, kReferenceProvider) == 0;
}
}

extern "C" __attribute__((visibility("default")))
int32_t integrity_verify_references() {
#if !defined(INTEGRITY_REFERENCE_SUPPORTED)
    return 2;
#else
    Search search;
    dl_iterate_phdr(find_slots, &search);
    if (search.invalid || search.modules != 1) return 2;
    void* provider = dlopen(kReferenceProvider, RTLD_NOW);
    if (!provider) return 2;
    int32_t result = 0;
    for (size_t i = 0; i < kCount; ++i) {
        if (!search.slots[i]) { result = 2; break; }
        dlerror();
        void* expected = dlsym(provider, kReferenceSlots[i].name);
        if (dlerror() || !is_libc_address(expected)) { result = 2; break; }
        uintptr_t observed = 0;
        struct iovec local = {&observed, sizeof(observed)};
        struct iovec remote = {const_cast<void*>(search.slots[i]), sizeof(observed)};
        const ssize_t copied = process_vm_readv(getpid(), &local, 1, &remote, 1, 0);
        if (copied != static_cast<ssize_t>(sizeof(observed))) { result = 2; break; }
        if (observed != reinterpret_cast<uintptr_t>(expected)) result = 1;
    }
    dlclose(provider);
    return result;
#endif
}
