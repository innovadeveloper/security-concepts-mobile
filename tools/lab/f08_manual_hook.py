#!/usr/bin/env python3
"""Keep the F08 GOT reference altered for a manual UI verification."""
import argparse
import json
import pathlib
import subprocess
import sys
import threading

import frida

PACKAGE = 'dev.runtimeintegritylab.runtime_integrity_lab'


def main():
    parser = argparse.ArgumentParser(
        description='Temporarily redirect one lab GOT slot while checking integrity in the app UI.'
    )
    parser.add_argument('--seconds', type=int, default=60)
    args = parser.parse_args()
    if args.seconds < 1 or args.seconds > 600:
        parser.error('--seconds must be between 1 and 600')

    pid = int(subprocess.check_output(
        ['adb', '-s', 'emulator-5554', 'shell', 'pidof', PACKAGE], text=True
    ).strip())
    session = frida.get_device('emulator-5554', timeout=10).attach(pid)
    source = pathlib.Path(__file__).with_suffix('.js').read_text()
    script = session.create_script(source)
    script.on('message', lambda message, _data: print(json.dumps(message), flush=True))
    try:
        script.load()
        print(
            f"GOT de __register_atfork alterada por {args.seconds} segundos. "
            "Pulsa 'Verificar referencias' en la app.",
            flush=True,
        )
        threading.Event().wait(args.seconds)
    finally:
        # Restore explicitly before unloading/detaching, including Ctrl-C.
        try:
            script.exports_sync.restore()
        finally:
            script.unload()
            session.detach()
    print('Referencia y protección restauradas; verifica de nuevo para MATCH.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
