#!/usr/bin/env python3
"""Temporarily alter one target byte for an integrity UI check."""

import argparse
import json
import pathlib
import re
import subprocess
import sys
import threading

import frida

ROOT = pathlib.Path(__file__).resolve().parents[2]
REFERENCE_DIR = pathlib.Path('/private/tmp/adjoe-integrity-references/generated')
PACKAGE = 'com.example.adjoe_protections_example'
DEVICE = 'emulator-5554'


def read_vaddr(mode):
    if mode == 'function':
        source = (REFERENCE_DIR / 'f06_reference.h').read_text(encoding='utf-8')
        match = re.search(r'kReferenceVaddr\s*=\s*(0x[0-9a-fA-F]+)UL', source)
    else:
        source = (REFERENCE_DIR / 'f07_reference.h').read_text(encoding='utf-8')
        match = re.search(r'kSegmentReferences\[\]\s*=\s*\{\s*\{\s*(0x[0-9a-fA-F]+)UL', source)
    if not match:
        raise ValueError(f'Could not read {mode} virtual address from generated references')
    return match.group(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('function', 'segment'))
    parser.add_argument('--seconds', type=int, default=30)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 600:
        parser.error('--seconds must be between 1 and 600')

    vaddr = read_vaddr(args.mode)
    pid_text = subprocess.check_output(
        ['adb', '-s', DEVICE, 'shell', 'pidof', PACKAGE], text=True
    ).strip()
    session = frida.get_device(DEVICE, timeout=10).attach(int(pid_text.split()[0]))
    template = pathlib.Path(__file__).with_suffix('.js').read_text(encoding='utf-8')
    script = session.create_script(template.replace('__MODE__', args.mode).replace('__VADDR__', vaddr))
    script.on('message', lambda message, _data: print(json.dumps(message), flush=True))
    try:
        script.load()
        expected = ('FUNCTION_CODE and EXECUTABLE_SEGMENTS' if args.mode == 'function'
                    else 'EXECUTABLE_SEGMENTS only')
        print(f'{args.mode} altered for {args.seconds}s. UI should report MISMATCH for {expected}.',
              flush=True)
        threading.Event().wait(args.seconds)
    finally:
        try:
            script.exports_sync.restore()
        finally:
            script.unload()
            session.detach()
    print('Byte and original page protection restored; verify again for MATCH.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
