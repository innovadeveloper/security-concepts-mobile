#!/usr/bin/env python3
"""Verify identity, signing certificate and ARM64 libraries in an APK install set."""
import argparse
import pathlib
import re
import subprocess
import sys

SPLITS = pathlib.Path(__file__).with_name('verify_adjoe_splits.py')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('apks', type=pathlib.Path, nargs='+')
    p.add_argument('--aapt', required=True)
    p.add_argument('--apksigner', required=True)
    p.add_argument('--package', required=True)
    p.add_argument('--version-code', required=True)
    p.add_argument('--signer-sha256', required=True)
    p.add_argument('--variant', required=True, choices=('debug', 'release'))
    p.add_argument('--manifest', required=True, type=pathlib.Path)
    p.add_argument('--reference-dir', required=True, type=pathlib.Path)
    p.add_argument('--required-split', action='append', default=[], help='Expected split name; repeat as needed')
    a = p.parse_args()
    if not re.fullmatch(r'[0-9a-fA-F]{64}', a.signer_sha256):
        p.error('signer-sha256 must be 64 hexadecimal characters')
    seen = set()
    for apk in a.apks:
        badging = subprocess.run([a.aapt, 'dump', 'badging', str(apk)], check=True,
                                 text=True, capture_output=True).stdout
        first = badging.splitlines()[0]
        package = re.search(r"\bname='([^']+)'", first)
        version = re.search(r"\bversionCode='([^']+)'", first)
        split = re.search(r"\bsplit='([^']+)'", first)
        name = split.group(1) if split else '<base>'
        if not package or not version or package.group(1) != a.package or version.group(1) != a.version_code:
            raise ValueError(f'{apk}: package or versionCode does not match')
        if name in seen:
            raise ValueError(f'{apk}: duplicate split {name}')
        seen.add(name)
        certs = subprocess.run([a.apksigner, 'verify', '--print-certs', str(apk)], check=True,
                               text=True, capture_output=True).stdout
        signers = re.findall(r'Signer #\d+ certificate SHA-256 digest:\s*([0-9a-fA-F]+)', certs)
        if len(signers) != 1 or signers[0].lower() != a.signer_sha256.lower():
            raise ValueError(f'{apk}: expected a single matching signer')
        print(f'OK: {apk.name}: {name}, package, version and signer', flush=True)
    if '<base>' not in seen:
        raise ValueError('missing base APK')
    missing = set(a.required_split) - seen
    if missing:
        raise ValueError('missing required split(s): ' + ', '.join(sorted(missing)))
    cmd = [sys.executable, str(SPLITS), *(str(apk) for apk in a.apks), '--variant', a.variant,
           '--manifest', str(a.manifest), '--reference-dir', str(a.reference_dir)]
    subprocess.run(cmd, check=True)
    print('NOTE: validates selected APKs and explicitly required splits; not automatic split selection')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError, IndexError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
