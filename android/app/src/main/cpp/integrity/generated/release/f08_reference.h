// Generated from packaged release arm64 ELF; do not edit.
#pragma once
constexpr char kTargetModuleName[] = "libtarget.so";
constexpr char kReferenceProvider[] = "libc.so";
struct ReferenceSlot { const char* name; unsigned long vaddr; };
constexpr ReferenceSlot kReferenceSlots[] = {
    {"__cxa_atexit", 0x4858UL},
    {"__cxa_finalize", 0x4850UL},
    {"__register_atfork", 0x4860UL},
};
constexpr char kReferenceElfSha256[] = "dd1e21e49770b0dbf2d1c84ef45ea12cbfc2f019d9e4c33910389c39513588c6";
