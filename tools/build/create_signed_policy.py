#!/usr/bin/env python3
"""Prepare an update for the compiled domain allowlist and sign it with Ed25519."""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

SCRIPTS = pathlib.Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', type=pathlib.Path, required=True, help='Manifest used for the SDK build')
    p.add_argument('--policy', type=pathlib.Path, required=True, help='Manifest with updated CA and pins')
    p.add_argument('--private-key', type=pathlib.Path, required=True)
    p.add_argument('--version', type=int, required=True)
    p.add_argument('--not-before', type=int, required=True, help='Unix seconds UTC')
    p.add_argument('--not-after', type=int, required=True, help='Unix seconds UTC')
    p.add_argument('--output', type=pathlib.Path, required=True)
    p.add_argument('--openssl', default='openssl')
    a = p.parse_args()
    openssl_path = shutil.which(a.openssl)
    if openssl_path is None:
        p.error('OpenSSL executable not found')
    openssl_path = str(pathlib.Path(openssl_path).resolve())
    baseline = a.baseline.resolve(strict=True)
    policy = a.policy.resolve(strict=True)
    key = a.private_key.resolve(strict=True)
    output = a.output.resolve()
    if output in (baseline, policy, key):
        p.error('output must not replace an input')
    base = json.loads(baseline.read_text())
    updated = json.loads(policy.read_text())
    allowed = {(item['alias'], item['host']) for item in base['domains']}
    proposed = {(item['alias'], item['host']) for item in updated['domains']}
    if allowed != proposed or len(allowed) != len(base['domains']) or len(proposed) != len(updated['domains']):
        p.error('update aliases and hosts must exactly match the build manifest')
    now = int(time.time())
    if not a.not_before <= now < a.not_after:
        p.error('policy must be valid at the current time')
    pubpath = (baseline.parent / base['update']['signingPublicKey']).resolve(strict=True)
    if output == pubpath:
        p.error('output must not replace the public key')
    public = subprocess.run([openssl_path, 'pkey', '-pubin', '-in', str(pubpath), '-outform', 'DER'],
                            check=True, capture_output=True).stdout
    derived = subprocess.run([openssl_path, 'pkey', '-in', str(key), '-pubout', '-outform', 'DER'],
                             check=True, capture_output=True).stdout
    if public != derived:
        p.error('private key does not match the public key compiled into the baseline')
    with tempfile.TemporaryDirectory(prefix='adjoe-update-') as tmp:
        payload = pathlib.Path(tmp) / 'payload.json'
        env = dict(os.environ)
        env['PATH'] = str(pathlib.Path(openssl_path).parent) + os.pathsep + env.get('PATH', '')
        subprocess.run([sys.executable, str(SCRIPTS / 'create_lab_pin_payload.py'), str(policy),
                        '--version', str(a.version), '--not-before', str(a.not_before),
                        '--not-after', str(a.not_after), '--output', str(payload)], check=True, env=env)
        subprocess.run([sys.executable, str(SCRIPTS / 'sign_lab_update.py'), '--payload', str(payload),
                        '--private-key', str(key), '--output', str(output), '--openssl', openssl_path], check=True)
    print(f'signed_policy={output} version={a.version}')
    print('Publish only the signed JSON; retain the signing key in the signing environment.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
