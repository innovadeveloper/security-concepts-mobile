#include <cstdint>
#include <cstring>
#include <link.h>
#include <jni.h>
#include "reference_variant.h"
#if defined(INTEGRITY_USE_RELEASE_REFERENCE)
#include "generated/release/f06_reference.h"
#else
#include "generated/f06_reference.h"
#endif

extern "C" int32_t integrity_compare_sha256(const uint8_t*, size_t,
                                               const uint8_t*, size_t);

namespace {
struct Search {
    const uint8_t* region = nullptr;
    int matches = 0;
};

struct PathSearch {
    char* output;
    size_t capacity;
    int matches = 0;
    bool copied = false;
};

int find_target_path(struct dl_phdr_info* info, size_t, void* opaque) {
    auto* search = static_cast<PathSearch*>(opaque);
    const char* path = info->dlpi_name;
    if (!path) return 0;
    const char* name = std::strrchr(path, '/');
    if (!name || std::strcmp(name + 1, kTargetModuleName) != 0) return 0;
    ++search->matches;
    const size_t length = std::strlen(path);
    if (length < search->capacity) {
        std::memcpy(search->output, path, length + 1);
        search->copied = true;
    }
    return 0;
}

int find_target(struct dl_phdr_info* info, size_t, void* opaque) {
    auto* search = static_cast<Search*>(opaque);
    const char* name = info->dlpi_name;
    if (!name) return 0;
    const char* basename = std::strrchr(name, '/');
    if (!basename || std::strcmp(basename + 1, kTargetModuleName) != 0) return 0;
    if (info->dlpi_addr > UINTPTR_MAX - kReferenceVaddr) return 0;
    const uintptr_t address = info->dlpi_addr + kReferenceVaddr;
    if (kReferenceSize > UINTPTR_MAX - address) return 0;
    for (size_t i = 0; i < info->dlpi_phnum; ++i) {
        const auto& segment = info->dlpi_phdr[i];
        if (segment.p_type != PT_LOAD || (segment.p_flags & (PF_R | PF_X)) != (PF_R | PF_X)) continue;
        if (segment.p_vaddr > UINTPTR_MAX - info->dlpi_addr) continue;
        const uintptr_t start = info->dlpi_addr + segment.p_vaddr;
        if (segment.p_memsz > UINTPTR_MAX - start) continue;
        if (address >= start && address + kReferenceSize <= start + segment.p_memsz) {
            search->region = reinterpret_cast<const uint8_t*>(address);
            ++search->matches;
        }
    }
    return 0;
}
}

extern "C" __attribute__((visibility("default")))
int32_t integrity_verify_target() {
#if !defined(INTEGRITY_REFERENCE_SUPPORTED)
    return 2;
#else
    Search search;
    dl_iterate_phdr(find_target, &search);
    if (search.matches != 1 || !search.region) return 2;
    return integrity_compare_sha256(search.region, kReferenceSize, kReferenceDigest, sizeof(kReferenceDigest));
#endif
}

extern "C" __attribute__((visibility("default")))
const char* integrity_reference_label() {
#if !defined(INTEGRITY_REFERENCE_SUPPORTED)
    return "Referencia no disponible para esta compilacion";
#else
    return kReferenceLabel;
#endif
}

// Artifact identity expected by this build. This does not verify the loaded ELF.
extern "C" __attribute__((visibility("default")))
const char* integrity_reference_elf_sha256() {
#if !defined(INTEGRITY_REFERENCE_SUPPORTED)
    return nullptr;
#else
    return kReferenceElfSha256;
#endif
}

// Loader-reported name only; the caller must independently validate its source.
extern "C" __attribute__((visibility("default")))
int32_t integrity_target_loader_path(char* output, size_t capacity) {
    if (!output || capacity == 0) return 2;
    output[0] = '\0';
    PathSearch search{output, capacity};
    dl_iterate_phdr(find_target_path, &search);
    if (search.matches != 1 || !search.copied) {
        output[0] = '\0';
        return 2;
    }
    return 0;
}

extern "C" JNIEXPORT jstring JNICALL
Java_dev_runtimeintegritylab_runtime_1integrity_1lab_MainActivity_loadedTargetPath(JNIEnv* env, jobject) {
    char path[4096];
    if (integrity_target_loader_path(path, sizeof(path)) != 0) return nullptr;
    return env->NewStringUTF(path);
}

extern "C" JNIEXPORT jstring JNICALL
Java_dev_runtimeintegritylab_runtime_1integrity_1lab_MainActivity_expectedTargetDigest(JNIEnv* env, jobject) {
    const char* digest = integrity_reference_elf_sha256();
    return digest ? env->NewStringUTF(digest) : nullptr;
}
