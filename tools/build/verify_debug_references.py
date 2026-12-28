#!/usr/bin/env python3
"""Verify variant-specific reference headers against the ELF in a built APK."""

import argparse
import pathlib
import subprocess
import sys
import tempfile

from reference_manifest import DEFAULT_MANIFEST, load_manifest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = pathlib.Path(__file__).resolve().parent
DEFAULT_REFERENCES = ROOT / 'android/app/src/main/cpp/integrity/generated'
REFERENCES = ('f06', 'f07', 'f08')


def verify(apk, reference_dir, variant='debug', manifest=DEFAULT_MANIFEST):
    if not apk.is_file():
        print(f'ERROR: no existe el APK: {apk}', file=sys.stderr)
        return False
    valid = True
    with tempfile.TemporaryDirectory(prefix='rasp-debug-references-') as tmp:
        for name in REFERENCES:
            generated = pathlib.Path(tmp) / f'{name}_reference.h'
            current = reference_dir / generated.name
            process = subprocess.run(
                [sys.executable, str(SCRIPTS / f'generate_{name}_reference.py'),
                 str(apk), '--output', str(generated), '--variant', variant,
                 '--manifest', str(manifest)],
                capture_output=True, text=True,
            )
            if process.returncode != 0:
                print(f'ERROR: no se pudo generar {name} desde {apk}', file=sys.stderr)
                print(process.stderr.strip() or process.stdout.strip(), file=sys.stderr)
                valid = False
            elif not current.is_file():
                print(f'ERROR: falta la referencia {current}', file=sys.stderr)
                valid = False
            elif current.read_bytes() != generated.read_bytes():
                print(f'ERROR: {current.name} no corresponde al APK final', file=sys.stderr)
                valid = False
            else:
                print(f'OK: {current.name} coincide con el APK final')
    if not valid:
        print('Regenera las referencias para este APK, recompila y verifica de nuevo.',
              file=sys.stderr)
    return valid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=pathlib.Path)
    parser.add_argument('--variant', choices=('debug', 'release'), default='debug')
    parser.add_argument('--reference-dir', type=pathlib.Path)
    parser.add_argument('--manifest', type=pathlib.Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    load_manifest(args.manifest)
    reference_dir = args.reference_dir or (
        DEFAULT_REFERENCES / 'release' if args.variant == 'release' else DEFAULT_REFERENCES
    )
    return 0 if verify(args.apk, reference_dir, args.variant, args.manifest) else 1


if __name__ == '__main__':
    sys.exit(main())
