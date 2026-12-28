#!/usr/bin/env python3
"""Compare retained ARMv7 headers with a packaged ELF and verifier."""
import argparse
import hashlib
import pathlib
import subprocess
import sys
import tempfile
import zipfile

GENERATOR = pathlib.Path(__file__).with_name('generate_armv7_references.py')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('apk', type=pathlib.Path)
    p.add_argument('--variant', required=True, choices=('debug', 'release'))
    p.add_argument('--reference-dir', required=True, type=pathlib.Path)
    a = p.parse_args()
    with tempfile.TemporaryDirectory(prefix='adjoe-armv7-reference-') as temp:
        subprocess.run([sys.executable, str(GENERATOR), str(a.apk), '--variant', a.variant,
                        '--output-dir', temp], check=True)
        for name in ('f06_reference.h', 'f07_reference.h', 'f08_reference.h'):
            if not (a.reference_dir / name).is_file() or (a.reference_dir / name).read_bytes() != (pathlib.Path(temp) / name).read_bytes():
                raise ValueError(f'{name} missing or does not match ARMv7 ELF')
    with zipfile.ZipFile(a.apk) as archive:
        target = archive.read('lib/armeabi-v7a/libadjoe_protection.so')
        verifier = archive.read('lib/armeabi-v7a/libadjoe_integrity.so')
    if b'integrity_stub_version\x00' in verifier or hashlib.sha256(target).hexdigest().encode() not in verifier:
        raise ValueError('ARMv7 verifier is a stub or does not contain target ELF digest')
    print('OK: ARMv7 headers match packaged ELF; verifier contains its digest')
    print('NOTE: digest presence does not prove every compiled reference or runtime behavior')


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
