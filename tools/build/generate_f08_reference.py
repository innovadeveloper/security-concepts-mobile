#!/usr/bin/env python3
"""Extract the lab target's AArch64 PLT relocation slots from its debug APK."""
import argparse
import hashlib
import pathlib
import struct
import zipfile

from generate_f06_reference import generate as validate_f06

EXPECTED = {'__cxa_finalize', '__cxa_atexit', '__register_atfork'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('apk', type=pathlib.Path)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--variant', choices=('debug', 'release'), default='debug')
    args = parser.parse_args()
    validate_f06(args.apk)
    with zipfile.ZipFile(args.apk) as archive:
        elf = archive.read('lib/arm64-v8a/libtarget.so')
    phoff, shoff = struct.unpack_from('<QQ', elf, 32)
    phentsize, phnum, shentsize, shnum = struct.unpack_from('<HHHH', elf, 54)
    sections = [struct.unpack_from('<IIQQQQIIQQ', elf, shoff + i * shentsize)
                for i in range(shnum)]
    loads = [struct.unpack_from('<IIQQQQQQ', elf, phoff + i * phentsize)
             for i in range(phnum)]
    found = []
    for section in sections:
        if section[1] != 4:
            continue
        if section[9] != 24 or section[5] % 24 or section[6] >= len(sections):
            raise ValueError('Unsupported relocation section')
        symbols = sections[section[6]]
        if symbols[1] != 11 or symbols[9] != 24 or symbols[6] >= len(sections):
            raise ValueError('Unsupported dynamic symbol table')
        string_section = sections[symbols[6]]
        strings = elf[string_section[4]:string_section[4] + string_section[5]]
        for pos in range(section[4], section[4] + section[5], 24):
            address, info, addend = struct.unpack_from('<QQq', elf, pos)
            if info & 0xffffffff != 1026:
                continue
            index = info >> 32
            if (index + 1) * 24 > symbols[5]:
                raise ValueError('Invalid relocation symbol')
            name_offset = struct.unpack_from('<I', elf, symbols[4] + index * 24)[0]
            end = strings.find(b'\0', name_offset)
            if end < 0:
                raise ValueError('Invalid symbol name')
            name = strings[name_offset:end].decode('ascii')
            if name not in EXPECTED or addend != 0 or address % 8:
                raise ValueError(f'Unexpected PLT relocation: {name}')
            if not any(p[0] == 1 and p[1] & 4 and p[3] <= address and
                       address + 8 <= p[3] + p[6] for p in loads):
                raise ValueError('Reference slot is outside a readable PT_LOAD')
            found.append((name, address))
    if {name for name, _ in found} != EXPECTED or len(found) != len(EXPECTED):
        raise ValueError('Expected exactly the three known PLT references')
    found.sort()
    artifact = hashlib.sha256(elf).hexdigest()
    entries = '\n'.join(f'    {{"{name}", 0x{addr:x}UL}},' for name, addr in found)
    args.output.write_text(
        f'// Generated from packaged {args.variant} arm64 ELF; do not edit.\n#pragma once\n'
        'struct ReferenceSlot { const char* name; unsigned long vaddr; };\n'
        'constexpr ReferenceSlot kReferenceSlots[] = {\n' + entries + '\n};\n'
        f'constexpr char kReferenceElfSha256[] = "{artifact}";\n')
    for name, address in found:
        print(f'{name} JUMP_SLOT vaddr=0x{address:x}')
    print(f'elf_sha256={artifact}')


if __name__ == '__main__':
    main()
