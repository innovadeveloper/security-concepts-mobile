#!/usr/bin/env python3
"""Let bundletool select one device's APK set, then verify its SDK and identity."""
import argparse
import pathlib
import subprocess
import sys
import tempfile
import zipfile

CHECK = pathlib.Path(__file__).with_name('verify_adjoe_install_set.py')
LIBS = ('libadjoe_protection.so', 'libadjoe_integrity.so')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apks', required=True, type=pathlib.Path)
    p.add_argument('--aab', required=True, type=pathlib.Path)
    p.add_argument('--device-spec', required=True, type=pathlib.Path)
    tool = p.add_mutually_exclusive_group(required=True)
    tool.add_argument('--bundletool-jar', type=pathlib.Path)
    tool.add_argument('--bundletool-classpath-file', type=pathlib.Path,
                      help='Text file containing a full Java classpath')
    p.add_argument('--aapt', required=True)
    p.add_argument('--apksigner', required=True)
    p.add_argument('--package', required=True)
    p.add_argument('--version-code', required=True)
    p.add_argument('--signer-sha256', required=True)
    p.add_argument('--variant', choices=('debug', 'release'), required=True)
    p.add_argument('--manifest', type=pathlib.Path, required=True)
    p.add_argument('--reference-dir', type=pathlib.Path, required=True)
    args = p.parse_args()
    if args.bundletool_jar:
        java = ['java', '-jar', str(args.bundletool_jar)]
    else:
        classpath = args.bundletool_classpath_file.read_text().strip()
        if not classpath:
            p.error('classpath file is empty')
        java = ['java', '-cp', classpath, 'com.android.tools.build.bundletool.BundleToolMain']
    with tempfile.TemporaryDirectory(prefix='adjoe-device-splits-') as tmp:
        output = pathlib.Path(tmp) / 'selected'
        subprocess.run(java + ['extract-apks', '--apks=' + str(args.apks),
                               '--output-dir=' + str(output),
                               '--device-spec=' + str(args.device_spec)], check=True)
        apks = sorted(output.rglob('*.apk'))
        if not apks:
            raise ValueError('bundletool selected no APKs')
        cmd = [sys.executable, str(CHECK), *(str(apk) for apk in apks), '--aapt', args.aapt,
               '--apksigner', args.apksigner, '--package', args.package,
               '--version-code', args.version_code, '--signer-sha256', args.signer_sha256,
               '--variant', args.variant, '--manifest', str(args.manifest),
               '--reference-dir', str(args.reference_dir), '--required-split', 'config.arm64_v8a']
        subprocess.run(cmd, check=True)
        with zipfile.ZipFile(args.aab) as aab:
            for lib in LIBS:
                aab_name = f'base/lib/arm64-v8a/{lib}'
                if aab.namelist().count(aab_name) != 1:
                    raise ValueError(f'AAB missing or duplicate {aab_name}')
                expected = aab.read(aab_name)
                selected = []
                for apk in apks:
                    with zipfile.ZipFile(apk) as archive:
                        name = f'lib/arm64-v8a/{lib}'
                        if name in archive.namelist():
                            selected.append(archive.read(name))
                if len(selected) != 1 or selected[0] != expected:
                    raise ValueError(f'AAB and selected APK do not match for {lib}')
    print('OK: bundletool-selected ARM64 APK set passed identity, signer and AAB library comparison')
    print('NOTE: expected signer must be trusted independently; this does not verify AAB signature or Play delivery')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
