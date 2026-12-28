// Generated from packaged debug arm64 ELF; do not edit.
#pragma once
constexpr char kTargetModuleName[] = "libtarget.so";
constexpr char kReferenceProvider[] = "libc.so";
struct ReferenceSlot { const char* name; unsigned long vaddr; };
constexpr ReferenceSlot kReferenceSlots[] = {
    {"__cxa_atexit", 0x49b8UL},
    {"__cxa_finalize", 0x49b0UL},
    {"__register_atfork", 0x49c0UL},
};
constexpr char kReferenceElfSha256[] = "ede778dd158a0fd49ad8590998864a4d96b30bc18f680a8bfbb9633f34073755";
