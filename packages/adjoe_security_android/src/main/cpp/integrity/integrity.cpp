#include <jni.h>
#include <cstdint>
#include <climits>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <sys/stat.h>

namespace {
JavaVM* java_vm = nullptr;
constexpr int32_t kMatch = 0;
constexpr int32_t kMismatch = 1;
constexpr int32_t kError = 2;
constexpr size_t kDigestSize = 32;

bool sha256(JNIEnv* env, const uint8_t* data, size_t length, uint8_t* output) {
    if (env->PushLocalFrame(8) < 0) {
        if (env->ExceptionCheck()) env->ExceptionClear();
        return false;
    }
    bool ok = false;
    do {
        jclass cls = env->FindClass("java/security/MessageDigest");
        if (!cls || env->ExceptionCheck()) break;
        jmethodID get = env->GetStaticMethodID(cls, "getInstance", "(Ljava/lang/String;)Ljava/security/MessageDigest;");
        if (!get || env->ExceptionCheck()) break;
        jmethodID digest = env->GetMethodID(cls, "digest", "([B)[B");
        if (!digest || env->ExceptionCheck()) break;
        jstring algorithm = env->NewStringUTF("SHA-256");
        if (!algorithm || env->ExceptionCheck()) break;
        jobject instance = env->CallStaticObjectMethod(cls, get, algorithm);
        if (!instance || env->ExceptionCheck()) break;
        jbyteArray input = env->NewByteArray(static_cast<jsize>(length));
        if (!input || env->ExceptionCheck()) break;
        if (length) env->SetByteArrayRegion(input, 0, static_cast<jsize>(length), reinterpret_cast<const jbyte*>(data));
        if (env->ExceptionCheck()) break;
        auto result = static_cast<jbyteArray>(env->CallObjectMethod(instance, digest, input));
        if (!result || env->ExceptionCheck() || env->GetArrayLength(result) != kDigestSize) break;
        env->GetByteArrayRegion(result, 0, kDigestSize, reinterpret_cast<jbyte*>(output));
        ok = !env->ExceptionCheck();
    } while (false);
    if (env->ExceptionCheck()) env->ExceptionClear();
    env->PopLocalFrame(nullptr);
    return ok;
}
}

extern "C" JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM* vm, void*) {
    java_vm = vm;
    return JNI_VERSION_1_6;
}

// Callers must supply readable memory for all non-null pointers.
extern "C" __attribute__((visibility("default")))
int32_t integrity_compare_sha256(const uint8_t* data, size_t length,
                                 const uint8_t* expected, size_t expected_length) {
    if (!java_vm || (!data && length != 0) || !expected ||
        expected_length != kDigestSize || length > INT_MAX) return kError;
    JNIEnv* env = nullptr;
    bool attached = false;
    const jint state = java_vm->GetEnv(reinterpret_cast<void**>(&env), JNI_VERSION_1_6);
    if (state == JNI_EDETACHED) {
        if (java_vm->AttachCurrentThread(&env, nullptr) != JNI_OK) return kError;
        attached = true;
    } else if (state != JNI_OK) return kError;
    uint8_t actual[kDigestSize];
    const bool ok = sha256(env, data, length, actual);
    if (attached) java_vm->DetachCurrentThread();
    if (!ok) return kError;
    return std::memcmp(actual, expected, kDigestSize) == 0 ? kMatch : kMismatch;
}

// A bounded file adapter for controlled lab inputs. It does not inspect memory maps.
extern "C" __attribute__((visibility("default")))
int32_t integrity_compare_file_sha256(const char* path, const uint8_t* expected,
                                      size_t expected_length) {
    if (!path || !expected || expected_length != kDigestSize) return kError;
    FILE* file = std::fopen(path, "rb");
    if (!file) return kError;
    struct stat info {};
    if (fstat(fileno(file), &info) != 0 || !S_ISREG(info.st_mode)) {
        std::fclose(file);
        return kError;
    }
    constexpr long kMaxFileSize = 16 * 1024 * 1024;
    int32_t result = kError;
    if (std::fseek(file, 0, SEEK_END) == 0) {
        const long length = std::ftell(file);
        if (length >= 0 && length <= kMaxFileSize && std::fseek(file, 0, SEEK_SET) == 0) {
            auto* buffer = static_cast<uint8_t*>(std::malloc(length ? length : 1));
            if (buffer) {
                const size_t read = std::fread(buffer, 1, static_cast<size_t>(length), file);
                if (read == static_cast<size_t>(length) && !std::ferror(file)) {
                    result = integrity_compare_sha256(buffer, static_cast<size_t>(length), expected, expected_length);
                }
                std::free(buffer);
            }
        }
    }
    if (std::fclose(file) != 0) return kError;
    return result;
}

extern "C" int32_t integrity_verify_target();
extern "C" int32_t integrity_verify_segments();
extern "C" int32_t integrity_verify_references();
extern "C" int32_t integrity_verify_references_detail();

extern "C" JNIEXPORT jintArray JNICALL
Java_io_adjoe_protections_NativeSignals_integrityChecksNative(JNIEnv* env, jobject) {
    const jint checks[] = {1, integrity_verify_target(), integrity_verify_segments(),
                           integrity_verify_references(), integrity_verify_references_detail()};
    jintArray output = env->NewIntArray(5);
    if (!output) return nullptr;
    env->SetIntArrayRegion(output, 0, 5, checks);
    if (env->ExceptionCheck()) {
        env->ExceptionClear();
        return nullptr;
    }
    return output;
}
