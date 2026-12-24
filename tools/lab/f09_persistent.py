#!/usr/bin/env python3
"""Temporarily hook only the already started laboratory app."""
import argparse
import json
import pathlib
import subprocess
import sys
import time
import frida


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('attach',))
    parser.add_argument('--seconds', type=int, default=30, choices=range(5, 91))
    args = parser.parse_args()
    package = 'dev.runtimeintegritylab.runtime_integrity_lab'
    device = frida.get_device('emulator-5554', timeout=10)
    session = None
    script = None
    try:
        pid = int(subprocess.check_output(
            ['adb', '-s', 'emulator-5554', 'shell', 'pidof', package], text=True
        ).strip())
        session = device.attach(pid)
        script = session.create_script(pathlib.Path(__file__).with_suffix('.js').read_text())
        script.on('message', lambda message, data: print(json.dumps(message), flush=True))
        script.load()
        time.sleep(args.seconds)
    finally:
        if script is not None:
            script.unload()
        if session is not None:
            session.detach()
        print('Detached.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
