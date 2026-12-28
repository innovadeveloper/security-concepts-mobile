#!/usr/bin/env python3
"""Create an experimental, unsigned policy payload from the build manifest.

The native updater does not yet consume this format. Sign the resulting bytes
with sign_lab_update.py; never place the signing key on the web server.
"""
import argparse
import json
import pathlib
import tempfile

from generate_embedded_ca import generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=pathlib.Path)
    parser.add_argument('--version', type=int, required=True)
    parser.add_argument('--not-before', type=int, required=True, help='Unix seconds UTC')
    parser.add_argument('--not-after', type=int, required=True, help='Unix seconds UTC')
    parser.add_argument('--output', type=pathlib.Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.version <= 2**53 - 1 or not 0 < args.not_before < args.not_after <= 2**53 - 1:
        raise ValueError('Invalid version or validity interval')
    with tempfile.TemporaryDirectory(prefix='adjoe-policy-') as tmp:
        generate(args.manifest, pathlib.Path(tmp) / 'validate.h')
    manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
    policies = []
    for item in manifest['domains']:
        certificates = [(args.manifest.parent / path).read_text(encoding='ascii').strip() + '\n'
                        for path in item['caCertificates']]
        policies.append({'alias': item['alias'], 'host': item['host'],
                         'caCertificatesPem': certificates, 'pins': item['pins']})
    payload = {'schemaVersion': 1, 'version': args.version,
               'notBefore': args.not_before, 'notAfter': args.not_after, 'domains': policies}
    data = (json.dumps(payload, separators=(',', ':'), ensure_ascii=True) + '\n').encode('ascii')
    if len(data) > 131072:
        raise ValueError('Payload exceeds the signature verifier limit')
    args.output.write_bytes(data)


if __name__ == '__main__':
    main()
