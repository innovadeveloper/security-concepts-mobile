#!/usr/bin/env python3
"""Inspect only the lab app on the authorized Android emulator."""
import argparse
import json
import pathlib
import subprocess
import sys
import threading
import frida


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('inspect', 'alter'))
    args = parser.parse_args()
    pid = int(subprocess.check_output(
        ['adb', '-s', 'emulator-5554', 'shell', 'pidof',
         'dev.runtimeintegritylab.runtime_integrity_lab'], text=True
    ).strip())
    session = frida.get_device('emulator-5554', timeout=10).attach(pid)
    source = pathlib.Path(__file__).with_suffix('.js').read_text()
    script = session.create_script(source.replace('__MODE__', args.mode))
    done = threading.Event()
    errors = []

    def on_message(message, _data):
        print(json.dumps(message), flush=True)
        if message.get('type') == 'error':
            errors.append(message.get('description', 'JavaScript error'))
            done.set()
        if message.get('payload', {}).get('event') == 'done':
            done.set()

    script.on('message', on_message)
    try:
        script.load()
        if not done.wait(10):
            raise RuntimeError('Timed out waiting for experiment')
        if errors:
            raise RuntimeError(errors[0])
    finally:
        script.unload()
        session.detach()


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
