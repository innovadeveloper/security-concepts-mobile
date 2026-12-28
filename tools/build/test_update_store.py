import base64
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CPP = ROOT / 'packages/adjoe_security_android/src/main/cpp'
OPENSSL = '/opt/homebrew/opt/openssl@3/bin/openssl'


class UpdateStoreTest(unittest.TestCase):
    def test_atomic_write_and_revalidation_across_processes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            ca, ca_key, key, public = [d / name for name in ('ca.pem', 'ca.key', 'key.pem', 'public.pem')]
            subprocess.run([OPENSSL, 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                            '-keyout', str(ca_key), '-out', str(ca), '-subj', '/CN=Test CA',
                            '-addext', 'basicConstraints=critical,CA:TRUE'], check=True, capture_output=True)
            subprocess.run([OPENSSL, 'genpkey', '-algorithm', 'ED25519', '-out', str(key)], check=True)
            subprocess.run([OPENSSL, 'pkey', '-in', str(key), '-pubout', '-out', str(public)], check=True)
            policy = {'schemaVersion': 1, 'version': 1, 'notBefore': 900, 'notAfter': 1100,
                      'domains': [{'alias': 'API', 'host': 'api.example.com', 'caCertificatesPem': [ca.read_text()],
                                   'pins': ['sha256/AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=',
                                            'sha256/AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=']}]}
            body, sig = d / 'body', d / 'sig'
            body.write_text(json.dumps(policy, separators=(',', ':')))
            subprocess.run([OPENSSL, 'pkeyutl', '-sign', '-rawin', '-inkey', str(key),
                            '-in', str(body), '-out', str(sig)], check=True)
            envelope = d / 'envelope.json'
            envelope.write_text(json.dumps({'schemaVersion': 1, 'payloadBase64': base64.b64encode(body.read_bytes()).decode(),
                                            'signatureBase64': base64.b64encode(sig.read_bytes()).decode()}, separators=(',', ':')) + '\n')
            harness = d / 'main.cpp'
            harness.write_text('''#include "update_store.h"
#include <fstream>
#include <iterator>
#include <string>
std::string readfile(const char* p) { std::ifstream f(p); return {std::istreambuf_iterator<char>(f), {}}; }
int main(int argc, char** argv) {
  AdjoePolicyDomain allowed; allowed.alias="API"; allowed.host="api.example.com";
  std::string key=readfile(argv[2]); AdjoeUpdatePolicy result;
  if (std::string(argv[1]) == "store") return adjoe_store_signed_policy(argv[3], readfile(argv[4]), key.c_str(), 1000, {allowed});
  return adjoe_load_signed_policy(argv[3], key.c_str(), 1000, {allowed}, result);
}''')
            program = d / 'test'
            subprocess.run(['c++', '-std=c++17', '-I' + str(CPP), '-I/opt/homebrew/opt/openssl@3/include',
                            str(CPP / 'update_store.cpp'), str(CPP / 'update_policy.cpp'), str(CPP / 'signed_update.cpp'), str(harness),
                            '-L/opt/homebrew/opt/openssl@3/lib', '-lcrypto', '-o', str(program)], check=True)
            storage = d / 'storage'; storage.mkdir()
            def run(action, source=envelope):
                return subprocess.run([str(program), action, str(public), str(storage), str(source)]).returncode
            self.assertEqual(run('load'), 1)
            self.assertEqual(run('store'), 0)
            self.assertEqual(run('load'), 0)
            self.assertEqual(run('store'), 0)  # exact retry is idempotent
            policy['version'] = 2
            body.write_text(json.dumps(policy, separators=(',', ':')))
            subprocess.run([OPENSSL, 'pkeyutl', '-sign', '-rawin', '-inkey', str(key), '-in', str(body), '-out', str(sig)], check=True)
            newer = d / 'newer.json'
            newer.write_text(json.dumps({'schemaVersion': 1, 'payloadBase64': base64.b64encode(body.read_bytes()).decode(),
                                         'signatureBase64': base64.b64encode(sig.read_bytes()).decode()}, separators=(',', ':')) + '\n')
            self.assertEqual(run('store', newer), 0)
            self.assertEqual(run('store', envelope), 4)  # signed older version is rejected
            def signed_fixture(name, item):
                fixture_body, fixture_sig = d / (name + '.body'), d / (name + '.sig')
                fixture_body.write_text(json.dumps(item, separators=(',', ':')))
                subprocess.run([OPENSSL, 'pkeyutl', '-sign', '-rawin', '-inkey', str(key),
                                '-in', str(fixture_body), '-out', str(fixture_sig)], check=True)
                fixture = d / (name + '.json')
                fixture.write_text(json.dumps({'schemaVersion': 1,
                    'payloadBase64': base64.b64encode(fixture_body.read_bytes()).decode(),
                    'signatureBase64': base64.b64encode(fixture_sig.read_bytes()).decode()}, separators=(',', ':')) + '\n')
                return fixture
            policy['notAfter'] = 999
            self.assertEqual(run('store', signed_fixture('expired', policy)), 2)
            policy['notAfter'] = 1100
            policy['domains'][0]['pins'][1] = 'sha256/AwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwM='
            self.assertEqual(run('store', signed_fixture('same-version-conflict', policy)), 4)
            policy['domains'][0]['pins'][1] = 'sha256/AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI='
            concurrent = []
            for version in range(3, 10):
                policy['version'] = version
                fixture = signed_fixture('version-' + str(version), policy)
                concurrent.append(subprocess.Popen([str(program), 'store', str(public), str(storage), str(fixture)]))
            self.assertTrue(all(process.wait() in (0, 4) for process in concurrent))
            saved = json.loads((storage / 'signed-policy.json').read_text())
            self.assertEqual(json.loads(base64.b64decode(saved['payloadBase64']))['version'], 9)
            bad = d / 'bad'; bad.write_text(envelope.read_text().replace('payloadBase64', 'payloadChanged'))
            self.assertEqual(run('store', bad), 2)
            self.assertEqual(run('load'), 0)
            (storage / 'signed-policy.json').write_text(bad.read_text())
            self.assertEqual(run('load'), 2)


if __name__ == '__main__':
    unittest.main()
