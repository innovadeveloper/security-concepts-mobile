#!/usr/bin/env python3
"""Build the example SDK in two stages and verify its final release APK."""
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'tools/build'
SDK = ROOT / 'packages/adjoe_security_android'
EXAMPLE = ROOT / 'packages/adjoe_protections/example'
GRADLE = EXAMPLE / 'android/gradlew'
APK = EXAMPLE / 'build/app/outputs/flutter-apk/app-release.apk'
AAR = SDK / 'build/repository/io/adjoe/protections/security-android/0.1.0/security-android-0.1.0.aar'


def run(*args, cwd=ROOT):
    print('+', ' '.join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), cwd=cwd, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', type=pathlib.Path, required=True)
    parser.add_argument('--openssl-dir', type=pathlib.Path, required=True)
    parser.add_argument('--output-dir', type=pathlib.Path, required=True,
                        help='New empty directory for build evidence')
    parser.add_argument('--app-id', required=True)
    parser.add_argument('--check-aab', action='store_true',
                        help='Build and check the example AAB after the APK')
    parser.add_argument('--enable-armv7', action='store_true',
                        help='Build and verify experimental ARMv7 integrity references')
    parser.add_argument('--allow-unavailable-armv7', action='store_true',
                        help='Explicitly accept unavailable ARMv7 integrity for AAB checks')
    parser.add_argument('--compat', type=pathlib.Path, default=SDK / 'compat.versions.toml',
                        help='TOML file with the consumer compatibility levels')
    args = parser.parse_args()
    if args.allow_unavailable_armv7 and not args.check_aab:
        parser.error('--allow-unavailable-armv7 requires --check-aab')
    if args.enable_armv7 and args.allow_unavailable_armv7:
        parser.error('--enable-armv7 and --allow-unavailable-armv7 are mutually exclusive')
    policy = args.policy.resolve(strict=True)
    openssl = args.openssl_dir.resolve(strict=True)
    compat = args.compat.resolve(strict=True)
    # Flat `name = "value"` entries; avoids tomllib, which needs Python 3.11.
    levels = dict(re.findall(r'^\s*(\w+)\s*=\s*"([^"]*)"', compat.read_text(), re.M))
    if not levels.get('minSdk', '').isdigit():
        parser.error('compat file needs a numeric minSdk')
    api_file = openssl / 'android-api.txt'
    if not api_file.exists():
        print('WARNING: OpenSSL has no android-api.txt; its Android API level is unknown. '
              'Rebuild it with build_android_openssl.sh.', file=sys.stderr, flush=True)
    elif int(api_file.read_text()) > int(levels['minSdk']):
        parser.error(f"OpenSSL targets API {api_file.read_text().strip()}, above minSdk {levels['minSdk']}")
    output = args.output_dir.resolve()
    if output.exists() and any(output.iterdir()):
        parser.error('output-dir must be empty')
    output.mkdir(parents=True, exist_ok=True)
    if not args.app_id or len(args.app_id) > 128:
        parser.error('app-id must contain 1 to 128 characters')
    header = output / 'embedded_policy.h'
    refs = output / 'references'
    armv7_refs = output / 'references-armv7'
    manifest = SCRIPTS / 'manifests/adjoe-integrity-reference-v1.json'
    run(sys.executable, SCRIPTS / 'generate_embedded_ca.py', policy, '--output', header)

    def aar(reference_dir, armv7_reference_dir=''):
        run(GRADLE, '-p', SDK, f'-PadjoeCompat={compat}', f'-PadjoeOpenSslDir={openssl}',
            f'-PadjoeCaHeader={header}', f'-PadjoeIntegrityReferenceDir={reference_dir}',
            f'-PadjoeArmv7IntegrityReferenceDir={armv7_reference_dir}',
            'publishReleasePublicationToLocalSdkRepository')

    def apk():
        run('flutter', 'clean', cwd=EXAMPLE)
        run('flutter', 'pub', 'get', cwd=EXAMPLE)
        run('flutter', 'build', 'apk', '--release', '--no-pub', cwd=EXAMPLE)

    # First package the target ELF with an unavailable integrity stub.
    aar('')
    apk()
    # A different CMake configuration can change the target ELF. Regenerate
    # against the latest APK until the final packaged result matches, or stop.
    for attempt in range(1, 4):
        print(f'integrity_attempt={attempt}', flush=True)
        run(sys.executable, SCRIPTS / 'generate_integrity_references.py', APK,
            '--variant', 'release', '--manifest', manifest, '--output-dir', refs)
        if args.enable_armv7:
            run(sys.executable, SCRIPTS / 'generate_armv7_references.py', APK,
                '--variant', 'release', '--output-dir', armv7_refs / 'generated/release')
        aar(refs, armv7_refs if args.enable_armv7 else '')
        apk()
        command = [sys.executable, SCRIPTS / 'verify_adjoe_apk.py', APK,
                   '--variant', 'release', '--manifest', manifest,
                   '--reference-dir', refs / 'generated/release']
        print('+', ' '.join(map(str, command)), flush=True)
        arm64_ok = subprocess.run(list(map(str, command)), cwd=ROOT).returncode == 0
        armv7_ok = True
        if args.enable_armv7:
            command = [sys.executable, SCRIPTS / 'verify_armv7_references.py', APK,
                       '--variant', 'release', '--reference-dir', armv7_refs / 'generated/release']
            print('+', ' '.join(map(str, command)), flush=True)
            armv7_ok = subprocess.run(list(map(str, command)), cwd=ROOT).returncode == 0
        if arm64_ok and armv7_ok:
            break
    else:
        raise RuntimeError('final APK did not converge after three integrity attempts')
    aab = EXAMPLE / 'build/app/outputs/bundle/release/app-release.aab'
    if args.check_aab:
        run('flutter', 'build', 'appbundle', '--release', '--target-platform',
            'android-arm,android-arm64', '--no-pub', cwd=EXAMPLE)
        command = [sys.executable, SCRIPTS / 'verify_adjoe_aab.py', aab,
                   '--variant', 'release', '--manifest', manifest,
                   '--reference-dir', refs / 'generated/release']
        if args.allow_unavailable_armv7:
            command.append('--allow-unavailable-armv7')
        if args.enable_armv7:
            command.extend(['--armv7-reference-dir', armv7_refs / 'generated/release'])
        run(*command)
    with zipfile.ZipFile(AAR) as aar_archive, zipfile.ZipFile(APK) as apk_archive:
        for abi in ('arm64-v8a', 'armeabi-v7a'):
            for library in ('libadjoe_protection.so', 'libadjoe_integrity.so'):
                if aar_archive.read(f'jni/{abi}/{library}') != apk_archive.read(f'lib/{abi}/{library}'):
                    raise RuntimeError(f'AAR and APK contain different {abi}/{library}')
    final_aar = output / 'security-android.aar'
    shutil.copyfile(AAR, final_aar)
    record = {'schemaVersion': 1, 'appId': args.app_id, 'appVariant': 'release',
              'aarVariant': 'release', 'integrityAbis': ['arm64-v8a'] + (['armeabi-v7a'] if args.enable_armv7 else []),
              'includedAbis': ['arm64-v8a', 'armeabi-v7a'],
              'compat': levels,
              'aarSha256': hashlib.sha256(final_aar.read_bytes()).hexdigest(),
              'apkSha256': hashlib.sha256(APK.read_bytes()).hexdigest(),
              'policyManifestSha256': hashlib.sha256(policy.read_bytes()).hexdigest(),
              'referenceManifestSha256': hashlib.sha256(manifest.read_bytes()).hexdigest()}
    if args.check_aab:
        record['aabSha256'] = hashlib.sha256(aab.read_bytes()).hexdigest()
        record['armv7Integrity'] = 'EXPERIMENTAL' if args.enable_armv7 else 'UNAVAILABLE'
    (output / 'build-record.json').write_text(json.dumps(record, indent=2) + '\n')
    print(f'build_record={output / "build-record.json"}', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, RuntimeError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
