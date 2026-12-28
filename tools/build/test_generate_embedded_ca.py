import json
import pathlib
import subprocess
import tempfile
import unittest

from generate_embedded_ca import generate


class EmbeddedCaGeneratorTest(unittest.TestCase):
    pins = ['sha256/AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=', 'sha256/AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=']
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.ca = self.root / 'ca.pem'
        self.key = self.root / 'ca.key'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                        '-keyout', str(self.key), '-out', str(self.ca), '-days', '1',
                        '-subj', '/CN=Lab Test CA', '-addext', 'basicConstraints=critical,CA:TRUE'],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.manifest = self.root / 'manifest.json'
        self.output = self.root / 'out.h'

    def run_generator(self, config):
        self.manifest.write_text(json.dumps(config))
        generate(self.manifest, self.output)

    def test_valid_and_unconfigured_domains(self):
        self.run_generator({'schemaVersion': 1, 'domains': [{'alias': 'API', 'host': 'api.example.com', 'caCertificates': ['ca.pem'], 'pins': self.pins}]})
        text = self.output.read_text()
        self.assertIn('api.example.com', text)
        self.assertIn('kEmbeddedPolicyCount = 1', text)
        self.assertNotIn('other.example.com', text)

    def test_rejects_private_keys_duplicates_and_wildcard(self):
        for host, paths in [('api.example.com', ['ca.key']), ('api.example.com', ['ca.pem', 'ca.pem']), ('*.example.com', ['ca.pem'])]:
            with self.subTest(host=host, paths=paths), self.assertRaises(ValueError):
                self.run_generator({'schemaVersion': 1, 'domains': [{'alias': 'API', 'host': host, 'caCertificates': paths, 'pins': self.pins}]})

    def test_startup_gate_network_error_action(self):
        domain = {'alias': 'API', 'host': 'api.example.com', 'caCertificates': ['ca.pem'], 'pins': self.pins}
        self.run_generator({'schemaVersion': 1, 'domains': [domain]})
        self.assertIn('kStartupNetworkErrorAction = 0;', self.output.read_text())
        for action, value in [('CLOSE_APP', 0), ('NOTIFY_APP', 1)]:
            with self.subTest(action=action):
                self.run_generator({'schemaVersion': 1, 'domains': [domain], 'startupGate': {'onNetworkError': action}})
                self.assertIn(f'kStartupNetworkErrorAction = {value};', self.output.read_text())
        for gate in [{'onNetworkError': 'IGNORE'}, {}, {'onNetworkError': 'NOTIFY_APP', 'extra': 1}, 'NOTIFY_APP']:
            with self.subTest(gate=gate), self.assertRaises(ValueError):
                self.run_generator({'schemaVersion': 1, 'domains': [domain], 'startupGate': gate})


if __name__ == '__main__':
    unittest.main()
