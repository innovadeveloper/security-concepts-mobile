#pragma once

// Only explicitly selected ARM64 debug and release builds have references.
// Other build configurations fail closed instead of guessing a reference.
#if defined(__aarch64__) && defined(INTEGRITY_REFERENCE_DEBUG) && !defined(NDEBUG) && !defined(INTEGRITY_REFERENCE_RELEASE)
#define INTEGRITY_REFERENCE_SUPPORTED 1
#elif (defined(__aarch64__) || defined(__arm__)) && defined(INTEGRITY_REFERENCE_RELEASE) && defined(NDEBUG) && !defined(INTEGRITY_REFERENCE_DEBUG)
#define INTEGRITY_REFERENCE_SUPPORTED 1
#define INTEGRITY_USE_RELEASE_REFERENCE 1
#endif
