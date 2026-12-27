#!/usr/bin/env python3
"""Keep a F07 target/control hook active for a manual UI check."""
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
        description='Install a temporary F07 hook while you verify integrity in the app UI.'
    )
    parser.add_argument('mode', choices=('target', 'control'))
    parser.add_argument('--seconds', type=int, default=60)
    args = parser.parse_args()
    if args.seconds < 1 or args.seconds > 600:
        parser.error('--seconds must be between 1 and 600')

    pid = int(subprocess.check_output(
        ['adb', '-s', 'emulator-5554', 'shell', 'pidof', PACKAGE], text=True
    ).strip())
    device = frida.get_device('emulator-5554', timeout=10)
    session = device.attach(pid)
    source = pathlib.Path(__file__).with_suffix('.js').read_text()
    script = session.create_script(source.replace('__MODE__', args.mode))
    script.on('message', lambda message, _data: print(json.dumps(message), flush=True))
    try:
        script.load()
        print(
            f"Hook activo en {'calculate_value' if args.mode == 'target' else 'control_value'} "
            f"por {args.seconds} segundos. Pulsa 'Verificar integridad' en la app.",
            flush=True,
        )
        threading.Event().wait(args.seconds)
    finally:
        script.unload()
        session.detach()
    print('Hook retirado; vuelve a verificar para confirmar MATCH.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
