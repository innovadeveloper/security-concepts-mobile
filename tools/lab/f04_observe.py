#!/usr/bin/env python3
"""Controlled F04 experiment, limited to the lab application and target library."""
import argparse
import json
import pathlib
import subprocess
import sys
import threading

import frida

PACKAGE = 'dev.runtimeintegritylab.runtime_integrity_lab'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('sample', 'observe', 'replace'))
    args = parser.parse_args()
    source = pathlib.Path(__file__).with_suffix('.js').read_text()
    device = frida.get_device('emulator-5554', timeout=10)
    pid = int(subprocess.check_output(
        ['adb', '-s', 'emulator-5554', 'shell', 'pidof', PACKAGE], text=True
    ).strip())
    session = device.attach(pid)
    script = session.create_script(source.replace('__MODE__', args.mode))
    script.on('message', lambda message, data: print(json.dumps(message), flush=True))
    script.load()
    print('Experiment active for 40 seconds.', flush=True)
    threading.Event().wait(40)
    script.unload()
    session.detach()
    print('Detached.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
