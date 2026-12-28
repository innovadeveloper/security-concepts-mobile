#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cerrno>
#include <climits>
#include <cstdlib>
#include <jni.h>

// Return 0 for no tracer, 1 for a tracer, 2 for read/format failure,
// and 3 for permission denied. The PID itself is not exported.
extern "C" __attribute__((visibility("default"), noinline))
int32_t security_check_tracer_pid() {
    FILE* file = std::fopen("/proc/self/status", "re");
    if (!file) return (errno == EACCES || errno == EPERM) ? 3 : 2;
    char line[512];
    int result = 2;
    int matches = 0;
    bool invalid = false;
    while (std::fgets(line, sizeof(line), file)) {
        if (!std::strchr(line, '\n') && !std::feof(file)) { invalid = true; break; }
        if (std::strncmp(line, "TracerPid:", 10) != 0) continue;
        ++matches;
        const char* p = line + 10;
        while (*p == ' ' || *p == '\t') ++p;
        if (*p < '0' || *p > '9') { invalid = true; break; }
        errno = 0;
        char* end = nullptr;
        long pid = std::strtol(p, &end, 10);
        if (errno || pid < 0 || pid > INT_MAX) { invalid = true; break; }
        while (*end == ' ' || *end == '\t' || *end == '\r' || *end == '\n') ++end;
        if (*end) { invalid = true; break; }
        result = pid == 0 ? 0 : 1;
    }
    if (std::ferror(file)) invalid = true;
    std::fclose(file);
    return !invalid && matches == 1 ? result : 2;
}

extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_readTracerPid(JNIEnv*, jobject) {
    return security_check_tracer_pid();
}

#if !defined(ADJOE_TLS_ENABLED)
extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_checkTls(JNIEnv*, jobject, jstring, jint, jstring, jobjectArray, jstring) {
    return 6; // TLS dependency not included in this build.
}
extern "C" JNIEXPORT jstring JNICALL
Java_io_adjoe_protections_NativeSignals_embeddedCaPem(JNIEnv*, jobject, jstring) { return nullptr; }
extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_checkEmbeddedTls(JNIEnv*, jobject, jstring, jint, jobjectArray, jstring) { return 6; }
extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_initializeNativeSecurity(JNIEnv*, jobject) { return 6; }
extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_downloadVerifiedUpdate(JNIEnv*, jobject) { return 6; }
extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_storeDownloadedUpdate(JNIEnv*, jobject, jstring) { return 6; }
extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_loadStoredUpdate(JNIEnv*, jobject, jstring) { return 6; }
extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_verifyStoredAlias(JNIEnv*, jobject, jstring, jstring) { return 6; }
extern "C" JNIEXPORT jint JNICALL
Java_io_adjoe_protections_NativeSignals_startupNetworkErrorAction(JNIEnv*, jobject) { return 0; }
#endif

extern "C" int32_t security_stub_version() { return 1; }
