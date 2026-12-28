import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CPP = ROOT / 'packages/adjoe_security_android/src/main/cpp'


class UpdatePolicyTest(unittest.TestCase):
    def test_policy_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp)
            key, cert = path / 'key.pem', path / 'ca.pem'
            subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                            '-keyout', str(key), '-out', str(cert), '-subj', '/CN=Test CA',
                            '-addext', 'basicConstraints=critical,CA:TRUE'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            harness = path / 'main.cpp'
            harness.write_text('''#include "update_policy.h"
#include <iostream>
#include <iterator>
int main() {
 std::string input((std::istreambuf_iterator<char>(std::cin)), {});
 AdjoePolicyDomain allowed; allowed.alias = "API"; allowed.host = "api.example.com";
 AdjoeUpdatePolicy out;
 return adjoe_validate_update_policy(input, 1000, {allowed}, out) ? 0 : 1;
}
''')
            program = path / 'test'
            subprocess.run(['c++', '-std=c++17', '-I' + str(CPP), '-I/opt/homebrew/opt/openssl@3/include',
                            str(CPP / 'update_policy.cpp'), str(harness), '-L/opt/homebrew/opt/openssl@3/lib',
                            '-lcrypto', '-o', str(program)], check=True)
            policy = {'schemaVersion': 1, 'version': 1, 'notBefore': 900, 'notAfter': 1100,
                      'domains': [{'alias': 'API', 'host': 'api.example.com', 'caCertificatesPem': [cert.read_text()],
                                   'pins': ['sha256/AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=',
                                            'sha256/AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=']}]}
            def validate(value):
                return subprocess.run([str(program)], input=value.encode(), check=False).returncode == 0
            valid = json.dumps(policy, separators=(',', ':'))
            self.assertTrue(validate(valid))
            self.assertFalse(validate(valid.replace('"version":1', '"version":1,"version":2')))
            policy['notAfter'] = 999
            self.assertFalse(validate(json.dumps(policy)))
            policy['notAfter'] = 1100
            policy['domains'][0]['host'] = 'attacker.example.com'
            self.assertFalse(validate(json.dumps(policy)))
            policy['domains'][0]['host'] = 'api.example.com'
            policy['domains'][0]['pins'][1] = policy['domains'][0]['pins'][0]
            self.assertFalse(validate(json.dumps(policy)))
            policy['domains'][0]['pins'][1] = 'sha256/AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI='
            policy['domains'][0]['caCertificatesPem'] = ['not a certificate']
            self.assertFalse(validate(json.dumps(policy)))
            self.assertFalse(validate('[' * 100 + '0' + ']' * 100))


if __name__ == '__main__':
    unittest.main()
