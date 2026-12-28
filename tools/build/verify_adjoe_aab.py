#!/usr/bin/env python3
"""Check SDK native libraries in a base module of an Android App Bundle."""
import argparse
import pathlib
import subprocess
import sys
import tempfile
import zipfile

SCRIPT = pathlib.Path(__file__).with_name('verify_adjoe_apk.py')
LIBRARIES = ('libadjoe_protection.so', 'libadjoe_integrity.so')
ABIS = ('arm64-v8a', 'armeabi-v7a')
MAX_LIB_SIZE = 64 * 1024 * 1024


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('aab', type=pathlib.Path)
    parser.add_argument('--variant', required=True, choices=('debug', 'release'))
    parser.add_argument('--manifest', required=True, type=pathlib.Path)
    parser.add_argument('--reference-dir', required=True, type=pathlib.Path)
    parser.add_argument('--armv7-reference-dir', type=pathlib.Path)
    parser.add_argument('--allow-unavailable-armv7', action='store_true')
    args = parser.parse_args()
    found = {}
    try:
        with zipfile.ZipFile(args.aab) as bundle:
            infos = bundle.infolist()
            for abi in ABIS:
                for lib in LIBRARIES:
                    suffix = f'/lib/{abi}/{lib}'
                    matches = [item for item in infos if item.filename.endswith(suffix)]
                    if not matches:
                        continue
                    if len(matches) != 1 or matches[0].filename != f'base{suffix}':
                        raise ValueError(f'{abi}/{lib}: duplicate or non-base module')
                    if matches[0].file_size > MAX_LIB_SIZE:
                        raise ValueError(f'{abi}/{lib}: size exceeds limit')
                    found[(abi, lib)] = bundle.read(matches[0])
        for abi in ABIS:
            present = [(abi, lib) in found for lib in LIBRARIES]
            if any(present) and not all(present):
                raise ValueError(f'{abi}: incomplete SDK library pair')
        if not all(('arm64-v8a', lib) in found for lib in LIBRARIES):
            raise ValueError('missing ARM64 SDK libraries in base module')
        with tempfile.TemporaryDirectory(prefix='adjoe-aab-check-') as temporary:
            apk = pathlib.Path(temporary) / 'arm64-libraries.zip'
            with zipfile.ZipFile(apk, 'w') as archive:
                for lib in LIBRARIES:
                    archive.writestr(f'lib/arm64-v8a/{lib}', found[('arm64-v8a', lib)])
            cmd = [sys.executable, str(SCRIPT), str(apk), '--variant', args.variant,
                   '--manifest', str(args.manifest), '--reference-dir', str(args.reference_dir)]
            if subprocess.run(cmd).returncode:
                return 1
    except (OSError, zipfile.BadZipFile, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    print('ARM64: SDK libraries in AAB base module checked')
    if ('armeabi-v7a', LIBRARIES[0]) in found and args.armv7_reference_dir:
        with tempfile.TemporaryDirectory(prefix='adjoe-aab-armv7-') as temporary:
            apk = pathlib.Path(temporary) / 'armv7-libraries.zip'
            with zipfile.ZipFile(apk, 'w') as archive:
                for lib in LIBRARIES:
                    archive.writestr(f'lib/armeabi-v7a/{lib}', found[('armeabi-v7a', lib)])
            cmd = [sys.executable, str(pathlib.Path(__file__).with_name('verify_armv7_references.py')),
                   str(apk), '--variant', args.variant, '--reference-dir', str(args.armv7_reference_dir)]
            if subprocess.run(cmd).returncode:
                return 1
        print('ARMv7: SDK libraries in AAB base module checked')
    elif args.armv7_reference_dir:
        print('ERROR: ARMv7 libraries missing from AAB', file=sys.stderr)
        return 1
    elif ('armeabi-v7a', LIBRARIES[0]) in found:
        print('ARMv7: integrity references unavailable')
        if not args.allow_unavailable_armv7:
            return 1
    print('NOTE: this checks AAB contents, not derived split APKs, signatures, or install sets')
    return 0


if __name__ == '__main__':
    sys.exit(main())
