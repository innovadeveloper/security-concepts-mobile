#!/usr/bin/env python3
"""Check retained build references and the packaged ARM64 SDK before release."""
import argparse
import hashlib
import pathlib
import sys
import zipfile

from reference_manifest import load_manifest
from verify_debug_references import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=pathlib.Path)
    parser.add_argument('--variant', required=True, choices=('debug', 'release'))
    parser.add_argument('--manifest', required=True, type=pathlib.Path)
    parser.add_argument('--reference-dir', required=True, type=pathlib.Path,
                        help='Retained headers used to compile libadjoe_integrity.so')
    args = parser.parse_args()
    config = load_manifest(args.manifest)
    if config['target']['library'] != 'libadjoe_protection.so':
        parser.error('This check requires the adjoe protection target')
    if not verify(args.apk, args.reference_dir, args.variant, args.manifest):
        return 1
    try:
        with zipfile.ZipFile(args.apk) as archive:
            prefix = f"lib/{config['target']['abi']}/"
            target = archive.read(prefix + config['target']['library'])
            verifier = archive.read(prefix + 'libadjoe_integrity.so')
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        print(f'ERROR: cannot read packaged libraries: {exc}', file=sys.stderr)
        return 1
    digest = hashlib.sha256(target).hexdigest().encode('ascii')
    if b'integrity_stub_version\x00' in verifier or digest not in verifier:
        print('ERROR: integrity library is a stub or does not contain the target ELF digest', file=sys.stderr)
        return 1
    print('OK: packaged verifier contains the target ELF digest and is not the known stub')
    print('NOTE: digest presence does not prove every compiled reference or runtime behavior')
    return 0


if __name__ == '__main__':
    sys.exit(main())
