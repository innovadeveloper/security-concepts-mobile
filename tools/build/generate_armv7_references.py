#!/usr/bin/env python3
"""Generate experimental F06/F07/F08 references from a packaged ARM ELF32."""
import argparse
import hashlib
import pathlib
import struct
import zipfile

MAX_SEGMENT = 16 * 1024 * 1024
SYMBOLS = {'clock_gettime', 'open'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('apk', type=pathlib.Path)
    p.add_argument('--output-dir', type=pathlib.Path, required=True)
    p.add_argument('--variant', choices=('debug', 'release'), required=True)
    a = p.parse_args()
    with zipfile.ZipFile(a.apk) as archive:
        elf = archive.read('lib/armeabi-v7a/libadjoe_protection.so')
    if elf[:6] != b'\x7fELF\x01\x01' or struct.unpack_from('<H', elf, 18)[0] != 40:
        raise ValueError('Expected little-endian ARM ELF32')
    phoff, shoff = struct.unpack_from('<II', elf, 28)
    phentsize, phnum, shentsize, shnum = struct.unpack_from('<HHHH', elf, 42)
    if phentsize != 32 or shentsize != 40 or not phnum or not shnum:
        raise ValueError('Unsupported ELF32 headers')
    sections = [struct.unpack_from('<IIIIIIIIII', elf, shoff + i * shentsize) for i in range(shnum)]
    loads = [struct.unpack_from('<IIIIIIII', elf, phoff + i * phentsize) for i in range(phnum)]
    if any(s[1] in (19, 0x60000001, 0x60000002) for s in sections):
        raise ValueError('Packed/RELR relocations need separate validation')
    symbol_entries = []
    relocs = []
    slots = []
    for section in sections:
        if section[1] == 11:
            if section[9] != 16 or section[6] >= len(sections):
                raise ValueError('Unsupported dynamic symbol table')
            strings_section = sections[section[6]]
            strings = elf[strings_section[4]:strings_section[4] + strings_section[5]]
            for pos in range(section[4], section[4] + section[5], 16):
                name, value, size, info, _, shndx = struct.unpack_from('<IIIBBH', elf, pos)
                end = strings.find(b'\0', name)
                if end >= 0 and strings[name:end] == b'security_check_tracer_pid' and shndx:
                    if info & 15 != 2:
                        raise ValueError('Target symbol is not a function')
                    symbol_entries.append((value, size))
        if section[1] not in (4, 9):
            continue
        if section[1] != 9 or section[9] != 8 or section[5] % 8 or section[6] >= len(sections):
            raise ValueError('Unsupported ARM relocation table')
        symbols = sections[section[6]]
        if symbols[1] != 11 or symbols[9] != 16 or symbols[6] >= len(sections):
            raise ValueError('Unsupported relocation symbol table')
        strings_section = sections[symbols[6]]
        strings = elf[strings_section[4]:strings_section[4] + strings_section[5]]
        for pos in range(section[4], section[4] + section[5], 8):
            address, info = struct.unpack_from('<II', elf, pos)
            relocs.append(address)
            if info & 0xff != 22:  # R_ARM_JUMP_SLOT
                continue
            index = info >> 8
            if (index + 1) * 16 > symbols[5]:
                raise ValueError('Invalid relocation symbol')
            name_offset = struct.unpack_from('<I', elf, symbols[4] + index * 16)[0]
            end = strings.find(b'\0', name_offset)
            if end < 0:
                raise ValueError('Invalid dynamic symbol name')
            name = strings[name_offset:end].decode('ascii')
            if name not in SYMBOLS:
                continue
            if address % 4 or not any(s[0] == 1 and s[6] & 4 and s[2] <= address and
                                       address + 4 <= s[2] + s[5] for s in loads):
                raise ValueError(f'Invalid GOT slot: {name}')
            slots.append((name, address))
    if len(symbol_entries) != 1 or {s[0] for s in slots} != SYMBOLS or len(slots) != len(SYMBOLS):
        raise ValueError('Expected exactly one target function and configured GOT slots')
    address, size = symbol_entries[0]
    thumb = bool(address & 1)
    address &= ~1  # ARM ELF marks Thumb entry points in bit zero.
    if not size or size > 4096 or address % 2 or size % 2:
        raise ValueError('Invalid ARM/Thumb function range')
    if any(address - 3 <= r < address + size for r in relocs):
        raise ValueError('Relocation may overlap function')
    segments = []
    for typ, off, vaddr, _, filesz, memsz, flags, _ in loads:
        if typ != 1 or not flags & 1:
            continue
        if flags & 7 != 5 or not filesz or filesz != memsz or filesz > MAX_SEGMENT or off + filesz > len(elf):
            raise ValueError('Unsupported executable segment')
        if any(vaddr - 3 <= r < vaddr + filesz for r in relocs):
            raise ValueError('Relocation may overlap executable segment')
        if any(vaddr < old[0] + old[2] and old[0] < vaddr + filesz for old in segments):
            raise ValueError('Overlapping executable segments')
        segments.append((vaddr, off, filesz, hashlib.sha256(elf[off:off + filesz]).digest()))
    if not 1 <= len(segments) <= 8:
        raise ValueError('Expected one to eight executable segments')
    ranges = [off + address - vaddr for vaddr, off, length, _ in segments
              if vaddr <= address and address + size <= vaddr + length]
    if len(ranges) != 1:
        raise ValueError('Function is not contained in one executable segment')
    digest = hashlib.sha256(elf[ranges[0]:ranges[0] + size]).digest()
    artifact = hashlib.sha256(elf).hexdigest()
    hexbytes = lambda b: ', '.join(f'0x{x:02x}' for x in b)
    a.output_dir.mkdir(parents=True, exist_ok=True)
    prefix = f'// Generated from packaged {a.variant} ARMv7 ELF; do not edit.\n#pragma once\n'
    module = 'constexpr char kTargetModuleName[] = "libadjoe_protection.so";\n'
    (a.output_dir / 'f06_reference.h').write_text(prefix + module +
        f'constexpr unsigned long kReferenceVaddr = 0x{address:x}UL;\n'
        f'constexpr unsigned long kReferenceSize = {size}UL;\n'
        f'constexpr unsigned char kReferenceDigest[32] = {{{hexbytes(digest)}}};\n'
        f'constexpr char kReferenceElfSha256[] = "{artifact}";\n'
        f'constexpr char kReferenceLabel[] = "{a.variant} armeabi-v7a ELF sha256 {artifact}";\n')
    entries = '\n'.join(f'    {{0x{v:x}UL, 0x{o:x}UL, {n}UL, {{{hexbytes(h)}}}}},' for v, o, n, h in segments)
    (a.output_dir / 'f07_reference.h').write_text(prefix + module +
        'struct SegmentReference { unsigned long vaddr; unsigned long offset; unsigned long size; unsigned char digest[32]; };\n'
        'constexpr SegmentReference kSegmentReferences[] = {\n' + entries + '\n};\n' +
        f'constexpr char kSegmentReferenceLabel[] = "{a.variant} armeabi-v7a ELF sha256 {artifact}";\n')
    got = '\n'.join(f'    {{"{name}", 0x{value:x}UL}},' for name, value in sorted(slots))
    (a.output_dir / 'f08_reference.h').write_text(prefix + module +
        'constexpr char kReferenceProvider[] = "libc.so";\n'
        'struct ReferenceSlot { const char* name; unsigned long vaddr; };\n'
        'constexpr ReferenceSlot kReferenceSlots[] = {\n' + got + '\n};\n' +
        f'constexpr char kReferenceElfSha256[] = "{artifact}";\n')
    print(f'ARMv7 thumb={thumb} function=0x{address:x} size={size} segments={len(segments)} slots={sorted(slots)}')
    print(f'elf_sha256={artifact}')


if __name__ == '__main__':
    main()
