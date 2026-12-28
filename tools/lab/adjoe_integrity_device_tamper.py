#!/usr/bin/env python3
"""Alter one integrity-covered location of the example app, run a callback, then restore it.

Laboratory only, on an authorized rooted device running frida-server. Reads the addresses
from the generated F06/F07/F08 headers of the same build (ARMv7 or ARM64).
"""

import argparse
import json
import pathlib
import re
import subprocess
import sys
import threading

import frida

PACKAGE = 'com.example.adjoe_protections_example'


def read_vaddr(reference_dir, mode):
    if mode == 'function':
        source = (reference_dir / 'f06_reference.h').read_text(encoding='utf-8')
        match = re.search(r'kReferenceVaddr\s*=\s*(0x[0-9a-fA-F]+)UL', source)
        return match and match.group(1), None
    if mode == 'segment':
        f06 = (reference_dir / 'f06_reference.h').read_text(encoding='utf-8')
        f07 = (reference_dir / 'f07_reference.h').read_text(encoding='utf-8')
        function = int(re.search(r'kReferenceVaddr\s*=\s*(0x[0-9a-fA-F]+)UL', f06).group(1), 16)
        size = int(re.search(r'kReferenceSize\s*=\s*(\d+)UL', f06).group(1))
        match = re.search(r'\{\s*(0x[0-9a-fA-F]+)UL,\s*(0x[0-9a-fA-F]+)UL,\s*(\d+)UL', f07)
        start, segment_size = int(match.group(1), 16), int(match.group(3))
        # ELF identification padding (bytes 9-15) is unused after loading.
        candidate = start + 0x9
        if not start <= candidate < start + segment_size or function <= candidate < function + size:
            raise ValueError('No segment byte outside the F06 range')
        return hex(candidate), None
    source = (reference_dir / 'f08_reference.h').read_text(encoding='utf-8')
    match = re.search(r'\{"(clock_gettime)",\s*(0x[0-9a-fA-F]+)UL\}', source)
    return match and match.group(2), match and match.group(1)


def write_byte(device, pid, address, value):
    command = f"printf '\\{value:03o}' | dd of=/proc/{pid}/mem bs=1 count=1 seek={address} conv=notrunc 2>/dev/null"
    subprocess.run(['adb', '-s', device, 'shell', f'su -c "{command}"'], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('function', 'segment', 'got'))
    parser.add_argument('--device', required=True)
    parser.add_argument('--reference-dir', type=pathlib.Path, required=True)
    parser.add_argument('--seconds', type=int, default=30)
    parser.add_argument('--run', help='Shell command executed while altered (e.g. a UI tap)')
    args = parser.parse_args()
    if not 1 <= args.seconds <= 600:
        parser.error('--seconds must be between 1 and 600')
    vaddr, symbol = read_vaddr(args.reference_dir, args.mode)
    if not vaddr:
        raise ValueError(f'Could not read {args.mode} address from references')
    pid = subprocess.check_output(['adb', '-s', args.device, 'shell', 'pidof', PACKAGE], text=True).split()[0]
    session = frida.get_device(args.device, timeout=10).attach(int(pid))
    source = pathlib.Path(__file__).with_suffix('.js').read_text(encoding='utf-8')
    source = source.replace('__MODE__', args.mode).replace('__VADDR__', vaddr).replace('__SYMBOL__', symbol or '')
    script = session.create_script(source)
    located = {}
    def on_message(message, _data):
        print(json.dumps(message), flush=True)
        if message.get('type') == 'send' and message['payload'].get('event') == 'located':
            located.update(message['payload'])
    script.on('message', on_message)
    try:
        script.load()
        if args.mode != 'got':
            for _ in range(50):
                if located:
                    break
                threading.Event().wait(0.1)
            address = int(located['address'], 16)
            original = located['original']
            write_byte(args.device, pid, address, original ^ 1)
            print(json.dumps({'event': 'altered', 'mode': args.mode, 'probe': script.exports_sync.probe()}), flush=True)
        if args.run:
            subprocess.run(args.run, shell=True, check=False)
        else:
            threading.Event().wait(args.seconds)
    finally:
        try:
            if args.mode != 'got' and located:
                write_byte(args.device, pid, int(located['address'], 16), located['original'])
                print(json.dumps({'event': 'restored', 'mode': args.mode, 'probe': script.exports_sync.probe()}), flush=True)
            else:
                script.exports_sync.restore()
        finally:
            script.unload()
            session.detach()


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
