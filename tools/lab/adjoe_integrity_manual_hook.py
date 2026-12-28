#!/usr/bin/env python3
"""Hold one selected libadjoe_protection GOT slot altered for a UI check."""

import argparse
import json
import pathlib
import re
import subprocess
import sys
import threading

import frida

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_HEADER = pathlib.Path('/private/tmp/adjoe-integrity-references/generated/f08_reference.h')
PACKAGE = 'com.example.adjoe_protections_example'
DEVICE = 'emulator-5554'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=int, default=60)
    parser.add_argument('--symbol', choices=('clock_gettime', 'open'), default='clock_gettime')
    parser.add_argument('--header', type=pathlib.Path, default=DEFAULT_HEADER)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 600:
        parser.error('--seconds must be between 1 and 600')
    if not args.header.is_file():
        parser.error(f'F08 reference header does not exist: {args.header}')

    source_header = args.header.read_text(encoding='utf-8')
    match = re.search(r'\{"' + re.escape(args.symbol) + r'",\s*(0x[0-9a-fA-F]+)UL\}', source_header)
    if not match:
        parser.error(f'{args.symbol} is not present in {args.header}')
    slot_vaddr = match.group(1)

    pid_text = subprocess.check_output(
        ['adb', '-s', DEVICE, 'shell', 'pidof', PACKAGE], text=True
    ).strip()
    pid = int(pid_text.split()[0])
    session = frida.get_device(DEVICE, timeout=10).attach(pid)
    template = pathlib.Path(__file__).with_suffix('.js').read_text(encoding='utf-8')
    source = (template.replace('__SYMBOL__', args.symbol)
              .replace('__REPLACEMENT__', 'open' if args.symbol == 'clock_gettime' else 'clock_gettime')
              .replace('__SLOT_VADDR__', slot_vaddr))
    script = session.create_script(source)
    script.on('message', lambda message, _data: print(json.dumps(message), flush=True))
    try:
        script.load()
        print(
            f'GOT {args.symbol} alterada por {args.seconds}s. '
            "Pulsa 'Verificar integridad' en la UI; F08 debe dar MISMATCH.",
            flush=True,
        )
        threading.Event().wait(args.seconds)
    finally:
        try:
            script.exports_sync.restore()
        finally:
            script.unload()
            session.detach()
    print('GOT y protección RELRO restauradas; verifica de nuevo para MATCH.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
