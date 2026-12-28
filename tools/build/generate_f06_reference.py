#!/usr/bin/env python3
"""Generate an F06 debug reference from the final packaged arm64 target ELF."""
import argparse
import hashlib
import pathlib
import struct
import zipfile
from reference_manifest import DEFAULT_MANIFEST, load_manifest


def generate(apk, manifest=DEFAULT_MANIFEST):
    config = load_manifest(manifest)
    target = config['target']
    archive_path = f"lib/{target['abi']}/{target['library']}"
    with zipfile.ZipFile(apk) as archive:
        elf = archive.read(archive_path)
    if elf[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', elf, 18)[0] != 183:
        raise ValueError('Expected a little-endian AArch64 ELF64')
    phoff, shoff = struct.unpack_from('<QQ', elf, 32)
    phentsize, phnum, shentsize, shnum = struct.unpack_from('<HHHH', elf, 54)
    if phentsize != 56 or shentsize != 64 or not shnum:
        raise ValueError('Unsupported ELF header layout')
    sections = [struct.unpack_from('<IIQQQQIIQQ', elf, shoff + i * shentsize)
                for i in range(shnum)]
    if any(s[1] in (19, 0x60000001, 0x60000002) for s in sections):
        raise ValueError('Packed/RELR relocations require separate validation')
    entries = []
    symbol_name = config['function']['symbol'].encode('ascii')
    for s in sections:
        if s[1] != 11:
            continue
        off, size, link, stride = s[4], s[5], s[6], s[9]
        if stride != 24 or link >= len(sections):
            raise ValueError('Unsupported symbol table')
        strings = elf[sections[link][4]:sections[link][4] + sections[link][5]]
        for pos in range(off, off + size, stride):
            name, info, _, shndx, value, length = struct.unpack_from('<IBBHQQ', elf, pos)
            end = strings.find(b'\0', name)
            if end >= 0 and strings[name:end] == symbol_name and shndx:
                if info & 15 != 2:
                    raise ValueError('Symbol is not a function')
                entries.append((value, length))
    if len(entries) != 1:
        raise ValueError(f'Expected exactly one defined {config["function"]["symbol"]}')
    value, length = entries[0]
    if not length or length > config['function']['maxSizeBytes'] or value % 4 or length % 4:
        raise ValueError('Invalid AArch64 function range')
    for s in sections:
        if s[1] not in (4, 9):
            continue
        stride = s[9]
        if stride not in (16, 24) or s[5] % stride:
            raise ValueError('Unsupported relocation table')
        for pos in range(s[4], s[4] + s[5], stride):
            address = struct.unpack_from('<Q', elf, pos)[0]
            if value <= address < value + length:
                raise ValueError('Relocation begins within the function')
    ranges = []
    for i in range(phnum):
        kind, flags, offset, vaddr, _, filesz, _, _ = struct.unpack_from(
            '<IIQQQQQQ', elf, phoff + i * phentsize)
        if kind == 1 and flags & 5 == 5 and vaddr <= value and value + length <= vaddr + filesz:
            ranges.append(offset + value - vaddr)
    if len(ranges) != 1 or ranges[0] + length > len(elf):
        raise ValueError('Function not fully contained in one readable executable file segment')
    region = elf[ranges[0]:ranges[0] + length]
    return value, length, ranges[0], hashlib.sha256(region).digest(), hashlib.sha256(elf).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('apk', type=pathlib.Path)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--variant', choices=('debug', 'release'), default='debug')
    parser.add_argument('--manifest', type=pathlib.Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    config = load_manifest(args.manifest)
    address, size, offset, digest, artifact = generate(args.apk, args.manifest)
    byte_list = ', '.join(f'0x{byte:02x}' for byte in digest)
    args.output.write_text(
        f'// Generated from packaged {args.variant} arm64 ELF; do not edit.\n#pragma once\n'
        f'constexpr char kTargetModuleName[] = "{config["target"]["library"]}";\n'
        f'constexpr unsigned long kReferenceVaddr = 0x{address:x}UL;\n'
        f'constexpr unsigned long kReferenceSize = {size}UL;\n'
        f'constexpr unsigned char kReferenceDigest[32] = {{{byte_list}}};\n'
        f'constexpr char kReferenceElfSha256[] = "{artifact}";\n'
        f'constexpr char kReferenceLabel[] = "{args.variant} arm64 ELF sha256 {artifact}";\n')
    print(f'ELF vaddr=0x{address:x} offset=0x{offset:x} size={size}')
    print(f'function_sha256={digest.hex()}\nelf_sha256={artifact}')


if __name__ == '__main__':
    main()
