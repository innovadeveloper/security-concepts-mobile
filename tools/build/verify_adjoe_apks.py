#!/usr/bin/env python3
"""Verify explicitly selected APK members of a bundletool .apks archive."""
import argparse
import pathlib
import subprocess
import sys
import tempfile
import zipfile

CHECK = pathlib.Path(__file__).with_name('verify_adjoe_install_set.py')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apks', type=pathlib.Path)
    parser.add_argument('--member', required=True, action='append', help='APK archive member; repeat per split')
    parser.add_argument('--aapt', required=True)
    parser.add_argument('--apksigner', required=True)
    parser.add_argument('--package', required=True)
    parser.add_argument('--version-code', required=True)
    parser.add_argument('--signer-sha256', required=True)
    parser.add_argument('--variant', required=True, choices=('debug', 'release'))
    parser.add_argument('--manifest', required=True, type=pathlib.Path)
    parser.add_argument('--reference-dir', required=True, type=pathlib.Path)
    parser.add_argument('--required-split', action='append', default=[])
    args = parser.parse_args()
    if len(set(args.member)) != len(args.member):
        parser.error('duplicate selected members')
    with tempfile.TemporaryDirectory(prefix='adjoe-apks-') as tmp, zipfile.ZipFile(args.apks) as archive:
        files = []
        for index, member in enumerate(args.member):
            matches = [info for info in archive.infolist() if info.filename == member]
            if len(matches) != 1 or not member.endswith('.apk') or matches[0].file_size > 512 * 1024 * 1024:
                raise ValueError(f'invalid, duplicate or oversized APK member: {member}')
            path = pathlib.Path(tmp) / f'{index}.apk'
            with archive.open(matches[0]) as source, path.open('wb') as output:
                while chunk := source.read(1024 * 1024):
                    output.write(chunk)
            files.append(path)
        command = [sys.executable, str(CHECK), *(str(f) for f in files), '--aapt', args.aapt,
                   '--apksigner', args.apksigner, '--package', args.package,
                   '--version-code', args.version_code, '--signer-sha256', args.signer_sha256,
                   '--variant', args.variant, '--manifest', str(args.manifest),
                   '--reference-dir', str(args.reference_dir)]
        for split in args.required_split:
            command.extend(['--required-split', split])
        subprocess.run(command, check=True)
    print('Selected APKs checked; bundletool selection metadata and completeness remain unverified.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        sys.exit(1)
