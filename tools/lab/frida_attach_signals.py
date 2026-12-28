#!/usr/bin/env python3
"""Laboratory: attach Frida to the example app, run a command, detach, run it again.

Use the Frida client whose major version matches the server on the device.
"""
import subprocess
import sys
import time

import frida

PACKAGE = 'com.example.adjoe_protections_example'


def main():
    if len(sys.argv) != 3:
        sys.exit('usage: frida_attach_signals.py <serial> "<command while attached>"')
    device, command = sys.argv[1], sys.argv[2]
    pid = int(subprocess.check_output(['adb', '-s', device, 'shell', 'pidof', PACKAGE], text=True).split()[0])
    session = frida.get_device(device, timeout=10).attach(pid)
    script = session.create_script('send(Process.enumerateModules().length)')
    script.on('message', lambda message, _data: print('agent_loaded', message.get('payload'), flush=True))
    script.load()
    time.sleep(1)
    print('ATTACHED', flush=True)
    subprocess.run(command, shell=True)
    script.unload()
    session.detach()
    time.sleep(2)
    print('DETACHED', flush=True)
    subprocess.run(command, shell=True)


if __name__ == '__main__':
    main()
