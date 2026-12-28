#!/usr/bin/env python3
"""Check native SDK libraries in explicitly selected APK splits."""
import argparse
import pathlib
import subprocess
import sys
import zipfile

SCRIPT = pathlib.Path(__file__).with_name('verify_adjoe_apk.py')
ARMV7_SCRIPT = pathlib.Path(__file__).with_name('verify_armv7_references.py')
LIBRARIES = ('libadjoe_protection.so', 'libadjoe_integrity.so')
ABIS = ('arm64-v8a', 'armeabi-v7a')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apks', nargs='+', type=pathlib.Path,
                        help='Explicit APKs from the same build')
    parser.add_argument('--variant', required=True, choices=('debug', 'release'),
                        help='Reference variant used to compile the AAR')
    parser.add_argument('--manifest', required=True, type=pathlib.Path)
    parser.add_argument('--reference-dir', required=True, type=pathlib.Path)
    parser.add_argument('--armv7-reference-dir', type=pathlib.Path,
                        help='Retained experimental ARMv7 references')
    parser.add_argument('--allow-unavailable-armv7', action='store_true',
                        help='Report ARMv7 as unavailable instead of failing the command')
    args = parser.parse_args()
    if args.armv7_reference_dir and args.allow_unavailable_armv7:
        parser.error('--armv7-reference-dir and --allow-unavailable-armv7 are mutually exclusive')
    seen = {}
    for apk in args.apks:
        try:
            with zipfile.ZipFile(apk) as archive:
                names = archive.namelist()
                for abi in ABIS:
                    expected = [f'lib/{abi}/{name}' for name in LIBRARIES]
                    counts = [names.count(name) for name in expected]
                    if counts == [0, 0]:
                        continue
                    if counts != [1, 1] or abi in seen:
                        raise ValueError(f'incomplete or duplicated {abi} SDK libraries')
                    seen[abi] = apk
        except (OSError, zipfile.BadZipFile, ValueError) as exc:
            print(f'ERROR: {apk}: {exc}', file=sys.stderr)
            return 1
    if args.armv7_reference_dir and 'armeabi-v7a' not in seen:
        print('ERROR: ARMv7 references supplied but no ARMv7 SDK libraries found', file=sys.stderr)
        return 1
    if 'arm64-v8a' not in seen and not (args.armv7_reference_dir and 'armeabi-v7a' in seen):
        print('ERROR: no supported split with both SDK libraries and references', file=sys.stderr)
        return 1
    if 'arm64-v8a' in seen:
        command = [sys.executable, str(SCRIPT), str(seen['arm64-v8a']),
                   '--variant', args.variant, '--manifest', str(args.manifest),
                   '--reference-dir', str(args.reference_dir)]
        if subprocess.run(command).returncode:
            return 1
        print(f"ARM64: checked SDK libraries in {seen['arm64-v8a']}")
    if 'armeabi-v7a' in seen:
        if args.armv7_reference_dir:
            command = [sys.executable, str(ARMV7_SCRIPT), str(seen['armeabi-v7a']),
                       '--variant', args.variant, '--reference-dir', str(args.armv7_reference_dir)]
            if subprocess.run(command).returncode:
                return 1
            print(f"ARMv7: checked SDK libraries in {seen['armeabi-v7a']}")
        else:
            print(f"ARMv7: integrity references unavailable for {seen['armeabi-v7a']}")
            if not args.allow_unavailable_armv7:
                return 1
    print('NOTE: package identity, split completeness and APK signatures are not checked')
    return 0


if __name__ == '__main__':
    sys.exit(main())
