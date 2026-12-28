#!/usr/bin/env python3
"""Generate a C++ CA allowlist from an explicit build manifest."""
import argparse
import base64
import hashlib
import json
import pathlib
import re
import subprocess

PEM = re.compile(rb"\A-----BEGIN CERTIFICATE-----\s+([A-Za-z0-9+/=\s]+)-----END CERTIFICATE-----\s*\Z")
NETWORK_ERROR_ACTIONS = {'CLOSE_APP': 0, 'NOTIFY_APP': 1}
HOST = re.compile(r"(?=.{1,253}\Z)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")


def generate(manifest, output):
    config = json.loads(manifest.read_text(encoding='utf-8'))
    if (not isinstance(config, dict) or not {'schemaVersion', 'domains'} <= set(config)
            or not set(config) <= {'schemaVersion', 'domains', 'update', 'startupGate'} or config['schemaVersion'] != 1):
        raise ValueError('Expected schemaVersion 1, domains, and optional update and startupGate')
    if not isinstance(config['domains'], list) or not 1 <= len(config['domains']) <= 32:
        raise ValueError('Expected 1 to 32 domains')
    entries = []
    seen = set()
    seen_aliases = set()
    for item in config['domains']:
        if not isinstance(item, dict) or set(item) != {'alias', 'host', 'caCertificates', 'pins'}:
            raise ValueError('Expected alias, host, caCertificates and pins')
        alias = item['alias']
        if not isinstance(alias, str) or not re.fullmatch(r'[A-Z][A-Z0-9_]{1,31}', alias) or alias in seen_aliases:
            raise ValueError('Alias must be unique and use uppercase identifier format')
        seen_aliases.add(alias)
        host = item['host']
        if not isinstance(host, str) or not HOST.fullmatch(host) or host in seen:
            raise ValueError('Host must be a unique lowercase ASCII DNS name')
        seen.add(host)
        paths = item['caCertificates']
        if not isinstance(paths, list) or not 1 <= len(paths) <= 8 or not all(isinstance(p, str) and p for p in paths):
            raise ValueError('Expected 1 to 8 CA certificate paths')
        bundle = bytearray()
        fingerprints = set()
        for path in paths:
            pem = (manifest.parent / path).read_bytes()
            if len(pem) > 65536 or not (match := PEM.fullmatch(pem)):
                raise ValueError('Each file must contain exactly one PEM certificate')
            der = base64.b64decode(re.sub(rb'\s', b'', match.group(1)), validate=True)
            fingerprint = hashlib.sha256(der).digest()
            if fingerprint in fingerprints:
                raise ValueError('Duplicate CA for domain')
            fingerprints.add(fingerprint)
            proc = subprocess.run(['openssl', 'x509', '-noout', '-text'], input=pem, capture_output=True, check=True)
            if not re.search(rb'X509v3 Basic Constraints:[^\n]*\n\s*CA:TRUE(?:\s|,|$)', proc.stdout):
                raise ValueError('Certificate is not a CA')
            encoded = base64.b64encode(der)
            bundle.extend(b'-----BEGIN CERTIFICATE-----\n')
            bundle.extend(b'\n'.join(encoded[i:i+64] for i in range(0, len(encoded), 64)))
            bundle.extend(b'\n-----END CERTIFICATE-----\n')
        pins = item['pins']
        if not isinstance(pins, list) or not 2 <= len(pins) <= 8 or len(set(pins)) != len(pins):
            raise ValueError('Expected 2 to 8 unique pins for each alias')
        for pin in pins:
            if not isinstance(pin, str) or not re.fullmatch(r'sha256/[A-Za-z0-9+/]{43}=', pin):
                raise ValueError('Pin must use sha256/base64 format')
            if len(base64.b64decode(pin[7:], validate=True)) != 32:
                raise ValueError('Pin must encode exactly 32 bytes')
        entries.append((alias, host, bytes(bundle), pins))
    lines = ['// Generated trust policy; CA certificates are public, pins are integrity-sensitive.', '#pragma once',
             'struct EmbeddedPolicy { const char* alias; const char* host; const char* pem; const char* const* pins; unsigned int pin_count; };']
    for index, (_, _, data, _) in enumerate(entries):
        lines.append(f'static const unsigned char kCa{index}[] = {{{", ".join(str(v) for v in data)}, 0}};')
    for index, (_, _, _, pins) in enumerate(entries):
        lines.append(f'static const char* kPins{index}[] = {{' + ', '.join(f'"{p}"' for p in pins) + '};')
    lines.append('static const EmbeddedPolicy kEmbeddedPolicies[] = {')
    lines.extend(f'    {{"{alias}", "{host}", reinterpret_cast<const char*>(kCa{i}), kPins{i}, {len(pins)}}},'
                 for i, (alias, host, _, pins) in enumerate(entries))
    lines.append('};')
    lines.append(f'static constexpr unsigned int kEmbeddedPolicyCount = {len(entries)};')
    update = config.get('update')
    if update is not None:
        if not isinstance(update, dict) or set(update) != {'endpointAlias', 'path', 'signingPublicKey'}:
            raise ValueError('Update requires endpointAlias, path and signingPublicKey')
        alias, path, key_path = update['endpointAlias'], update['path'], update['signingPublicKey']
        if not isinstance(alias, str) or alias not in seen_aliases:
            raise ValueError('Update endpointAlias must identify a configured policy')
        if not isinstance(path, str) or not re.fullmatch(r'/[A-Za-z0-9_./~-]{1,255}', path) or '..' in path:
            raise ValueError('Invalid update path')
        if not isinstance(key_path, str) or not key_path:
            raise ValueError('Expected public key path')
        key = (manifest.parent / key_path).read_bytes()
        if len(key) > 8192 or not re.fullmatch(rb'-----BEGIN PUBLIC KEY-----\s+[A-Za-z0-9+/=\s]+-----END PUBLIC KEY-----\s*', key):
            raise ValueError('Expected one PEM public key; private keys are forbidden')
        check = subprocess.run(['openssl', 'pkey', '-pubin', '-noout', '-text'], input=key, capture_output=True, check=True)
        if b'ED25519' not in check.stdout.upper():
            raise ValueError('Update signing key must be Ed25519')
        lines.append(f'static const char kUpdateAlias[] = "{alias}";')
        lines.append('#define ADJOE_HAS_UPDATE 1')
        lines.append(f'static const char kUpdatePath[] = "{path}";')
        lines.append('static const unsigned char kUpdatePublicKey[] = {' + ', '.join(str(v) for v in key) + ', 0};')
        lines.append('static constexpr bool kUpdateConfigured = true;')
    else:
        lines.append('static constexpr bool kUpdateConfigured = false;')
    gate = config.get('startupGate', {'onNetworkError': 'CLOSE_APP'})
    if not isinstance(gate, dict) or set(gate) != {'onNetworkError'} or gate['onNetworkError'] not in NETWORK_ERROR_ACTIONS:
        raise ValueError('startupGate requires onNetworkError: CLOSE_APP or NOTIFY_APP')
    lines.append('// Startup gate on NETWORK_ERROR: 0 closes the activity, 1 returns the result to the app.')
    lines.append(f'static constexpr int kStartupNetworkErrorAction = {NETWORK_ERROR_ACTIONS[gate["onNetworkError"]]};')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('\n'.join(lines) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=pathlib.Path)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    args = parser.parse_args()
    generate(args.manifest, args.output)
