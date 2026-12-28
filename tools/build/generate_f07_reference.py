#!/usr/bin/env python3
"""Generate a reference for the file-backed executable ELF segments of the lab."""
import argparse
import hashlib
import pathlib
import struct
import zipfile

from generate_f06_reference import generate as validate_f06
from reference_manifest import DEFAULT_MANIFEST, load_manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('apk', type=pathlib.Path)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--variant', choices=('debug', 'release'), default='debug')
    parser.add_argument('--manifest', type=pathlib.Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    config = load_manifest(args.manifest)
    validate_f06(args.apk, args.manifest)
    target = config['target']
    with zipfile.ZipFile(args.apk) as archive:
        elf = archive.read(f"lib/{target['abi']}/{target['library']}")
    phoff, shoff = struct.unpack_from('<QQ', elf, 32)
    phentsize, phnum, shentsize, shnum = struct.unpack_from('<HHHH', elf, 54)
    sections = [struct.unpack_from('<IIQQQQIIQQ', elf, shoff + i * shentsize)
                for i in range(shnum)]
    relocs = []
    for section in sections:
        if section[1] in (19, 0x60000001, 0x60000002):
            raise ValueError('Packed relocations are not supported')
        if section[1] in (4, 9):
            stride = section[9]
            if stride not in (16, 24) or section[5] % stride:
                raise ValueError('Unsupported relocation table')
            relocs.extend(struct.unpack_from('<Q', elf, pos)[0]
                          for pos in range(section[4], section[4] + section[5], stride))
    segments = []
    for i in range(phnum):
        typ, flags, off, vaddr, _, filesz, memsz, _ = struct.unpack_from(
            '<IIQQQQQQ', elf, phoff + i * phentsize)
        if typ != 1 or not flags & 1:
            continue
        if (flags & 7 != 5 or not filesz or filesz != memsz or
                filesz > config['segments']['maxSizeBytes']):
            raise ValueError('Unsupported executable segment flags or size')
        if off + filesz > len(elf):
            raise ValueError('Executable segment exceeds ELF file')
        if any(vaddr - 15 <= r < vaddr + filesz for r in relocs):
            raise ValueError('Relocation may overlap executable segment')
        if any(vaddr < v + n and v < vaddr + filesz for v, _, n, _ in segments):
            raise ValueError('Overlapping executable segments')
        segments.append((vaddr, off, filesz, hashlib.sha256(elf[off:off+filesz]).digest()))
    if not 1 <= len(segments) <= config['segments']['maxCount']:
        raise ValueError(f"Expected 1 to {config['segments']['maxCount']} executable segments")
    entries = []
    for vaddr, off, size, digest in segments:
        digest_text = ', '.join(f'0x{byte:02x}' for byte in digest)
        entries.append(f'    {{0x{vaddr:x}UL, 0x{off:x}UL, {size}UL, {{{digest_text}}}}},')
        print(f'vaddr=0x{vaddr:x} file_offset=0x{off:x} size={size} sha256={digest.hex()}')
    artifact = hashlib.sha256(elf).hexdigest()
    args.output.write_text(
        f'// Generated from packaged {args.variant} arm64 ELF; do not edit.\n#pragma once\n'
        f'constexpr char kTargetModuleName[] = "{target["library"]}";\n'
        'struct SegmentReference { unsigned long vaddr; unsigned long offset; '
        'unsigned long size; unsigned char digest[32]; };\n'
        'constexpr SegmentReference kSegmentReferences[] = {\n' + '\n'.join(entries) + '\n};\n'
        f'constexpr char kSegmentReferenceLabel[] = "{args.variant} arm64 ELF sha256 {artifact}";\n')
    print(f'elf_sha256={artifact}')


if __name__ == '__main__':
    main()
