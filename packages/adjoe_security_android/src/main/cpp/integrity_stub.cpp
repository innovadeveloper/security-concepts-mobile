#include <cstdint>
#include <jni.h>

// Placeholder: does not verify integrity or contain a reference.
extern "C" int32_t integrity_stub_version() { return 1; }

extern "C" JNIEXPORT jintArray JNICALL
Java_io_adjoe_protections_NativeSignals_integrityChecksNative(JNIEnv* env, jobject) {
    const jint checks[] = {0, 2, 2, 2, 1}; // No build reference was configured.
    jintArray output = env->NewIntArray(5);
    if (!output) return nullptr;
    env->SetIntArrayRegion(output, 0, 5, checks);
    return output;
}
