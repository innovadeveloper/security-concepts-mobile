#!/usr/bin/env python3
"""Compare the F04 scenarios using only the authorized lab emulator and app."""
import argparse
import json
import pathlib
import subprocess
import sys
import threading
import frida


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('sample', 'observe', 'replace'))
    args = parser.parse_args()
    package = 'dev.runtimeintegritylab.runtime_integrity_lab'
    pid = int(subprocess.check_output(
        ['adb', '-s', 'emulator-5554', 'shell', 'pidof', package], text=True
    ).strip())
    device = frida.get_device('emulator-5554', timeout=10)
    session = device.attach(pid)
    source = pathlib.Path(__file__).with_suffix('.js').read_text()
    script = session.create_script(source.replace('__MODE__', args.mode))
    done = threading.Event()
    failures = []

    def on_message(message, _data):
        print(json.dumps(message), flush=True)
        if message.get('type') == 'error':
            failures.append(message.get('description', 'JavaScript error'))
            done.set()
        if message.get('payload', {}).get('event') in (
            'restored' if args.mode != 'sample' else 'after',
        ):
            done.set()

    script.on('message', on_message)
    try:
        script.load()
        if not done.wait(10):
            raise RuntimeError('Timed out waiting for experiment results')
        if failures:
            raise RuntimeError(failures[0])
    finally:
        script.unload()
        session.detach()


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
