#!/usr/bin/env python3
"""Generate and verify the F06/F07/F08 headers from one final APK."""

import argparse
import pathlib
import subprocess
import sys

from reference_manifest import DEFAULT_MANIFEST, load_manifest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = pathlib.Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=pathlib.Path)
    parser.add_argument('--variant', choices=('debug', 'release'), required=True)
    parser.add_argument('--manifest', type=pathlib.Path, default=DEFAULT_MANIFEST)
    parser.add_argument('--output-dir', type=pathlib.Path, required=True,
                        help='Base directory containing generated/ references')
    args = parser.parse_args()

    config = load_manifest(args.manifest)
    if not args.apk.is_file():
        parser.error(f'APK does not exist: {args.apk}')
    leaf = 'release' if args.variant == 'release' else None
    reference_dir = args.output_dir / 'generated'
    if leaf:
        reference_dir /= leaf
    reference_dir.mkdir(parents=True, exist_ok=True)

    for name in ('f06', 'f07', 'f08'):
        command = [
            sys.executable, str(SCRIPTS / f'generate_{name}_reference.py'),
            str(args.apk), '--output', str(reference_dir / f'{name}_reference.h'),
            '--variant', args.variant, '--manifest', str(args.manifest),
        ]
        subprocess.run(command, check=True)

    verify = [
        sys.executable, str(SCRIPTS / 'verify_debug_references.py'), str(args.apk),
        '--variant', args.variant, '--reference-dir', str(reference_dir),
        '--manifest', str(args.manifest),
    ]
    subprocess.run(verify, check=True)
    print(f'references_ready={reference_dir}')
    print(f'target={config["target"]["library"]} abi={config["target"]["abi"]}')


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
