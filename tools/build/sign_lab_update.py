#!/usr/bin/env python3
"""Produce an experimental signed update envelope from exact payload bytes.

Keep the Ed25519 private key outside the repository and the web server.
This tool does not publish the output. The native updater is not connected yet.
"""
import argparse
import base64
import json
import os
import pathlib
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', type=pathlib.Path, required=True)
    parser.add_argument('--private-key', type=pathlib.Path, required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--openssl', default='openssl', help='OpenSSL 3 executable')
    args = parser.parse_args()
    if args.output.resolve() in {args.payload.resolve(), args.private_key.resolve()}:
        raise ValueError('Output must differ from payload and signing key')
    payload = args.payload.read_bytes()
    if not 1 <= len(payload) <= 131072:
        raise ValueError('Payload must contain 1 to 131072 bytes')
    key_details = subprocess.run([args.openssl, 'pkey', '-in', str(args.private_key), '-text', '-noout'],
                                 check=True, capture_output=True).stdout
    if b'ED25519' not in key_details.upper():
        raise ValueError('Expected an Ed25519 private key')
    with tempfile.TemporaryDirectory(prefix='adjoe-sign-') as tmp:
        snapshot = pathlib.Path(tmp) / 'payload.bin'
        snapshot.write_bytes(payload)
        signature = pathlib.Path(tmp) / 'signature.bin'
        subprocess.run([args.openssl, 'pkeyutl', '-sign', '-rawin', '-inkey', str(args.private_key),
                        '-in', str(snapshot), '-out', str(signature)], check=True)
        signed = signature.read_bytes()
    if len(signed) != 64:
        raise ValueError('Expected an Ed25519 signature')
    envelope = {'schemaVersion': 1, 'payloadBase64': base64.b64encode(payload).decode('ascii'),
                'signatureBase64': base64.b64encode(signed).decode('ascii')}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=args.output.parent,
                                         prefix='.adjoe-update-', delete=False) as f:
            temporary = pathlib.Path(f.name)
            f.write(json.dumps(envelope, separators=(',', ':')) + '\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, args.output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
