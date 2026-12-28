#!/usr/bin/env python3
"""Generate a bundletool APK set and verify selected device profiles."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

SCRIPTS = pathlib.Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--aab', required=True, type=pathlib.Path)
    p.add_argument('--device-spec', required=True, action='append', type=pathlib.Path)
    tool = p.add_mutually_exclusive_group(required=True)
    tool.add_argument('--bundletool-jar', type=pathlib.Path)
    tool.add_argument('--bundletool-classpath-file', type=pathlib.Path)
    p.add_argument('--aapt2', required=True, type=pathlib.Path)
    p.add_argument('--aapt', required=True)
    p.add_argument('--apksigner', required=True)
    p.add_argument('--package', required=True)
    p.add_argument('--version-code', required=True)
    p.add_argument('--signer-sha256', required=True)
    p.add_argument('--variant', required=True, choices=('debug', 'release'))
    p.add_argument('--manifest', required=True, type=pathlib.Path)
    p.add_argument('--reference-dir', required=True, type=pathlib.Path)
    p.add_argument('--allow-unavailable-armv7', action='store_true')
    signing = p.add_mutually_exclusive_group(required=True)
    signing.add_argument('--debug-signing', action='store_true', help='Use bundletool debug key for laboratory only')
    signing.add_argument('--keystore', type=pathlib.Path)
    p.add_argument('--key-alias')
    p.add_argument('--keystore-password-file', type=pathlib.Path)
    p.add_argument('--key-password-file', type=pathlib.Path)
    p.add_argument('--report', required=True, type=pathlib.Path)
    a = p.parse_args()
    if a.keystore and (not a.key_alias or not a.keystore_password_file):
        p.error('keystore requires --key-alias and --keystore-password-file')
    if a.debug_signing and (a.key_alias or a.keystore_password_file or a.key_password_file):
        p.error('debug signing cannot be combined with keystore options')
    if a.report.exists():
        p.error('report already exists; use a new output path')
    if a.bundletool_jar:
        tool_arg = ['--bundletool-jar', str(a.bundletool_jar)]
        java = ['java', '-jar', str(a.bundletool_jar)]
    else:
        cp = a.bundletool_classpath_file.read_text().strip()
        if not cp:
            p.error('bundletool classpath is empty')
        tool_arg = ['--bundletool-classpath-file', str(a.bundletool_classpath_file)]
        java = ['java', '-cp', cp, 'com.android.tools.build.bundletool.BundleToolMain']
    aab_check = [sys.executable, str(SCRIPTS / 'verify_adjoe_aab.py'), str(a.aab),
                 '--variant', a.variant, '--manifest', str(a.manifest), '--reference-dir', str(a.reference_dir)]
    if a.allow_unavailable_armv7:
        aab_check.append('--allow-unavailable-armv7')
    subprocess.run(aab_check, check=True)
    with tempfile.TemporaryDirectory(prefix='adjoe-delivery-') as tmp:
        apks = pathlib.Path(tmp) / 'delivery.apks'
        build = java + ['build-apks', '--bundle=' + str(a.aab), '--output=' + str(apks),
                        '--aapt2=' + str(a.aapt2)]
        if a.keystore:
            build.extend(['--ks=' + str(a.keystore), '--ks-key-alias=' + a.key_alias,
                          '--ks-pass=file:' + str(a.keystore_password_file)])
            if a.key_password_file:
                build.append('--key-pass=file:' + str(a.key_password_file))
        subprocess.run(build, check=True)
        profiles = []
        for spec in a.device_spec:
            print(f'Checking device profile: {spec}', flush=True)
            check = [sys.executable, str(SCRIPTS / 'verify_adjoe_device_apks.py'),
                     '--apks', str(apks), '--aab', str(a.aab), '--device-spec', str(spec)] + tool_arg + [
                     '--aapt', a.aapt, '--apksigner', a.apksigner, '--package', a.package,
                     '--version-code', a.version_code, '--signer-sha256', a.signer_sha256,
                     '--variant', a.variant, '--manifest', str(a.manifest), '--reference-dir', str(a.reference_dir)]
            subprocess.run(check, check=True)
            profiles.append({'specSha256': hashlib.sha256(spec.read_bytes()).hexdigest(), 'status': 'PASS_ARM64'})
        record = {'schemaVersion': 1, 'aabSha256': hashlib.sha256(a.aab.read_bytes()).hexdigest(),
                  'apksSha256': hashlib.sha256(apks.read_bytes()).hexdigest(),
                  'package': a.package, 'versionCode': a.version_code,
                  'signerSha256': a.signer_sha256.lower(), 'profiles': profiles,
                  'allowUnavailableArmv7': a.allow_unavailable_armv7,
                  'signingMode': 'debug-laboratory' if a.debug_signing else 'specified-keystore',
                  'scope': 'selected ARM64 profiles; no Play-delivery or AAB signature verification'}
        a.report.parent.mkdir(parents=True, exist_ok=True)
        with a.report.open('x', encoding='utf-8') as report:
            json.dump(record, report, indent=2)
            report.write('\n')
    print(f'report={a.report}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        sys.exit(1)
